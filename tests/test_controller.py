import json
import random
import unittest
from unittest import mock

from controller import Controller
from led_effects.cube import CubeGeometry
from led_effects.linear import Agents
from settings import CONTROLS, MODES

GEOMETRY = CubeGeometry(lines=4, bottom_leds=2, vertical_leds=3, top_leds=1)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.controller = Controller(GEOMETRY)
        self.controller.apply_patch({"peak_chance": 0})
        silence = mock.patch("builtins.print")
        silence.start()
        self.addCleanup(silence.stop)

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
        self.controller.apply_patch({"mode": "volume_meter"})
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

    def test_palette_change_reaches_the_volume_meter(self):
        self.controller.apply_patch({"mode": "volume_meter", "palette": "fire"})
        self.controller.render(255)
        self.controller.apply_patch({"palette": "ocean"})  # ocean has no red-only colors
        frame = self.controller.render(255)
        self.assertTrue(all(b >= r for r, g, b in frame))

    def test_state_is_json_and_randomize_is_valid(self):
        for _ in range(20):
            state = json.loads(json.dumps(self.controller.randomize()))
            self.assertIn(state["mode"], MODES)
            self.controller.render(200)

    # ------------------------------------------------------ changes on peaks

    LOOK = ("mode", "color_mode", "palette", "color")

    def look(self):
        state = self.controller.get_state()
        return {key: state[key] for key in self.LOOK}

    def count_changes(self, levels):
        changes = 0
        for level in levels:
            before = self.look()
            self.controller.render(level)
            changes += self.look() != before
        return changes

    def test_each_peak_changes_exactly_one_visible_thing(self):
        self.controller.apply_patch({"peak_chance": 1})
        seen = set()
        for _ in range(500):
            self.controller.render(0)
            before = self.look()
            self.controller.render(255)
            after = self.look()
            changed = [key for key in self.LOOK if before[key] != after[key]]
            self.assertEqual(len(changed), 1)
            seen.add(changed[0])
            solid = before["color_mode"] == "solid"
            self.assertNotIn("palette" if solid else "color", changed)
        self.assertEqual(seen, set(self.LOOK))

    def test_switches_limit_what_peaks_change(self):
        colors = {"color_mode", "palette", "color"}
        for mode_on, colors_on, allowed in (
                (True, False, {"mode"}), (False, True, colors),
                (True, True, {"mode"} | colors), (False, False, set())):
            with self.subTest(mode=mode_on, colors=colors_on):
                self.controller.apply_patch({
                    "peak_chance": 1, "peak_mode": mode_on, "peak_colors": colors_on})
                seen = set()
                for _ in range(200):
                    before = self.look()
                    self.controller.render(0)
                    self.controller.render(255)
                    after = self.look()
                    seen |= {key for key in self.LOOK if before[key] != after[key]}
                self.assertEqual(seen, allowed)

    def test_a_peak_starts_at_90_percent_and_counts_once(self):
        self.controller.apply_patch({"peak_chance": 1})
        self.assertEqual(self.count_changes([0, 229]), 0)
        self.assertEqual(self.count_changes([230, 255, 240, 255]), 1)
        self.assertEqual(self.count_changes([229, 230]), 1)

    def test_peaks_match_when_agents_flip(self):
        self.controller.apply_patch({"peak_chance": 1})
        agents = Agents(100, count=1, flip_threshold=0.9, flip_probability=1)
        levels = random.Random(1).choices(range(180, 256), k=500)
        flips = 0
        for level in levels:
            agents.agents[0][0] = 50.0  # stay clear of the ends
            before = agents.agents[0][1]
            agents([(255, 0, 0)] * 100, level)
            flips += agents.agents[0][1] != before
        self.assertGreater(flips, 50)
        self.assertEqual(self.count_changes(levels), flips)

    def test_peak_chance_is_respected(self):
        self.assertEqual(self.count_changes([0, 255] * 200), 0)
        self.controller.apply_patch({"peak_chance": 0.1})
        random.seed(1)
        self.assertTrue(60 <= self.count_changes([0, 255] * 1000) <= 140)


if __name__ == "__main__":
    unittest.main()
