# SpotifyLeds

Audio-reactive lighting for an LED cube. It listens to system audio (e.g. Spotify) or a microphone on macOS, renders an effect pixel by pixel, and streams the frames over UDP to a [WLED](https://kno.wled.ge/) controller. A mobile-friendly web page lets you change the effect, palette and tuning live.

```
Spotify ──▶ BlackHole ─┐
            microphone ┴▶ loudness ──▶ effect ──▶ UDP ──▶ WLED ──▶ LEDs
                                       ▲
                                web control panel
```

## Setup

You need:

- macOS and Python 3.9+
- For system audio, [BlackHole 2ch](https://github.com/ExistentialAudio/BlackHole), set up in a Multi-Output Device alongside your speakers so audio plays *and* gets captured
- A WLED controller on your network with realtime UDP enabled (port 21324 by default)

PyAudio needs PortAudio, which you can install with [Homebrew](https://brew.sh/):

```bash
brew install portaudio
pip install -r requirements.txt
```

Then create `config_local.py` with your controller's address. Git ignores this file.

```python
WLED_HOST = "wled-abc123.local"   # a name keeps working if the IP changes
```

It can override anything in [config.py](config.py), such as `COLOR_ORDER` if colors look swapped, or the cube's dimensions:

```python
from led_effects.cube import CubeGeometry
CUBE = CubeGeometry(lines=4, bottom_leds=91, vertical_leds=91, top_leds=91)
```

## Running

```bash
python3 spotify_led_http.py
```

Open the web address it prints on your phone or computer. The page has no password, so anyone on your network can use it.

## Audio input

Pick the input at the top of the web page. It lists every input macOS can see, including USB and wireless mics. If you connect one while the app is running, press **Look for new devices**. If an input disconnects, the lights go quiet and the app keeps trying to reconnect.

For microphones, **Ignore background noise** sets how loud a sound must be to count. Raise it if the lights react to a quiet room; lower it if they miss quiet music.

The app starts with BlackHole. To start with something else, set `AUDIO_INPUT` in `config_local.py` to all or part of the input's name:

```python
AUDIO_INPUT = "MacBook Air Microphone"
```

If something isn't working:

- `python3 TestingScripts/list_audio_devices.py` lists audio devices; system audio needs one with `BlackHole` in its name.
- If a microphone is selected but the lights stay dark, check that your terminal app is allowed under System Settings → Privacy & Security → Microphone.
- `python3 -m TestingScripts.segment_color_test` paints the cube's four lines red, green, blue and yellow.

## Effects

| Mode | Behavior |
| --- | --- |
| `volume_meter` | The floor stays lit and the four vertical edges rise with the audio. The top stays dark. |
| `embers` | Sparks start on the floor and drift up the walls and across the top. Louder audio makes more, faster sparks. |
| `pulse` | Every LED flashes with the audio, then fades. |
| `twinkle` | Random LEDs sparkle and fade. Louder audio lights more of them. |
| `agents` | Moving pixels with fading tails. Audio drives their speed, and peaks can flip their direction. |

`volume_meter` and `embers` follow the cube's shape. The others treat the LEDs as one long strip, whose length you can set in the web page.

Each effect takes its colors from one of three sources:

- `solid`: one chosen color
- `palette_linear`: the palette spread along the strip, slowly scrolling
- `palette_random`: random colors from the palette

For `agents`, both palette options pick a random color per agent.

## Automatic changes

- **On loud peaks:** each time the audio reaches 90% of its recent peak, there's a chance that one thing changes: the effect, the color source, the palette or the solid color. The default chance is 10%. The **Mode** and **Colors** switches choose what peaks are allowed to change.
- **On a timer:** randomizes all of those at once, at the interval you choose. Off by default.

Set either slider to 0 to turn it off.

## Code layout

| File | Purpose |
| --- | --- |
| [spotify_led_http.py](spotify_led_http.py) | Entry point: connects audio, effects, WLED and the web page |
| [config.py](config.py) | Hardware constants |
| [audio.py](audio.py) | Audio input selection (`AudioInput`) and loudness (`LevelMeter`) |
| [settings.py](settings.py) | Every web-adjustable setting, with its default and range |
| [controller.py](controller.py) | Current settings and effect; renders each frame |
| [led_effects/](led_effects/) | The effects and palettes |
| [wled.py](wled.py) | WLED realtime UDP output |
| [web_ui.py](web_ui.py), [index.html](index.html) | Web server and control page |
| [TestingScripts/](TestingScripts/) | Hardware and audio checks |

**To add an effect**, write the class in `led_effects/`, register it in `controller.py`, and add its mode and sliders to `settings.py`. The web page picks them up from there.

Run the tests, which need no LEDs or audio device, with `python3 -m unittest`.

## Web API

- `GET /state`: current settings, plus the available options and slider ranges
- `POST /state`: change any settings with a JSON object. Numbers are clamped to their range; unknown keys and invalid values are ignored.
- `POST /randomize`: pick a random mode, color source, palette and color
- `POST /rescan_audio`: look for newly connected audio inputs

## Palettes

Defined in [led_effects/common.py](led_effects/common.py).

| Name | Vibe | Stops (hex) |
| --- | --- | --- |
| `rainbow` | Full-spectrum rainbow, loops back to red | `#FF0000` `#FFFF00` `#00FF00` `#00FFFF` `#0000FF` `#FF00FF` `#FF0000` |
| `fire` | Black → red → orange → yellow → white | `#000000` `#800000` `#FF0000` `#FF8000` `#FFFF00` `#FFFFFF` |
| `ocean` | Deep navy through cyan to pale aqua | `#000020` `#004080` `#0080FF` `#80FFFF` |
| `sunset` | Dusky violet, hot pink, orange, gold | `#140028` `#FF0080` `#FF8000` `#FFDC50` |
| `forest` | Dark green through bright leaf-green | `#001000` `#005010` `#20A020` `#B4DC50` |
| `purples` | Dark plum to lavender pink | `#140028` `#5000A0` `#B450FF` `#FFC8FF` |
| `purplesgreens` | Moody, low-brightness purple/green alternation | `#280028` `#001000` `#140014` `#002000` |
| `lava` | Black → dark red → molten orange-red | `#000000` `#3C0000` `#C81E00` `#FF6400` `#FFC83C` `#FF3200` |
| `embers` | Glowing coals; low overall brightness | `#000000` `#280000` `#A01400` `#FF5014` `#5A0A00` |
| `arctic` | Navy → icy blue → white | `#081020` `#2864B4` `#8CC8FF` `#F0FFFF` `#B4DCF0` |
| `neon` | Hot pink, cyan, lime, magenta — all max-saturation | `#FF00C8` `#00FFF0` `#C8FF00` `#FF3CC8` |
| `synthwave` | Retro purple/magenta/cyan | `#14003C` `#FF00B4` `#5000C8` `#00DCFF` `#3C0078` |
| `cyberpunk` | Mostly dark with green accents and bright pops | `#000000` `#002800` `#00781E` `#28DC3C` `#A0FFB4` `#003C0A` |
| `autumn` | Browns, burnt orange, gold | `#1E0800` `#B43200` `#DC6E00` `#F0B41E` `#6E320A` |
| `tropical` | Teal, mint, gold, coral, magenta | `#006464` `#28DCC8` `#FFC850` `#FF6450` `#C83296` |
| `mint` | Dark teal through mint to near-white | `#001E1E` `#28B48C` `#A0F0C8` `#F0FFF0` `#3CC8B4` |
| `candy` | Bright pink, teal, gold, purple | `#FF3CA0` `#28C8B4` `#FFB428` `#A03CF0` `#FF64C8` |
| `berry` | Deep aubergine through hot pink and magenta | `#140014` `#780042` `#DC0064` `#FF50A0` `#8C0050` |
| `citrus` | Yellow, orange, lime — all bright | `#FFF03C` `#FFA000` `#B4DC00` `#FFC828` |

## License

[MIT](LICENSE)
