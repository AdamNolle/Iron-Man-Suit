"""Lighting firmware for the original Raspberry Pi Pico on carrier A0."""

from control import BLACK, FRAMES, PIXEL_LAYOUT, RAIL_CLEAR_ADC, bounded_rgb, ModeButton, RailGate

MODE_PIN = 6
SENSE_PIN = 28
POLL_MS = 10
REFRESH_MS = 500
WATCHDOG_MS = 3000


def make_lights(pin_type, pixel_type):
    # Drive data low before the first qualified frame. The carrier also pulls GP2–4 low.
    return tuple(pixel_type(pin_type(gpio, pin_type.OUT, value=0), count)
                 for gpio, count, _ in PIXEL_LAYOUT)


def write_frame(lights, frame):
    for lamp, color, (_, _, dark_repeater) in zip(lights, frame, PIXEL_LAYOUT):
        lamp.fill(bounded_rgb(color))
        if dark_repeater:
            lamp[0] = BLACK
        lamp.write()


def run():
    from time import sleep_ms, ticks_diff, ticks_ms

    from machine import ADC, Pin, WDT
    from neopixel import NeoPixel

    lights = make_lights(Pin, NeoPixel)
    switch = Pin(MODE_PIN, Pin.IN)  # Carrier R4 supplies the pull-up.
    sense = ADC(Pin(SENSE_PIN))
    rail = RailGate(ticks_diff)
    button = ModeButton(ticks_diff)
    previous_mode = None
    last_frame_at = None
    watchdog = None

    try:
        while True:
            now = ticks_ms()
            reading = sense.read_u16()
            if rail.update(reading, now):
                mode = button.update(switch.value() == 0, now)
                if mode != previous_mode or ticks_diff(now, last_frame_at) >= REFRESH_MS:
                    write_frame(lights, FRAMES[mode])
                    previous_mode = mode
                    last_frame_at = now
                if watchdog is None:
                    watchdog = WDT(timeout=WATCHDOG_MS)
            elif previous_mode is not None:
                if reading >= RAIL_CLEAR_ADC:
                    write_frame(lights, FRAMES[0])
                button.reset()
                previous_mode = None

            if watchdog is not None:
                watchdog.feed()
            sleep_ms(POLL_MS)
    finally:
        if rail.ready and sense.read_u16() >= RAIL_CLEAR_ADC:
            write_frame(lights, FRAMES[0])


if __name__ == '__main__':
    run()
