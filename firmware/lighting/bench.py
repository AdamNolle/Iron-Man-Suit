"""Optional bench-only lamp identification and current measurement."""

from time import sleep_ms, ticks_diff, ticks_ms

from machine import ADC, Pin
from neopixel import NeoPixel

from control import BLACK, CHANNEL_LIMIT, FRAMES, RAIL_CLEAR_ADC, RailGate
from main import SENSE_PIN, make_lights, write_frame

POWER_WAIT_MS = 20000


def show(lights, sense, rail, frame, milliseconds):
    started = ticks_ms()
    while ticks_diff(ticks_ms(), started) < milliseconds:
        if not rail.update(sense.read_u16(), ticks_ms()):
            raise RuntimeError('5 V rail dropped during lamp test')
        write_frame(lights, frame)
        sleep_ms(100)


def run():
    lights = make_lights(Pin, NeoPixel)
    sense = ADC(Pin(SENSE_PIN))
    rail = RailGate(ticks_diff)
    started = ticks_ms()
    print('Switch on the measured bench 5 V supply within 20 seconds')
    while not rail.update(sense.read_u16(), ticks_ms()):
        if ticks_diff(ticks_ms(), started) >= POWER_WAIT_MS:
            raise RuntimeError('The 5 V rail did not reach its enable threshold')
        sleep_ms(10)

    try:
        for channel, name in enumerate(('chest', 'left palm', 'right palm')):
            print(name, 'red / green / blue')
            for color in ((24, 0, 0), (0, 24, 0), (0, 0, 24)):
                frame = [BLACK, BLACK, BLACK]
                frame[channel] = color
                show(lights, sense, rail, frame, 1500)
        print('Check both arm repeaters remain dark, including during the capped white test')
        print('Current and voltage check, capped white for 15 seconds')
        white = (CHANNEL_LIMIT, CHANNEL_LIMIT, CHANNEL_LIMIT)
        show(lights, sense, rail, (white, white, white), 15000)
    finally:
        if sense.read_u16() >= RAIL_CLEAR_ADC:
            write_frame(lights, FRAMES[0])


if __name__ == '__main__':
    run()
