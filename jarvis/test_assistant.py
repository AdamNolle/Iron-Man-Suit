"""Offline checks for the local client; no microphone, network or audible output."""
import json
import sys
import threading
import types
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from jarvis import assistant


class StubOllama(BaseHTTPRequestHandler):
    requests = []

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"models": [{"name": "jarvis-suit:latest"}]}).encode())

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).requests.append(body)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if self.path == "/api/show":
            result = {"details": {"family": "gemma3", "parameter_size": "4B", "quantization_level": "Q4_K_M"},
                      "system": "You are J.A.R.V.I.S. for the wearer's Mark 43 or Mark 46. You have no access to suit actuators.",
                      "modelfile": "FROM gemma3:4b\\nSYSTEM You are J.A.R.V.I.S."}
        else:
            result = {"message": {"role": "assistant", "content": "At your service."}}
        self.wfile.write(json.dumps(result).encode())

    def log_message(self, *_args):
        pass


class FakeWorkshop:
    def records(self):
        return {
            "C-H10": {"id": "C-H10", "name": "Shared crown plate", "geometry": "PRIVATE_GEOMETRY", "notes": "PRIVATE_MANIFEST_NOTE"},
            "43-H10": {"id": "43-H10", "name": "Mark 43 faceplate", "measurements": "PRIVATE_MEASUREMENTS"},
            "46-H10": {"id": "46-H10", "name": "Mark 46 faceplate", "path": "PRIVATE_PATH"},
            "C-C01": {"id": "C-C01", "name": "Shared crown plate", "geometry": "PRIVATE_GEOMETRY"},
        }

    def load(self, name, default=None):
        if name == "manifest.json":
            return {"revision": "test-current"}
        if name == "plates.json":
            return {"manifestRevision": "test-current"}
        if name == "progress.json":
            return {"parts": {
                "C-H10": {"state": "checked", "note": "PRIVATE_PROGRESS_NOTE", "finish": "primed"},
                "43-H10": {"state": "made", "note": "PRIVATE_PROGRESS_NOTE"},
                "46-H10": {"state": "installed", "note": "PRIVATE_PROGRESS_NOTE"},
                "C-C01": {"state": "pending", "note": "PRIVATE_PROGRESS_NOTE"},
            }}
        return default

    def plate_index(self):
        return {
            "common-helmet-01": {"id": "common-helmet-01", "parts": [{"id": "C-H10"}], "file": "PRIVATE_FILE_PATH"},
            "mark43-helmet-01": {"id": "mark43-helmet-01", "parts": [{"id": "43-H10"}]},
            "mark46-helmet-01": {"id": "mark46-helmet-01", "parts": [{"id": "46-H10"}]},
            "common-chest-07": {"id": "common-chest-07", "parts": [{"id": "C-C01"}]},
        }


class ClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), StubOllama)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def test_model_discovery_and_chat_round_trip(self):
        self.assertEqual(assistant.discover_models(self.url), ["jarvis-suit:latest"])
        reply = assistant.chat(self.url, "jarvis-suit:latest", [{"role": "user", "content": "Hello"}], "Be concise.")
        self.assertEqual(reply, "At your service.")
        self.assertEqual(StubOllama.requests[-1]["messages"][0]["content"], "Be concise.")

    def test_read_only_model_check_reads_tags_and_show(self):
        from jarvis.model_check import check_model
        result = check_model(self.url, "jarvis-suit:latest")
        self.assertEqual(result["family"], "gemma3")
        self.assertEqual(result["parameter_size"], "4B")
        self.assertTrue(result["has_system_prompt"])
        self.assertTrue(result["has_modelfile"])
        self.assertTrue(result["persona_consistent"])
        self.assertEqual(StubOllama.requests[-1], {"name": "jarvis-suit:latest"})

    def test_model_check_rejects_non_loopback_before_network(self):
        from jarvis.model_check import check_model
        with self.assertRaisesRegex(ValueError, "loopback"):
            check_model("http://example.invalid:11434", "jarvis-suit:latest")

    def test_install_if_missing_leaves_existing_alias_untouched(self):
        from jarvis.model_check import install_if_missing
        before = len(StubOllama.requests)
        self.assertFalse(install_if_missing(self.url, "jarvis-suit:latest"))
        self.assertEqual(len(StubOllama.requests), before)

    def test_synthetic_audio_to_text_to_stub_ollama_and_muted_sapi(self):
        # A synthetic 440 Hz signal exercises the audio input boundary without a microphone.
        import numpy as np
        sample = np.sin(np.arange(16000, dtype=np.float32) * (2 * np.pi * 440 / 16000))
        observed = {}

        class FakeModel:
            def __init__(self, name, **kwargs):
                observed["model"] = name

            def transcribe(self, audio, **kwargs):
                observed["samples"] = len(audio)
                return iter([types.SimpleNamespace(text="Hello Jarvis.")]), None

        fake_module = types.SimpleNamespace(WhisperModel=FakeModel)
        with patch.dict(sys.modules, {"faster_whisper": fake_module}):
            spoken_text = assistant.transcribe(sample, "tiny.en")
        answer = assistant.chat(self.url, "jarvis-suit:latest", [{"role": "user", "content": spoken_text}], "Be concise.")
        with patch("jarvis.assistant.subprocess.Popen") as popen:
            assistant.speak(answer, enabled=False)
            popen.assert_not_called()
        self.assertEqual(spoken_text, "Hello Jarvis.")
        self.assertEqual(answer, "At your service.")
        self.assertEqual(observed, {"model": "tiny.en", "samples": 16000})

    def test_spoken_and_typed_status_commands_are_local(self):
        from jarvis.workshop_status import local_answer
        api = FakeWorkshop()
        slash = local_answer("/status 43", api)
        spoken = local_answer("suit status Mark forty six.", api)
        self.assertIn("Mark 43: 1 parts (pending 0, made 1, checked 0, installed 0)", slash)
        self.assertIn("Shared Common: 2 parts (pending 1, made 0, checked 1, installed 0)", slash)
        self.assertIn("Mark 46: 1 parts (pending 0, made 0, checked 0, installed 1)", spoken)
        self.assertNotIn("PRIVATE_PROGRESS_NOTE", slash + spoken)
        self.assertIsNone(local_answer("What should I paint next?", api))

    def test_realistic_stt_transcriptions_resolve_mark_and_common_parts(self):
        from jarvis.workshop_status import local_answer
        api = FakeWorkshop()
        mark_part = local_answer("Where is Mark 46H10?", api)
        status = local_answer("Status for mark 43.", api)
        common_part = local_answer("Where is CC-01?", api)
        self.assertIn("46-H10, Mark 46 faceplate", mark_part)
        self.assertIn("Mark 43: 1 parts", status)
        self.assertIn("C-C01, Shared crown plate", common_part)

    def test_part_lookup_whitelists_fields_and_only_reads_plate_ids(self):
        from jarvis.workshop_status import local_answer
        api = FakeWorkshop()
        answer = local_answer("part 46 H 10", api)
        self.assertEqual(answer, "46-H10, Mark 46 faceplate. Progress: installed. Print plates: mark46-helmet-01.")
        for forbidden in ("PRIVATE_GEOMETRY", "PRIVATE_MEASUREMENTS", "PRIVATE_PATH", "PRIVATE_PROGRESS_NOTE", "PRIVATE_FILE_PATH"):
            self.assertNotIn(forbidden, answer)
        common = local_answer("/part C-H10", api)
        self.assertIn("C-H10, Shared crown plate. Progress: checked. Print plates: common-helmet-01.", common)

    def test_part_lookup_suppresses_plate_ids_from_stale_revision(self):
        from jarvis.workshop_status import local_answer

        class StalePlateRevision(FakeWorkshop):
            def load(self, name, default=None):
                if name == "plates.json":
                    return {"manifestRevision": "old-revision"}
                return super().load(name, default)

        answer = local_answer("Where is Mark 46H10?", StalePlateRevision())
        self.assertIn("Progress: installed.", answer)
        self.assertIn("temporarily unavailable", answer)
        self.assertNotIn("mark46-helmet-01", answer)

    def test_local_turn_never_enters_ollama_or_history(self):
        api = FakeWorkshop()
        messages = [{"role": "user", "content": "ordinary prior question"},
                    {"role": "assistant", "content": "ordinary prior answer"}]
        before = list(messages)
        remote_calls = []

        def local_fn(text):
            from jarvis.workshop_status import local_answer
            return local_answer(text, api)

        def remote_chat(*args):
            remote_calls.append(args)
            return "remote answer"

        destination, answer = assistant.process_turn("/part 46-H10", messages, "local", "stub", "persona",
                                                      chat_fn=remote_chat, local_fn=local_fn)
        self.assertEqual(destination, "local")
        self.assertEqual(messages, before)
        self.assertEqual(remote_calls, [])
        self.assertNotIn(answer, messages)

        destination, answer = assistant.process_turn("normal question", messages, "local", "stub", "persona",
                                                      chat_fn=remote_chat, local_fn=local_fn)
        self.assertEqual(destination, "remote")
        self.assertEqual(len(remote_calls), 1)
        self.assertNotIn("/part 46-H10", [item.get("content") for item in remote_calls[-1][2]])
        self.assertNotIn("Mark 46 faceplate", [item.get("content") for item in remote_calls[-1][2]])

    def test_local_data_failure_is_not_forwarded(self):
        messages = []
        remote_calls = []

        def broken_local(_text):
            raise OSError("PRIVATE_PATH")

        destination, answer = assistant.process_turn("/status 43", messages, "local", "stub", "persona",
                                                      chat_fn=lambda *args: remote_calls.append(args),
                                                      local_fn=broken_local)
        self.assertEqual(destination, "local")
        self.assertIn("local workshop status is unavailable", answer)
        self.assertNotIn("PRIVATE_PATH", answer)
        self.assertEqual(messages, [])
        self.assertEqual(remote_calls, [])

    def test_bad_local_command_stays_local_and_returns_usage(self):
        from jarvis.workshop_status import local_answer
        self.assertIn("Use /status 43", local_answer("/status 45", FakeWorkshop()))
        self.assertIn("Use /part", local_answer("/part not a part", FakeWorkshop()))


if __name__ == "__main__":
    unittest.main()
