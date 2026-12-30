"""Hardware and runtime constants: things you set once, not from the web UI.

To override any of these without editing a tracked file, create
config_local.py next to this one (it is gitignored), for example:

    WLED_HOST = "192.168.1.50"
"""

from led_effects.cube import CubeGeometry

WLED_HOST = "wled.local"    # IP or mDNS name of the WLED controller
WLED_PORT = 21324           # WLED realtime UDP (DNRGB)
COLOR_ORDER = "RGB"         # try "GRB" if colors look swapped
HTTP_PORT = 8080

# Input to start with: all or part of its name. Change it live in the web UI.
AUDIO_INPUT = "BlackHole"

# Each of the cube's lines is routed bottom -> vertical -> top.
CUBE = CubeGeometry(lines=4, bottom_leds=91, vertical_leds=91, top_leds=91)

PALETTE_SHIFT = 0.5         # LEDs to scroll the palette per frame

try:
    from config_local import *  # noqa: F401,F403
except ModuleNotFoundError as e:
    if e.name != "config_local":
        raise
