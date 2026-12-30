"""Owns the current settings and effect, and renders frames.

The audio loop calls render() while web requests change settings on another
thread, so every public method takes the lock.
"""

import colorsys
import random
import threading
import time
from dataclasses import asdict

import settings
from led_effects.common import PALETTES, palette_gradient
from led_effects.cube import RisingEmbers, VolumeMeter
from led_effects.linear import Agents, Pulse, Twinkle

LINEAR_EFFECTS = {"pulse": Pulse, "twinkle": Twinkle, "agents": Agents}
CUBE_EFFECTS = {"volume_meter": VolumeMeter, "embers": RisingEmbers}

# A peak is the level rising to PEAK_LEVEL, the same rule Agents uses to flip
# direction. It counts again once the level has dropped back below.
PEAK_LEVEL = 0.9 * 255

# These effects treat both palette color modes the same way.
SAME_PALETTE_MODES = {"agents", "embers"}

# Changing one of these needs a fresh effect. Everything else is tuned live, so
# sparkles, agent positions and so on carry over.
REBUILD_KEYS = {"mode", "color_mode", "linear_leds"} | {
    key for key, control in settings.CONTROLS.items() if control.rebuild}


def _random_color():
    """A random fully saturated color."""
    return [int(c * 255) for c in colorsys.hsv_to_rgb(random.random(), 1.0, 1.0)]


def _different_color(color):
    """A random fully saturated color that clearly differs from `color`."""
    hue = colorsys.rgb_to_hsv(*(c / 255 for c in color))[0]
    hue = (hue + random.uniform(0.1, 0.9)) % 1.0
    return [int(c * 255) for c in colorsys.hsv_to_rgb(hue, 1.0, 1.0)]


class Controller:
    def __init__(self, geometry, palette_shift=0.5):
        self._geometry = geometry
        self._palette_shift = palette_shift
        self._offset = 0.0
        self._lock = threading.Lock()
        self._settings = settings.defaults(linear_leds=geometry.num_leds)
        self._last_switch = time.monotonic()
        self._in_peak = False
        self._rebuild()

    # ------------------------------------------------------------- web API

    def get_state(self):
        with self._lock:
            return self._state()

    def apply_patch(self, patch):
        cleaned = settings.clean_patch(patch)
        with self._lock:
            changed = {k for k, v in cleaned.items() if self._settings[k] != v}
            self._settings.update(cleaned)
            self._apply(changed)
            return self._state()

    def randomize(self):
        with self._lock:
            self._randomize()
            return self._state()

    # ----------------------------------------------------------- rendering

    def render(self, brightness):
        """Return the next frame, one (r, g, b) per LED, for a 0-255 audio level."""
        with self._lock:
            self._auto_rotate()
            self._change_on_peak(brightness)
            shift = int(self._offset) % len(self._palette)
            self._offset += self._palette_shift
            return self._effect(self._palette[shift:] + self._palette[:shift], brightness)

    # ------------------------------------- internals (caller holds the lock)

    def _state(self):
        return {
            **self._settings,
            "palettes": list(PALETTES),
            "modes": settings.MODES,
            "color_modes": settings.COLOR_MODES,
            "controls": [{"key": k, **asdict(c)} for k, c in settings.CONTROLS.items()],
        }

    def _rebuild(self):
        s = self._settings
        mode = s["mode"]
        params = {c.param: s[k] for k, c in settings.CONTROLS.items() if c.mode == mode}
        if mode in CUBE_EFFECTS:
            effect, size = CUBE_EFFECTS[mode], self._geometry
        else:
            effect, size = LINEAR_EFFECTS[mode], s["linear_leds"]
        self._effect = effect(size, color_mode=s["color_mode"],
                              color=tuple(s["color"]), **params)
        self._load_palette()

    def _load_palette(self):
        # loop=True blends the end back into the start, so scrolling is seamless.
        self._palette = palette_gradient(
            self._settings["palette"], self._effect.num_leds, loop=True)

    def _apply(self, changed):
        """Bring the running effect in line with the settings that changed."""
        if changed & REBUILD_KEYS:
            self._rebuild()
            return
        if "palette" in changed:
            self._load_palette()
        if changed & {"palette", "color"}:
            self._effect.color = tuple(self._settings["color"])
            self._effect.recolor()
        for key in changed & settings.CONTROLS.keys():
            control = settings.CONTROLS[key]
            if control.mode == self._settings["mode"]:
                setattr(self._effect, control.param, self._settings[key])

    def _randomize(self):
        self._settings.update(
            mode=random.choice(settings.MODES),
            color_mode=random.choice(settings.COLOR_MODES),
            palette=random.choice(list(PALETTES)),
            color=_random_color())
        self._rebuild()

    def _change_on_peak(self, brightness):
        """When the audio peaks, maybe change one visible thing."""
        was_in_peak, self._in_peak = self._in_peak, brightness >= PEAK_LEVEL
        if self._in_peak and not was_in_peak:
            if random.random() < self._settings["peak_chance"]:
                self._change_one()

    def _change_one(self):
        """Change one thing, out of those the user lets peaks change."""
        s = self._settings
        options = {}
        if s["peak_mode"]:
            options["mode"] = settings.MODES
        if s["peak_colors"]:
            options.update(self._color_options())
        if not options:
            return

        key = random.choice(list(options))
        s[key] = random.choice([v for v in options[key] if v != s[key]] or [s[key]])
        self._apply({key})
        print(f"Peak: {key} -> {s[key]}")

    def _color_options(self):
        """Color settings whose change would be visible right now."""
        s = self._settings
        solid = s["color_mode"] == "solid"
        color_modes = settings.COLOR_MODES
        if not solid and s["mode"] in SAME_PALETTE_MODES:
            color_modes = ["solid"]
        if solid:
            return {"color_mode": color_modes, "color": [_different_color(s["color"])]}
        return {"color_mode": color_modes, "palette": list(PALETTES)}

    def _auto_rotate(self):
        interval = self._settings["randomize_interval"]
        now = time.monotonic()
        if interval > 0 and now - self._last_switch >= interval:
            self._randomize()
            self._last_switch = now
            s = self._settings
            print(f"Auto-switched: mode={s['mode']} color_mode={s['color_mode']} "
                  f"palette={s['palette']} color={s['color']}")
