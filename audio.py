"""Audio input: where samples come from, and how loud they are.

The rest of the program only needs an AudioSource. To add another input,
subclass it and choose it in spotify_led_http.py.
"""

import numpy as np
import pyaudio

SAMPLE_RATE = 44100
FRAMES_PER_BUFFER = 1024
PEAK_DECAY = 0.999          # auto-gain decay per buffer


class AudioError(Exception):
    """The audio input could not be opened."""


class AudioSource:
    """A stream of audio samples."""
    name = "audio"

    def read(self):
        """Block until the next buffer; return it as float32 samples in [-1, 1]."""
        raise NotImplementedError

    def close(self):
        """Release the input."""


class BlackHoleSource(AudioSource):
    """System audio (e.g. Spotify), captured through the BlackHole driver."""

    def __init__(self):
        self._pa = pyaudio.PyAudio()
        try:
            index = self._find_device()
            self._stream = self._pa.open(
                format=pyaudio.paFloat32, channels=2, rate=SAMPLE_RATE, input=True,
                input_device_index=index, frames_per_buffer=FRAMES_PER_BUFFER)
        except OSError as e:
            self._pa.terminate()
            raise AudioError(f"Could not open BlackHole: {e}") from e
        except AudioError:
            self._pa.terminate()
            raise

    def _find_device(self):
        for i in range(self._pa.get_device_count()):
            info = self._pa.get_device_info_by_index(i)
            if "BlackHole" in info["name"]:
                self.name = info["name"]
                return i
        raise AudioError("BlackHole audio device not found.")

    def read(self):
        data = self._stream.read(FRAMES_PER_BUFFER, exception_on_overflow=False)
        return np.frombuffer(data, dtype=np.float32)

    def close(self):
        self._stream.stop_stream()
        self._stream.close()
        self._pa.terminate()


class LevelMeter:
    """Turns samples into a brightness from 0 to 255.

    Auto-gain: loudness is measured against a slowly decaying peak, so the
    lights stay responsive at any volume.
    """
    def __init__(self):
        self._peak = 1e-6

    def brightness(self, samples):
        if len(samples) == 0:
            return 0
        rms = float(np.sqrt(np.mean(samples ** 2)))
        self._peak = max(rms, self._peak * PEAK_DECAY)
        return int(np.clip(rms / self._peak * 255, 0, 255))
