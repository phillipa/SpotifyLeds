import contextlib
import io
import unittest
from unittest import mock

import numpy as np

import audio
from audio import AudioInput, LevelMeter

BLACKHOLE = {"name": "BlackHole 2ch", "maxInputChannels": 2, "defaultSampleRate": 44100.0}
MIC = {"name": "Desk Mic", "maxInputChannels": 1, "defaultSampleRate": 48000.0}
SPEAKERS = {"name": "Speakers", "maxInputChannels": 0, "defaultSampleRate": 48000.0}


class FakePyAudio:
    """Stands in for pyaudio.PyAudio. Like PortAudio, it lists devices once."""
    connected = []
    loudness = 0.5
    opened = []
    running = 0

    def __init__(self):
        self.devices = list(FakePyAudio.connected)
        FakePyAudio.running += 1

    def get_device_count(self):
        return len(self.devices)

    def get_device_info_by_index(self, i):
        return {**self.devices[i], "index": i}

    def open(self, **kwargs):
        name = self.devices[kwargs["input_device_index"]]["name"]
        FakePyAudio.opened.append((name, kwargs["channels"], kwargs["rate"]))
        stream = mock.Mock()
        stream.get_read_available.side_effect = lambda: (
            10 ** 6 if any(d["name"] == name for d in FakePyAudio.connected) else 0)
        stream.read.side_effect = lambda n, **kw: np.full(
            n * kwargs["channels"], FakePyAudio.loudness, dtype=np.float32).tobytes()
        return stream

    def terminate(self):
        FakePyAudio.running -= 1


class AudioInputTests(unittest.TestCase):
    def setUp(self):
        FakePyAudio.connected = [BLACKHOLE, MIC, SPEAKERS]
        FakePyAudio.loudness = 0.5
        FakePyAudio.opened = []
        FakePyAudio.running = 0
        for name, value in (("READ_TIMEOUT", 0.01), ("RETRY_SECONDS", 0)):
            patcher = mock.patch.object(audio, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        silence = contextlib.redirect_stdout(io.StringIO())
        silence.__enter__()
        self.addCleanup(silence.__exit__, None, None, None)
        self.input = AudioInput(pyaudio_factory=FakePyAudio)

    def test_starts_on_system_audio_and_lists_only_inputs(self):
        self.assertEqual(self.input.read_brightness(), 255)
        state = self.input.get_state()
        self.assertEqual(state["audio_input"], "BlackHole 2ch")
        self.assertEqual(state["audio_inputs"], ["BlackHole 2ch", "Desk Mic"])
        self.assertFalse(state["mic_cutoff_applies"])

    def test_switches_to_a_mono_mic(self):
        self.input.read_brightness()
        self.input.apply_patch({"audio_input": "Desk Mic"})
        self.assertEqual(self.input.read_brightness(), 255)
        self.assertEqual(FakePyAudio.opened[-1], ("Desk Mic", 1, 48000))
        self.assertEqual(FakePyAudio.running, 1)    # the old one was shut down
        self.assertTrue(self.input.get_state()["mic_cutoff_applies"])

    def test_cutoff_applies_to_mics_but_not_system_audio(self):
        FakePyAudio.loudness = 0.001
        self.assertEqual(self.input.read_brightness(), 255)
        self.input.apply_patch({"audio_input": "Desk Mic"})
        self.assertEqual(self.input.read_brightness(), 0)

    def test_default_cutoff_hears_music_at_normal_volume(self):
        self.input.read_brightness()
        self.input.apply_patch({"audio_input": "Desk Mic"})
        FakePyAudio.loudness = 0.0078   # a loud moment, as measured on a real mic
        self.assertEqual(self.input.read_brightness(), 255)
        FakePyAudio.loudness = 0.004    # typical music
        self.assertGreater(self.input.read_brightness(), 80)
        FakePyAudio.loudness = 0.0006   # quiet room
        self.assertEqual(self.input.read_brightness(), 0)

    def test_unplugged_mic_goes_dark_then_recovers(self):
        self.input.read_brightness()
        self.input.apply_patch({"audio_input": "Desk Mic"})
        self.input.read_brightness()

        FakePyAudio.connected = [BLACKHOLE]
        for _ in range(3):
            self.assertEqual(self.input.read_brightness(), 0)
        self.assertIn("Desk Mic", self.input.get_state()["audio_error"])

        FakePyAudio.connected = [BLACKHOLE, MIC]
        self.assertEqual(self.input.read_brightness(), 255)
        self.assertIsNone(self.input.get_state()["audio_error"])
        self.assertEqual(FakePyAudio.running, 1)

    def test_rescan_finds_a_new_device(self):
        FakePyAudio.connected = [BLACKHOLE]
        self.input.read_brightness()
        FakePyAudio.connected = [BLACKHOLE, MIC]
        self.input.read_brightness()
        self.assertNotIn("Desk Mic", self.input.get_state()["audio_inputs"])
        self.input.rescan()
        self.input.read_brightness()
        self.assertIn("Desk Mic", self.input.get_state()["audio_inputs"])

    def test_missing_default_still_lets_you_pick_a_mic(self):
        FakePyAudio.connected = [MIC]
        self.assertEqual(self.input.read_brightness(), 0)
        self.assertIsNotNone(self.input.get_state()["audio_error"])
        self.input.apply_patch({"audio_input": "Desk Mic"})
        self.assertEqual(self.input.read_brightness(), 255)

    def test_invalid_settings_are_ignored(self):
        self.input.read_brightness()
        before = self.input.get_state()
        for patch in ({"audio_input": "Nope"}, {"audio_input": []},
                      {"mic_cutoff": "loud"}, {"mic_cutoff": float("nan")}):
            self.input.apply_patch(patch)
            self.assertEqual(self.input.get_state(), before)
        self.input.apply_patch({"mic_cutoff": 5})
        self.assertEqual(self.input.get_state()["mic_cutoff"], audio.MAX_MIC_CUTOFF)


class CutoffTests(unittest.TestCase):
    def test_room_noise_stays_dark_however_long_it_lasts(self):
        meter = LevelMeter()
        meter.brightness(np.full(64, 0.3, dtype=np.float32), 0.01)
        noise = np.full(64, 0.008, dtype=np.float32)
        self.assertEqual({meter.brightness(noise, 0.01) for _ in range(10000)}, {0})


if __name__ == "__main__":
    unittest.main()
