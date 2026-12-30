"""Every setting the web UI can change, defined once.

CONTROLS drives validation, the web UI's sliders, and which effect parameter
each setting tunes. To add a slider, add one entry here.
"""

import math
from dataclasses import dataclass

from led_effects.common import PALETTES

# In UI order. "volume_meter" and "embers" are laid out for the cube; the rest suit any strip.
MODES = ["pulse", "twinkle", "agents", "volume_meter", "embers"]
COLOR_MODES = ["solid", "palette_linear", "palette_random"]
MAX_LINEAR_LEDS = 10000


@dataclass(frozen=True)
class Slider:
    mode: str               # effect it belongs to
    param: str              # attribute and constructor argument on that effect
    label: str
    default: float
    min: float
    max: float
    step: float
    rebuild: bool = False   # True if a change needs a fresh effect

    def clean(self, value):
        value = _number(value, self.min, self.max)
        return int(value) if isinstance(self.default, int) else value


@dataclass(frozen=True)
class Choice:
    mode: str
    param: str
    label: str
    default: str
    options: tuple
    rebuild: bool = False

    def clean(self, value):
        return _one_of(value, self.options)


CONTROLS = {
    "pulse_attack":  Slider("pulse", "attack", "Attack", 1.0, 0.05, 1, 0.01),
    "pulse_release": Slider("pulse", "release", "Release", 0.92, 0.5, 0.999, 0.001),
    "pulse_gamma":   Slider("pulse", "gamma", "Gamma", 2.2, 0.5, 4, 0.1),

    "twinkle_fade":        Slider("twinkle", "fade", "Fade", 0.9, 0.5, 0.99, 0.01),
    "twinkle_fade_jitter": Slider("twinkle", "fade_jitter", "Fade jitter", 0.05, 0, 0.2, 0.01),
    "twinkle_density":     Slider("twinkle", "density", "Density", 0.99, 0, 1, 0.01),

    "agents_count":       Slider("agents", "count", "Count", 16, 1, 50, 1, rebuild=True),
    "agents_fade":        Slider("agents", "fade", "Fade (per LED)", 0.5, 0.3, 0.99, 0.01),
    "agents_base_speed":  Slider("agents", "base_speed", "Base speed", 0.2, 0, 2, 0.05),
    "agents_audio_speed": Slider("agents", "audio_speed", "Audio speed", 2.0, 0, 5, 0.1),
    "agents_boundary":    Choice("agents", "boundary", "Boundary", "bounce", ("wrap", "bounce")),
    "agents_flip_threshold":   Slider("agents", "flip_threshold", "Flip threshold", 0.9, 0, 1, 0.05),
    "agents_flip_probability": Slider("agents", "flip_probability", "Flip probability", 0.5, 0, 1, 0.05),

    "embers_fade":        Slider("embers", "fade", "Trail fade", 0.85, 0.5, 0.99, 0.01),
    "embers_spawn":       Slider("embers", "spawn_rate", "Spawn rate", 0.6, 0, 2, 0.05),
    "embers_base_speed":  Slider("embers", "base_speed", "Base speed", 0.5, 0, 3, 0.05),
    "embers_audio_speed": Slider("embers", "audio_speed", "Audio speed", 3.0, 0, 6, 0.1),
}


def defaults(linear_leds):
    """Starting settings. linear_leds is the strip length for non-cube modes."""
    return {
        "mode": MODES[0],
        "linear_leds": linear_leds,
        "color_mode": "palette_random",
        "palette": "purplesgreens",
        "color": [255, 255, 255],
        "randomize_interval": 0.0,  # seconds; 0 = off
        "peak_chance": 0.1,         # chance that a loud peak changes one thing; 0 = off
        "peak_mode": True,          # whether peaks may change the mode
        "peak_colors": True,        # whether peaks may change the colors
        **{key: control.default for key, control in CONTROLS.items()},
    }


def _number(value, low, high):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("not a finite number")
    return max(low, min(high, value))


def _one_of(value, options):
    if value not in options:
        raise ValueError(f"not one of {options}")
    return value


def _bool(value):
    if not isinstance(value, bool):
        raise ValueError("expected true or false")
    return value


def _color(value):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError("expected [r, g, b]")
    return [int(_number(c, 0, 255)) for c in value]


_CLEANERS = {
    "mode": lambda v: _one_of(v, MODES),
    "color_mode": lambda v: _one_of(v, COLOR_MODES),
    "palette": lambda v: _one_of(v, list(PALETTES)),
    "color": _color,
    "linear_leds": lambda v: int(_number(v, 1, MAX_LINEAR_LEDS)),
    "randomize_interval": lambda v: _number(v, 0, 300),
    "peak_chance": lambda v: _number(v, 0, 1),
    "peak_mode": _bool,
    "peak_colors": _bool,
    **{key: control.clean for key, control in CONTROLS.items()},
}


def clean_patch(patch):
    """Return the usable part of a settings patch from the UI.

    Numbers are clamped to their range; unknown keys and invalid values are dropped.
    """
    cleaned = {}
    for key, value in patch.items():
        if key not in _CLEANERS:
            continue
        try:
            cleaned[key] = _CLEANERS[key](value)
        except (TypeError, ValueError, OverflowError):
            continue
    return cleaned
