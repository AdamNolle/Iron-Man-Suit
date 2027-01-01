"""Timing and color policy shared by the Pico runtime and host tests."""

CHANNEL_LIMIT = 48
BLACK = (0, 0, 0)
# Each row is GPIO, total addressed pixels, and whether pixel zero is a dark repeater.
PIXEL_LAYOUT = ((2, 16, False), (3, 8, True), (4, 8, True))

# Each frame lists the RGB colors for the chest, wearer's left palm and right palm.
FRAMES = (
    (BLACK, BLACK, BLACK),
    ((24, 36, 48), (16, 28, 40), (16, 28, 40)),
    ((48, 40, 32), (34, 30, 24), (34, 30, 24)),
    ((16, 24, 32), BLACK, BLACK),
)

DEBOUNCE_MS = 35
BLACKOUT_HOLD_MS = 900
RAIL_QUALIFY_MS = 100

# Approximate nominal input voltages for a 3.3 V, 16-bit ADC and a 1:1 divider.
# Confirm these transitions at TP1 on the actual hardware during bring-up.
RAIL_ENABLE_ADC = 46600   # 4.69 V
RAIL_DISABLE_ADC = 45400  # 4.57 V
RAIL_CLEAR_ADC = 44680    # 4.50 V


def bounded_rgb(color):
    red, green, blue = color
    return (
        max(0, min(CHANNEL_LIMIT, red)),
        max(0, min(CHANNEL_LIMIT, green)),
        max(0, min(CHANNEL_LIMIT, blue)),
    )


class RailGate:
    """Qualify power on a rising rail and inhibit frames during a voltage dip."""

    def __init__(self, ticks_diff):
        self.ticks_diff = ticks_diff
        self.high_since = None
        self.ready = False

    def update(self, reading, now):
        if self.ready:
            if reading < RAIL_DISABLE_ADC:
                self.ready = False
                self.high_since = None
        elif reading < RAIL_ENABLE_ADC:
            self.high_since = None
        elif self.high_since is None:
            self.high_since = now
        elif self.ticks_diff(now, self.high_since) >= RAIL_QUALIFY_MS:
            self.ready = True
        return self.ready


class ModeButton:
    """Advance on a short release and clear on a sustained press."""

    def __init__(self, ticks_diff):
        self.ticks_diff = ticks_diff
        self.reset()

    def reset(self):
        self.mode = 0
        self.sample = None
        self.sample_since = None
        self.stable = None
        self.pressed_since = None

    def update(self, pressed, now):
        if pressed != self.sample:
            self.sample = pressed
            self.sample_since = now

        if self.sample != self.stable and self.ticks_diff(now, self.sample_since) >= DEBOUNCE_MS:
            previous = self.stable
            self.stable = self.sample
            if self.stable and previous is False:
                self.pressed_since = now
            elif not self.stable and self.pressed_since is not None:
                if self.ticks_diff(now, self.pressed_since) >= BLACKOUT_HOLD_MS:
                    self.mode = 0
                else:
                    self.mode = (self.mode + 1) % len(FRAMES)
                self.pressed_since = None

        if self.pressed_since is not None and self.ticks_diff(now, self.pressed_since) >= BLACKOUT_HOLD_MS:
            self.mode = 0
            self.pressed_since = None

        return self.mode
