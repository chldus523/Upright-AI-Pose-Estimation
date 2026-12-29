import math
import unittest
from types import SimpleNamespace

from mediapipe_util import POSE_LANDMARKS as IDX
from posture import MetricSmoother, analyze_landmarks
from test_posture import make_landmarks


def world(body=0, turn=0, down=0):
    points = [None] * 33
    for joint, half, angle in (("shoulder", .18, body), ("ear", .07, body + turn)):
        a = math.radians(angle)
        for side, sign in (("left", 1), ("right", -1)):
            points[IDX[side + "_" + joint]] = SimpleNamespace(
                x=sign*half*math.cos(a), y=0, z=sign*half*math.sin(a))
    p = math.radians(down)
    points[IDX["nose"]] = SimpleNamespace(
        x=.1*math.cos(p)*math.sin(a), y=.1*math.sin(p), z=-.1*math.cos(p)*math.cos(a))
    return points


class HeadTests(unittest.TestCase):
    def setUp(self):
        self.pose = make_landmarks()
        self.pose[IDX["nose"]].z = -.15
        self.smoother = MetricSmoother()

    def evaluate(self, coords):
        result = SimpleNamespace(pose_landmarks=[self.pose], pose_world_landmarks=[coords])
        return analyze_landmarks(SimpleNamespace(shape=(480, 640, 3)), result, self.smoother)

    def test_turns_and_down_pause_grading(self):
        for coords, state in [(world(turn=45), "left"), (world(turn=-45), "right"),
                              (world(down=35), "down"), (world(turn=40, down=35), "left")]:
            data = self.evaluate(coords)
            self.assertEqual(data["head_direction"], state)
            self.assertEqual(data["measurement_reason"], "head_" + state)
            self.assertFalse(data["measurement_ok"])
            self.assertIsNone(data["fhp_grade"])
            self.assertIsNone(data["correction_target"])
            self.assertIsNone(data["total_score"])

    def test_turning_whole_body_is_not_a_head_turn(self):
        data = self.evaluate(world(body=85))
        self.assertEqual(data["view_mode"], "side")
        self.assertEqual(data["head_direction"], "neutral")
        self.assertTrue(data["measurement_ok"])

    def test_hysteresis_and_recovery(self):
        for angle, expected in [(28, "neutral"), (40, "left"), (28, "left"), (15, "neutral")]:
            data = self.evaluate(world(turn=angle))
            self.assertEqual(data["head_direction"], expected)
            self.assertEqual(data["head_yaw_deg"], angle)
        self.assertEqual(data["fhp_grade"], 3)
        for angle, expected in [(30, "down"), (20, "down"), (10, "neutral")]:
            data = self.evaluate(world(down=angle))
            self.assertEqual(data["head_direction"], expected)
            self.assertEqual(data["head_pitch_deg"], angle)

    def test_missing_world_and_partial_mode(self):
        self.assertEqual(self.evaluate(None)["head_direction"], "unknown")
        for side in ("left", "right"):
            self.pose[IDX[side + "_hip"]].visibility = 0
        self.assertEqual(self.evaluate(world(down=40))["measurement_reason"], "head_down")
        self.assertEqual(self.evaluate(world())["measurement_mode"], "upper_body")
