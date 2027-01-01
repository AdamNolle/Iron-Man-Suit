# Pico lighting firmware

This is the firmware for the **archived A0 KiCad lighting alternate**. For the active **C1** wearable build, follow the [tool-free lighting guide](../../electronics/TOOL-FREE.md). C1 uses matched commercial USB banks and steady white modules with independent local controls.

The original Raspberry Pi Pico runs this MicroPython application on the [A0 lighting carrier](../../electronics/README.md). GP2 drives the 16-pixel chest ring. GP3 and GP4 each address eight RGB slots, starting with one dark Flora v3 repeater followed by seven visible pixels in the wearer’s left or right Jewel. GP6 reads the mode button. GP28 monitors the lamp rail through the carrier’s divider.

## Install and run

1. Disconnect the lighting power harness and all three lights. With the Pico seated on the carrier or on its own, hold **BOOTSEL** while connecting a USB data cable. Release it when the `RPI-RP2` drive appears. Download and copy the stable UF2 for **RPI_PICO** to the drive. The Pico restarts. [Official MicroPython build for the RP2040 Pico](https://micropython.org/download/RPI_PICO/)
2. Close other serial terminals. Install `mpremote` on the host and transfer the application from the repository root. The `auto` connection selects an attached MicroPython device. If more than one is attached, run `mpremote connect list` and specify the Pico port in place of `auto`. [mpremote manual](https://docs.micropython.org/en/latest/reference/mpremote.html)

   ```text
   python -m pip install mpremote
   mpremote connect auto fs cp firmware/lighting/control.py :control.py
   mpremote connect auto fs cp firmware/lighting/main.py :main.py
   mpremote connect auto reset
   ```

3. Unplug USB and turn the battery master switch off. Fit the verified harness and lamp connectors. Follow the [bench bring-up](../../electronics/lighting/BUILD.md#test-on-the-bench) before wearing the lights. The programmed Pico starts in the dark mode when the switched 5 V rail is enabled.

| Action | Result |
| --- | --- |
| Switch power on | All three zones start dark after the rail qualifies |
| Short press and release | Cycle dark, cool white, warm white, cool chest only, then dark |
| Hold for about one second | Clear all three zones immediately after the hold qualifies. Release keeps them dark |
| Turn the master switch off | Cut power to the carrier and lamps |

The RGB limit is 48 per channel on the 0–255 scale. Static frames refresh twice per second. Following a dip, the next qualified rail state starts at dark and requires a fresh press. A button already held when power comes up must be released before it can trigger a mode. The hardware watchdog runs only after the lamp rail qualifies. Each palm stream explicitly sends black in the repeater slot on every write, including the optional bench sequence and blackout frames.

## Run the wired bench test

1. With both USB and the bench supply off, connect the validated loads. Put the bench supply at 5.00 V and set the appropriate current limit from the build guide. Keep its output off. Connect Pico USB and wait for the Pico to start. Remove the battery pack from the test setup.
2. Run the command below. Turn on bench 5 V when prompted. With the repeater covers open, verify both repeaters stay dark while each lamp runs red, green and blue. The chest should show 16 visible pixels and each Jewel seven. The script then runs 15 seconds of capped white for meter and scope checks. Measure at both repeaters and both palms, then finish the flex test with the lids fitted. Switch off the source and unplug USB before changing connectors.

   ```text
   mpremote connect auto run firmware/lighting/bench.py
   ```

`mpremote` interrupts the normal application to run the check. Start this procedure with the Pico freshly booted on USB and the lamp supply off so the application’s watchdog is idle. The carrier’s Schottky path keeps USB service power off the lamp rail. Reconnect only the battery harness for normal operation.

## Host verification

```text
python -m unittest discover -s firmware/lighting -v
python -m compileall -q firmware/lighting
```

The host tests cover brightness and branch mapping, button debounce, boot with a held button, long-press blackout and timer wrap, and rail qualification with hysteresis. The three deployable files also compiled with MicroPython `mpy-cross` v1.29.0. Complete the physical acceptance steps on the fabricated assembly. The [MicroPython RP2 reference](https://docs.micropython.org/en/latest/rp2/quickref.html) describes the Pico’s ADC, NeoPixel driver and watchdog interfaces.
