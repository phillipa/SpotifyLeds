import contextlib
import io
import unittest
from unittest import mock

import spotify_led_http
from controller import Controller
from led_effects.cube import CubeGeometry


class StopLoop(Exception):
    pass


class RunLightsTests(unittest.TestCase):
    def test_survives_network_errors_and_reports_them_once(self):
        audio = mock.Mock()
        audio.read_brightness.return_value = 0
        sender = mock.Mock()
        down = OSError(65, "No route to host")
        sender.send.side_effect = [None, down, down, None, None, StopLoop]
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(StopLoop):
            spotify_led_http.run_lights(
                audio, Controller(CubeGeometry(1, 1, 1, 1)), sender)
        self.assertEqual(sender.send.call_count, 6)
        self.assertEqual(len(output.getvalue().splitlines()), 2)
        audio.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
