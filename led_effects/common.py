"""Shared LED-effect infrastructure: palettes and base classes.

Each effect produces a list of (r, g, b) tuples of length num_leds. Byte
ordering for the strip is applied later at render time, not here.
"""

import random

PALETTES = {
    "rainbow": [
        (255, 0, 0), (255, 255, 0), (0, 255, 0),
        (0, 255, 255), (0, 0, 255), (255, 0, 255), (255, 0, 0),
    ],
    "fire":    [(0, 0, 0), (128, 0, 0), (255, 0, 0), (255, 128, 0), (255, 255, 0), (255, 255, 255)],
    "ocean":   [(0, 0, 32), (0, 64, 128), (0, 128, 255), (128, 255, 255)],
    "sunset":  [(20, 0, 40), (255, 0, 128), (255, 128, 0), (255, 220, 80)],
    "forest":  [(0, 16, 0), (0, 80, 16), (32, 160, 32), (180, 220, 80)],
    "purples": [(20, 0, 40), (80, 0, 160), (180, 80, 255), (255, 200, 255)],
    "purplesgreens": [(40, 0, 40), (0, 16, 0), (20, 0, 20), (0, 32, 0)],
    "lava":      [(0, 0, 0), (60, 0, 0), (200, 30, 0), (255, 100, 0), (255, 200, 60), (255, 50, 0)],
    "embers":    [(0, 0, 0), (40, 0, 0), (160, 20, 0), (255, 80, 20), (90, 10, 0)],
    "arctic":    [(8, 16, 32), (40, 100, 180), (140, 200, 255), (240, 255, 255), (180, 220, 240)],
    "neon":      [(255, 0, 200), (0, 255, 240), (200, 255, 0), (255, 60, 200)],
    "synthwave": [(20, 0, 60), (255, 0, 180), (80, 0, 200), (0, 220, 255), (60, 0, 120)],
    "cyberpunk": [(0, 0, 0), (0, 40, 0), (0, 120, 30), (40, 220, 60), (160, 255, 180), (0, 60, 10)],
    "autumn":    [(30, 8, 0), (180, 50, 0), (220, 110, 0), (240, 180, 30), (110, 50, 10)],
    "tropical":  [(0, 100, 100), (40, 220, 200), (255, 200, 80), (255, 100, 80), (200, 50, 150)],
    "mint":      [(0, 30, 30), (40, 180, 140), (160, 240, 200), (240, 255, 240), (60, 200, 180)],
    "candy":     [(255, 60, 160), (40, 200, 180), (255, 180, 40), (160, 60, 240), (255, 100, 200)],
    "berry":     [(20, 0, 20), (120, 0, 60), (220, 0, 100), (255, 80, 160), (140, 0, 80)],
    "citrus":    [(255, 240, 60), (255, 160, 0), (180, 220, 0), (255, 200, 40)],
}


def palette_gradient(stops, num_leds, loop=False):
    """Linearly interpolate a list of (r, g, b) stops across num_leds.

    `stops` may be a palette name from PALETTES or a list of (r, g, b) tuples.
    When `loop=True`, the gradient ends back at the starting color so the
    palette tiles seamlessly when scrolled.
    """
    if isinstance(stops, str):
        stops = PALETTES[stops]
    if num_leds <= 0:
        return []
    if num_leds == 1 or len(stops) == 1:
        return [tuple(stops[0])] * num_leds
    if loop:
        # Append a wrap-around stop and divide by num_leds (not num_leds - 1) so
        # the last LED lands just before the start color instead of on it —
        # otherwise tiling would show the start color twice in a row.
        stops = list(stops) + [tuple(stops[0])]
        denom = num_leds
    else:
        denom = num_leds - 1

    n_segments = len(stops) - 1
    out = []
    for i in range(num_leds):
        pos = i * n_segments / denom
        idx = int(pos)
        if idx >= n_segments:
            out.append(tuple(stops[-1]))
            continue
        frac = pos - idx
        a, b = stops[idx], stops[idx + 1]
        out.append((
            int(a[0] + (b[0] - a[0]) * frac),
            int(a[1] + (b[1] - a[1]) * frac),
            int(a[2] + (b[2] - a[2]) * frac),
        ))
    return out


class Effect:
    """Base for all effects: call with (pixels, brightness 0-255) to get a frame.

    `pixels` is the current palette spread over the strip, one color per LED.
    """
    def __init__(self, num_leds, color_mode="palette_linear", color=(255, 255, 255)):
        self.num_leds = num_leds
        self.color_mode = color_mode
        self.color = tuple(color)

    def recolor(self):
        """Drop any remembered colors, because the palette or color changed."""


class ColoredEffect(Effect):
    """Base for effects that produce one stable color per LED each frame.

    color_mode:
      - "solid":          every LED uses `color`
      - "palette_linear": LED i uses pixels[i] (rotates with the palette)
      - "palette_random": LED i uses a random palette color, snapshotted on
                          first call so the assignment stays stable across frames
                          (otherwise it would flicker every frame). recolor()
                          takes a new snapshot.
    """
    def __init__(self, num_leds, color_mode="palette_linear", color=(255, 255, 255)):
        super().__init__(num_leds, color_mode, color)
        self._random_colors = None

    def recolor(self):
        self._random_colors = None

    def _resolve_colors(self, pixels):
        if self.color_mode == "solid":
            return [self.color] * self.num_leds
        if self.color_mode == "palette_linear":
            return list(pixels)
        if self._random_colors is None:
            self._random_colors = [random.choice(pixels) for _ in range(self.num_leds)]
        return self._random_colors
