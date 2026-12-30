import unittest

from settings import CONTROLS, clean_patch, defaults


class CleanPatchTests(unittest.TestCase):
    def test_defaults_are_valid(self):
        self.assertEqual(clean_patch(defaults(1092)), defaults(1092))

    def test_numbers_are_clamped(self):
        self.assertEqual(
            clean_patch({"pulse_release": 99, "agents_count": -4, "linear_leds": 1e9}),
            {"pulse_release": 0.999, "agents_count": 1, "linear_leds": 10000})

    def test_invalid_values_are_dropped(self):
        for key, value in [
            ("nope", 1), ("mode", "spectrum"), ("mode", []), ("palette", {}),
            ("agents_boundary", "sideways"), ("pulse_gamma", float("nan")),
            ("linear_leds", float("inf")), ("twinkle_fade", None),
            ("peak_mode", "false"), ("color", [1, 2]), ("color", {}), ("color", [1, 2, float("nan")]),
        ]:
            with self.subTest(key=key, value=value):
                self.assertEqual(clean_patch({key: value}), {})

    def test_count_stays_a_whole_number(self):
        self.assertIsInstance(clean_patch({"agents_count": 7.0})["agents_count"], int)

    def test_every_slider_default_is_in_range(self):
        for key, control in CONTROLS.items():
            self.assertEqual(control.clean(control.default), control.default, key)


if __name__ == "__main__":
    unittest.main()
