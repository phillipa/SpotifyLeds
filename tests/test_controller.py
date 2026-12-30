import json
import unittest

from controller import Controller
from led_effects.cube import CubeGeometry
from settings import CONTROLS, MODES

GEOMETRY = CubeGeometry(lines=4, bottom_leds=2, vertical_leds=3, top_leds=1)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.controller = Controller(GEOMETRY)

    def test_every_mode_renders_valid_frames(self):
        for mode in MODES:
            with self.subTest(mode):
                self.controller.apply_patch({"mode": mode})
                for level in (0, 128, 255):
                    frame = self.controller.render(level)
                    self.assertEqual(len(frame), GEOMETRY.num_leds)
                    self.assertTrue(all(0 <= c <= 255 for px in frame for c in px))

    def test_linear_led_count_only_affects_linear_modes(self):
        self.controller.apply_patch({"mode": "pulse", "linear_leds": 7})
        self.assertEqual(len(self.controller.render(255)), 7)
        self.controller.apply_patch({"mode": "cube"})
        self.assertEqual(len(self.controller.render(255)), GEOMETRY.num_leds)

    def test_sliders_tune_the_running_effect(self):
        for key, control in CONTROLS.items():
            if not hasattr(control, "min"):
                continue
            with self.subTest(key):
                self.controller.apply_patch({"mode": control.mode})
                before = self.controller._effect
                self.controller.apply_patch({key: control.max})
                self.controller.apply_patch({key: control.min})
                after = self.controller._effect
                self.assertEqual(getattr(after, control.param), control.min)
                self.assertEqual(after is before, not control.rebuild)

    def test_palette_change_reaches_the_cube(self):
        self.controller.apply_patch({"mode": "cube", "palette": "fire"})
        self.controller.render(255)
        self.controller.apply_patch({"palette": "ocean"})  # ocean has no red-only colors
        frame = self.controller.render(255)
        self.assertTrue(all(b >= r for r, g, b in frame))

    def test_state_is_json_and_randomize_is_valid(self):
        for _ in range(20):
            state = json.loads(json.dumps(self.controller.randomize()))
            self.assertIn(state["mode"], MODES)
            self.controller.render(200)


if __name__ == "__main__":
    unittest.main()
