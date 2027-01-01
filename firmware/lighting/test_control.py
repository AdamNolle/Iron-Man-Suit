import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from control import (
    BLACK,
    CHANNEL_LIMIT,
    FRAMES,
    PIXEL_LAYOUT,
    RAIL_DISABLE_ADC,
    RAIL_ENABLE_ADC,
    ModeButton,
    RailGate,
    bounded_rgb,
)
from main import make_lights, run, write_frame


PERIOD = 4096


def ticks_diff(current, earlier):
    return (current - earlier + PERIOD // 2) % PERIOD - PERIOD // 2


class ButtonTest(unittest.TestCase):
    def setUp(self):
        self.button = ModeButton(ticks_diff)

    def sample(self, down, first, second):
        self.button.update(down, first % PERIOD)
        return self.button.update(down, second % PERIOD)

    def test_short_presses_cycle_modes_after_a_stable_release(self):
        self.sample(False, 0, 80)
        for index in range(1, len(FRAMES) + 1):
            press = 200 * index
            self.assertEqual(self.sample(True, press, press + 36), index - 1)
            self.assertEqual(self.sample(False, press + 80, press + 116), index % len(FRAMES))

    def test_release_bounce_is_ignored_and_long_press_clears_once(self):
        self.sample(False, 0, 50)
        self.sample(True, 80, 120)
        self.assertEqual(self.sample(False, 135, 150), 0)
        self.assertEqual(self.sample(True, 160, 190), 0)
        self.assertEqual(self.sample(False, 230, 270), 1)
        self.assertEqual(self.sample(True, 300, 340), 1)
        self.assertEqual(self.button.update(True, 1240), 0)
        self.assertEqual(self.sample(False, 1440, 1480), 0)

    def test_held_button_at_boot_or_after_reset_must_release(self):
        self.assertEqual(self.sample(True, 0, 1000), 0)
        self.assertEqual(self.sample(False, 1030, 1070), 0)
        self.sample(True, 1100, 1140)
        self.assertEqual(self.sample(False, 1190, 1230), 1)
        self.button.reset()
        self.assertEqual(self.sample(True, 1260, 1360), 0)
        self.assertEqual(self.sample(False, 1400, 1440), 0)

    def test_timer_wrap(self):
        self.sample(False, 3850, 3930)
        self.sample(True, 4070, 4110)
        self.assertEqual(self.sample(False, 4190, 4230), 1)
        self.sample(True, 4250, 4290)
        self.assertEqual(self.button.update(True, 5200 % PERIOD), 0)


class RailTest(unittest.TestCase):
    def test_usb_only_or_low_voltage_inhibits_lamps(self):
        rail = RailGate(ticks_diff)
        keep_inhibited = (0, 123, RAIL_DISABLE_ADC, RAIL_ENABLE_ADC - 1, 0)
        self.assertFalse(any(rail.update(value, index * 150) for index, value in enumerate(keep_inhibited)))

    def test_rising_qualification_and_lower_drop_threshold(self):
        rail = RailGate(ticks_diff)
        self.assertFalse(rail.update(RAIL_ENABLE_ADC, 3990))
        self.assertFalse(rail.update(RAIL_ENABLE_ADC, 4020))
        self.assertFalse(rail.update(RAIL_ENABLE_ADC - 1, 4045))
        self.assertFalse(rail.update(RAIL_ENABLE_ADC, 4060))
        self.assertTrue(rail.update(RAIL_ENABLE_ADC, 4160 % PERIOD))
        self.assertTrue(rail.update(RAIL_DISABLE_ADC, 4180 % PERIOD))
        self.assertFalse(rail.update(RAIL_DISABLE_ADC - 1, 4200 % PERIOD))
        self.assertFalse(rail.update(RAIL_ENABLE_ADC, 4210 % PERIOD))


class FrameTest(unittest.TestCase):
    def test_color_limit_and_off_frame(self):
        self.assertEqual(FRAMES[0], (BLACK, BLACK, BLACK))
        self.assertEqual(bounded_rgb((-2, 70, 10)), (0, CHANNEL_LIMIT, 10))
        for frame in FRAMES:
            self.assertEqual(len(frame), 3)
            for color in frame:
                self.assertEqual(bounded_rgb(color), color)

    def test_branches_are_separate_and_clamped_at_write(self):
        class Pin:
            OUT = 1

            def __init__(self, gpio, mode, value):
                self.gpio = gpio
                self.mode = mode
                self.value = value

        class NeoPixel:
            def __init__(self, pin, count):
                self.pin = pin
                self.count = count
                self.writes = []
                self.colors = [BLACK] * count

            def fill(self, color):
                self.colors[:] = [color] * self.count

            def __setitem__(self, slot, color):
                self.colors[slot] = color

            def write(self):
                self.writes.append(self.colors.copy())

        lights = make_lights(Pin, NeoPixel)
        self.assertEqual([(p.pin.gpio, p.count) for p in lights], [(2, 16), (3, 8), (4, 8)])
        self.assertEqual(tuple(row[2] for row in PIXEL_LAYOUT), (False, True, True))
        self.assertTrue(all(p.pin.value == 0 and p.pin.mode == Pin.OUT for p in lights))
        write_frame(lights, ((100, 9, 8), (99, 22, 4), (1, 2, 3)))
        self.assertEqual([p.writes for p in lights], [
            [[(48, 9, 8)] * 16], [[BLACK] + [(48, 22, 4)] * 7], [[BLACK] + [(1, 2, 3)] * 7],
        ])
        write_frame(lights, FRAMES[0])
        self.assertEqual([p.writes[-1] for p in lights], [[BLACK] * 16, [BLACK] * 8, [BLACK] * 8])


class RuntimeTest(unittest.TestCase):
    def simulate(self, voltage_at, pressed_at, stop_at):
        frames = []
        watchdog_starts = []
        now = 0

        class Pin:
            OUT = 1
            IN = 0

            def __init__(self, gpio, mode=None, value=None):
                self.gpio = gpio

            def value(self):
                return int(not pressed_at(now))

        class ADC:
            def __init__(self, pin):
                self.pin = pin

            def read_u16(self):
                return voltage_at(now)

        class WDT:
            def __init__(self, timeout):
                watchdog_starts.append((now, timeout))

            def feed(self):
                pass

        class NeoPixel:
            def __init__(self, pin, count):
                self.pin = pin
                self.colors = [BLACK] * count

            def fill(self, color):
                self.colors[:] = [color] * len(self.colors)

            def __setitem__(self, slot, color):
                self.colors[slot] = color

            def write(self):
                frames.append((now, self.pin.gpio, tuple(self.colors)))

        def sleep(duration):
            nonlocal now
            now += duration
            if now >= stop_at:
                raise KeyboardInterrupt

        modules = {
            'machine': SimpleNamespace(ADC=ADC, Pin=Pin, WDT=WDT),
            'neopixel': SimpleNamespace(NeoPixel=NeoPixel),
            'time': SimpleNamespace(sleep_ms=sleep, ticks_ms=lambda: now, ticks_diff=ticks_diff),
        }
        with patch.dict(sys.modules, modules):
            with self.assertRaises(KeyboardInterrupt):
                run()
        return frames, watchdog_starts

    def test_usb_only_does_not_transmit_or_arm_watchdog(self):
        frames, watchdog = self.simulate(lambda _: 0, lambda t: 200 <= t < 400, 700)
        self.assertEqual(frames, [])
        self.assertEqual(watchdog, [])

    def test_real_loop_recovers_from_low_rail_in_dark_mode(self):
        def measured_rail(now):
            if now < 100 or 560 <= now < 650:
                return 0
            return RAIL_ENABLE_ADC

        def button_down(now):
            return 260 <= now < 360 or 600 <= now < 820

        frames, watchdog = self.simulate(measured_rail, button_down, 900)
        chest_frames = [(time, colors[0]) for time, gpio, colors in frames if gpio == 2]
        self.assertEqual(chest_frames, [(200, BLACK), (400, FRAMES[1][0]), (750, BLACK), (900, BLACK)])
        palm_frames = [colors for _, gpio, colors in frames if gpio in (3, 4)]
        self.assertTrue(all(colors[0] == BLACK and len(colors) == 8 for colors in palm_frames))
        self.assertIn((BLACK,) + (FRAMES[1][1],) * 7, palm_frames)
        self.assertEqual(watchdog, [(200, 3000)])


if __name__ == '__main__':
    unittest.main()
