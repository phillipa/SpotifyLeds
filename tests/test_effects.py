import unittest

from led_effects.cube import CubeGeometry, VolumeMeter
from led_effects.linear import Agents, Pulse, Twinkle

BLACK = (0, 0, 0)
GEOMETRY = CubeGeometry(lines=4, bottom_leds=91, vertical_leds=91, top_leds=91)
RED = [(255, 0, 0)] * 1092
BLUE = [(0, 0, 255)] * 1092


def lit_colors(frame):
    return {px for px in frame if px != BLACK}


class RecolorTests(unittest.TestCase):
    """Palette/color changes must reach effects that hold on to their colors."""

    def test_random_palette_colors_are_stable_until_recolored(self):
        for cls, size in ((Pulse, 1092), (VolumeMeter, GEOMETRY)):
            with self.subTest(cls.__name__):
                effect = cls(size, color_mode="palette_random")
                self.assertEqual(lit_colors(effect(RED, 255)), {RED[0]})
                effect.level = 0  # Pulse only: snap back to full on the next frame
                self.assertEqual(lit_colors(effect(BLUE, 255)), {RED[0]})
                effect.level = 0
                effect.recolor()
                self.assertEqual(lit_colors(effect(BLUE, 255)), {BLUE[0]})

    def test_agents_pick_up_new_colors(self):
        effect = Agents(100, color_mode="palette_random", count=5, fade=0)
        effect(RED[:100], 0)
        effect.recolor()
        self.assertEqual({a[2] for a in effect.agents}, {None})
        effect(BLUE[:100], 0)
        self.assertEqual({a[2] for a in effect.agents}, {BLUE[0]})


class VolumeMeterTests(unittest.TestCase):
    def test_floor_stays_lit_walls_follow_level_ceiling_dark(self):
        effect = VolumeMeter(GEOMETRY, color_mode="palette_linear")
        for level, wall in ((0, 0), (255, 91)):
            line = effect(RED, level)[273:546]
            lit = [px != BLACK for px in line]
            self.assertEqual(lit, [True] * (91 + wall) + [False] * (182 - wall))


class AgentsTests(unittest.TestCase):
    def _step(self, boundary):
        effect = Agents(100, count=1, base_speed=3, audio_speed=0,
                        fade=0, boundary=boundary)
        effect.agents = [[1.0, -1, None]]
        return effect(RED[:100], 0)

    def test_bounce_does_not_light_the_opposite_end(self):
        self.assertEqual(lit_colors(self._step("bounce")[50:]), set())

    def test_wrap_does_light_the_opposite_end(self):
        self.assertEqual(lit_colors(self._step("wrap")[50:]), {RED[0]})


class TwinkleTests(unittest.TestCase):
    def test_fade_change_applies_without_jitter(self):
        effect = Twinkle(100, fade=0.9, fade_jitter=0, density=1)
        effect.fade = 0.5
        effect(RED[:100], 255)
        self.assertEqual(effect(RED[:100], 0)[0], (127, 0, 0))


if __name__ == "__main__":
    unittest.main()
