"""Hardware test: paint the cube's four lines red / green / blue / yellow.

Uses the same config and WLED code as the main app. Run from the repo root:

    python3 -m TestingScripts.segment_color_test
"""

import time

import config
from wled import WledSender

COLORS = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]


def main():
    pixels = []
    for line in range(config.CUBE.lines):
        pixels += [COLORS[line % len(COLORS)]] * config.CUBE.leds_per_line

    sender = WledSender(config.WLED_HOST, config.WLED_PORT, config.COLOR_ORDER)
    print(f"Sending {len(pixels)} LEDs to {config.WLED_HOST}:{config.WLED_PORT}")
    print("Lines should be red, green, blue, yellow. Ctrl+C to stop.")
    try:
        while True:  # keep sending, or WLED leaves realtime mode
            sender.send(pixels)
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopping.")


if __name__ == "__main__":
    main()
