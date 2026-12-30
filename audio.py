"""Audio input: which device to listen to, and how loud it is.

AudioInput is shared by two threads. The lights thread calls read_brightness()
and does all the PyAudio work; web requests only record what the user asked for.
"""

import math
import threading
import time

import numpy as np
import pyaudio

FRAME_SECONDS = 1024 / 44100    # audio per light frame; effect speeds assume this
PEAK_DECAY = 0.999              # auto-gain decay per frame
READ_TIMEOUT = 2.0              # seconds without audio before a device counts as lost
RETRY_SECONDS = 3.0             # how often to retry a missing device

SYSTEM_AUDIO = "BlackHole"      # driver that carries the computer's own sound
# Measured on a MacBook mic: a quiet room is about 0.0006, and music at normal
# volume about 0.004.
DEFAULT_MIC_CUTOFF = 0.0015
MAX_MIC_CUTOFF = 0.02


class AudioError(Exception):
    """The audio input could not be opened or stopped working."""


class LevelMeter:
    """Turns samples into a brightness from 0 to 255.

    Auto-gain: loudness is measured against a slowly decaying peak, so the
    lights stay responsive at any volume.

    Sound at or below `cutoff` counts as silence. Microphones need this:
    otherwise auto-gain turns background noise up to full brightness.
    """
    def __init__(self):
        self._peak = 1e-6

    def brightness(self, samples, cutoff=0.0):
        if len(samples) == 0:
            return 0
        rms = float(np.sqrt(np.mean(samples ** 2)))
        # Keep the peak well above the cutoff so faint sounds stay dim.
        self._peak = max(rms, self._peak * PEAK_DECAY, cutoff * 4)
        level = (rms - cutoff) / (self._peak - cutoff)
        return int(np.clip(level * 255, 0, 255))


class InputDevice:
    """An open recording stream. `match` is all or part of the device's name."""

    def __init__(self, pa, match):
        info = find_input(pa, match)
        self.name = info["name"]
        rate = int(info["defaultSampleRate"])
        self._frames = round(rate * FRAME_SECONDS)
        self._stream = pa.open(
            format=pyaudio.paFloat32, channels=min(2, info["maxInputChannels"]),
            rate=rate, input=True, input_device_index=info["index"],
            frames_per_buffer=self._frames)

    def read(self):
        """Block until the next buffer; return it as float32 samples in [-1, 1]."""
        # A blocking read can hang forever if the device is unplugged, so wait here.
        deadline = time.monotonic() + READ_TIMEOUT
        while self._stream.get_read_available() < self._frames:
            if time.monotonic() > deadline:
                raise AudioError(f"{self.name} stopped sending audio.")
            time.sleep(0.002)
        data = self._stream.read(self._frames, exception_on_overflow=False)
        return np.frombuffer(data, dtype=np.float32)

    def close(self):
        self._stream.close()


def list_inputs(pa):
    devices = [pa.get_device_info_by_index(i) for i in range(pa.get_device_count())]
    return [d for d in devices if d["maxInputChannels"] > 0]


def find_input(pa, match):
    """Find an input by exact name, or failing that by part of its name."""
    inputs = list_inputs(pa)
    for info in inputs:
        if info["name"] == match:
            return info
    for info in inputs:
        if match in info["name"]:
            return info
    raise AudioError(f"{match} is not connected.")


class AudioInput:
    """The selected audio input, which can be changed while running."""

    def __init__(self, name=SYSTEM_AUDIO, pyaudio_factory=pyaudio.PyAudio):
        self._pyaudio_factory = pyaudio_factory
        self._lock = threading.Lock()   # guards the fields below
        self._wanted = name
        self._reopen = True
        self._names = []
        self._error = None
        self._mic_cutoff = DEFAULT_MIC_CUTOFF

        # Only the lights thread touches these.
        self._pa = None
        self._device = None
        self._meter = LevelMeter()
        self._retry_at = 0.0

    # ------------------------------------------------------------- web API

    def get_state(self):
        with self._lock:
            return {
                "audio_input": self._wanted,
                "audio_inputs": list(self._names),
                "audio_error": self._error,
                "mic_cutoff": self._mic_cutoff,
                "mic_cutoff_applies": SYSTEM_AUDIO not in self._wanted,
            }

    def apply_patch(self, patch):
        """Use any audio settings in the patch; ignore invalid ones."""
        with self._lock:
            name = patch.get("audio_input")
            if name in self._names and name != self._wanted:
                self._wanted = name
                self._reopen = True
            try:
                cutoff = float(patch["mic_cutoff"])
            except (KeyError, TypeError, ValueError, OverflowError):
                return
            if math.isfinite(cutoff):
                self._mic_cutoff = max(0.0, min(MAX_MIC_CUTOFF, cutoff))

    def rescan(self):
        """Look for newly connected devices."""
        with self._lock:
            self._reopen = True

    # -------------------------------------------------------- lights thread

    def read_brightness(self):
        """Block for one frame of audio; return its level, 0-255.

        Returns 0 while the input is unavailable, and keeps trying to open it.
        """
        with self._lock:
            reopen, self._reopen = self._reopen, False
            cutoff = 0.0 if SYSTEM_AUDIO in self._wanted else self._mic_cutoff
        try:
            if reopen or (self._device is None and time.monotonic() >= self._retry_at):
                self._open()
            if self._device is None:
                time.sleep(FRAME_SECONDS)
                return 0
            return self._meter.brightness(self._device.read(), cutoff)
        except (AudioError, OSError) as e:
            self.close()
            self._retry_at = time.monotonic() + RETRY_SECONDS
            self._set_error(str(e))
            return 0

    def _open(self):
        # PortAudio only notices new devices when it starts, so restart it.
        self.close()
        self._pa = self._pyaudio_factory()
        names = list(dict.fromkeys(d["name"] for d in list_inputs(self._pa)))
        with self._lock:
            self._names = names
            wanted = self._wanted
        self._device = InputDevice(self._pa, wanted)
        self._meter = LevelMeter()
        with self._lock:
            if self._wanted == wanted:
                self._wanted = self._device.name    # "BlackHole" -> "BlackHole 2ch"
        self._set_error(None)
        print(f"Audio input: {self._device.name}")

    def _set_error(self, error):
        with self._lock:
            changed = error != self._error
            self._error = error
        if error and changed:
            print(f"Audio problem, still trying: {error}")

    def close(self):
        device, pa = self._device, self._pa
        self._device = self._pa = None
        try:
            if device:
                device.close()
        except OSError:
            pass    # already gone
        finally:
            if pa:
                pa.terminate()
