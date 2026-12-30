"""Audio-reactive LEDs: capture audio, render an effect, stream it to WLED."""

import os
import socket
import sys
import threading
import time

import config
from audio import AudioInput
from controller import Controller
from web_ui import serve
from wled import WledSender

INDEX_HTML_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")


def run_lights(audio, controller, sender):
    """Turn each buffer of audio into one frame of light, forever."""
    connected = True
    try:
        while True:
            frame = controller.render(audio.read_brightness())
            try:
                sender.send(frame)
                if not connected:
                    print("WLED is reachable again.")
                connected = True
            except OSError as e:  # e.g. Wi-Fi dropped; keep trying
                if connected:
                    print(f"Can't reach WLED, still trying: {e}")
                connected = False
            time.sleep(0.01)
    finally:
        audio.close()


def main():
    try:
        sender = WledSender(config.WLED_HOST, config.WLED_PORT, config.COLOR_ORDER)
    except socket.gaierror:
        sys.exit(f"Error: can't find WLED at {config.WLED_HOST!r}. "
                 "Set WLED_HOST in config_local.py (see README).")

    audio = AudioInput(config.AUDIO_INPUT)
    controller = Controller(config.CUBE, config.PALETTE_SHIFT)
    threading.Thread(target=run_lights, args=(audio, controller, sender),
                     daemon=True).start()

    # The web page sees audio and light settings as one set.
    def get_state():
        return {**controller.get_state(), **audio.get_state()}

    def apply_patch(patch):
        audio.apply_patch(patch)
        controller.apply_patch(patch)
        return get_state()

    def randomize():
        controller.randomize()
        return get_state()

    def rescan_audio():
        audio.rescan()
        return get_state()

    server = serve("0.0.0.0", config.HTTP_PORT,
                   get_state=get_state,
                   apply_patch=apply_patch,
                   randomize=randomize,
                   rescan_audio=rescan_audio,
                   index_html_path=INDEX_HTML_PATH)
    hostname = socket.gethostname().removesuffix(".local")
    print(f"Web UI: http://{hostname}.local:{config.HTTP_PORT}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping...")
        server.server_close()


if __name__ == "__main__":
    main()
