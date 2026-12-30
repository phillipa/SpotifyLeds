import unittest

import numpy as np

from audio import LevelMeter
from wled import dnrgb_packets


class LevelMeterTests(unittest.TestCase):
    def test_level_is_relative_to_recent_peak(self):
        meter = LevelMeter()
        self.assertEqual(meter.brightness(np.array([], dtype=np.float32)), 0)
        self.assertEqual(meter.brightness(np.zeros(1024, dtype=np.float32)), 0)
        self.assertEqual(meter.brightness(np.full(1024, 0.2, dtype=np.float32)), 255)
        self.assertAlmostEqual(
            meter.brightness(np.full(1024, 0.1, dtype=np.float32)), 127, delta=2)


class DnrgbTests(unittest.TestCase):
    def test_strip_is_split_into_addressed_packets(self):
        packets = list(dnrgb_packets([(1, 2, 3)] * 1092, "GRB"))
        self.assertEqual([p[:4] for p in packets],
                         [bytes([4, 2, s >> 8, s & 255]) for s in (0, 480, 960)])
        self.assertEqual([(len(p) - 4) // 3 for p in packets], [480, 480, 132])
        self.assertEqual(packets[0][4:7], bytes([2, 1, 3]))


if __name__ == "__main__":
    unittest.main()
