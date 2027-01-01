"""Offline foreground recorder checks, without a microphone or Ollama."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

from jarvis import assistant


class Capture:
    """A minimal PortAudio callback source and event recorder."""
    def __init__(self,supply_audio=True):
        self.supply_audio=supply_audio
        self.events=[]
        self.options={}

    def stream(self,**opts):
        parent=self
        self.options=opts

        class Input:
            def __enter__(self):
                parent.events.append('open')
                if parent.supply_audio:
                    capture=np.array([[.25],[-.5]],dtype=np.float32)
                    opts['callback'](capture,len(capture),None,None)
                    capture[:]=99
                return self

            def __exit__(self,*_):
                parent.events.append('close')

        return Input()


class ForegroundPTT(unittest.TestCase):
    def fixture(self, capture, start, after):
        keyboard=SimpleNamespace(getwch=Mock(side_effect=[*start,*after]), kbhit=Mock(return_value=bool(after)))
        sound=SimpleNamespace(InputStream=capture.stream)
        return patch.dict(sys.modules,{'sounddevice':sound,'msvcrt':keyboard}),keyboard

    def test_open_after_enter_and_stop_on_enter_with_selected_microphone(self):
        recorder=Capture()
        env,keyboard=self.fixture(recorder,['x','\r'],['\r'])
        with env, patch.object(assistant.os,'name','nt'), redirect_stdout(StringIO()):
            audio=assistant.record_once(device=6)
        self.assertEqual(recorder.events,['open','close'])
        self.assertEqual(keyboard.getwch.call_count,3)
        self.assertEqual(recorder.options['device'],6)
        self.assertEqual(recorder.options['samplerate'],16000)
        self.assertEqual(recorder.options['channels'],1)
        self.assertEqual(audio.tolist(),[.25,-.5])
        self.assertEqual(audio.dtype,np.float32)

    def test_maximum_duration_stops_and_closes_without_real_wait(self):
        recorder=Capture()
        env,_=self.fixture(recorder,['\r'],[])
        show=StringIO()
        with env, patch.object(assistant.os,'name','nt'), redirect_stdout(show):
            with patch.object(assistant.time,'monotonic',side_effect=[100.,100.,119.95,120.]), \
                 patch.object(assistant.time,'sleep') as sleep:
                audio=assistant.record_once()
        self.assertEqual(recorder.events,['open','close'])
        self.assertEqual(sleep.call_count,2)
        self.assertEqual(audio.size,2)
        self.assertIn('20-second limit',show.getvalue())

    def test_empty_capture_closes_and_signals_recovery(self):
        recorder=Capture(supply_audio=False)
        env,_=self.fixture(recorder,['\r'],['\r'])
        with env, patch.object(assistant.os,'name','nt'), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(RuntimeError,'No microphone audio'):
                assistant.record_once()
        self.assertEqual(recorder.events,['open','close'])

    def test_interrupt_after_open_closes_stream(self):
        recorder=Capture()
        env,keyboard=self.fixture(recorder,['\r'],[])
        keyboard.kbhit.side_effect=KeyboardInterrupt
        with env, patch.object(assistant.os,'name','nt'), redirect_stdout(StringIO()):
            with self.assertRaises(KeyboardInterrupt):assistant.record_once()
        self.assertEqual(recorder.events,['open','close'])

    def test_microphone_failure_falls_back_to_text_without_network(self):
        warning=StringIO()
        with patch.multiple(assistant,load_config=Mock(return_value={'url':'stub','model':'test'}),
                            discover_models=Mock(return_value=['test']),
                            record_once=Mock(side_effect=OSError('device removed')),
                            process_turn=Mock(return_value=('local','local answer')),
                            speak=Mock()), \
             patch('builtins.input',side_effect=['/status 46','/quit']), \
             redirect_stderr(warning), redirect_stdout(StringIO()):
            self.assertEqual(assistant.main(['--no-speech','--device','6']),0)
            assistant.record_once.assert_called_once_with(device=6)
            assistant.process_turn.assert_called_once()
            self.assertEqual(assistant.process_turn.call_args.args[0],'/status 46')
            assistant.speak.assert_called_once_with('local answer',enabled=False)
        self.assertIn('Switching to typed input',warning.getvalue())


if __name__=='__main__':
    unittest.main()
