import unittest
from types import SimpleNamespace

from mediapipe_util import POSE_LANDMARKS
from posture import analyze_landmarks, parse_baselines
from test_posture import make_landmarks


class CalibrationTests(unittest.TestCase):
    def analyze(self, points, profiles):
        return analyze_landmarks(SimpleNamespace(shape=(480, 640, 3)),
                                 SimpleNamespace(pose_landmarks=[points]), None,
                                 parse_baselines(profiles))

    def test_front_depth_is_relative_and_raw_output_is_preserved(self):
        points = make_landmarks()
        nose = points[POSE_LANDMARKS["nose"]]
        nose.z = -0.3
        ref = {"front": {"z": -0.3}}
        absolute = self.analyze(points, {})
        neutral = self.analyze(points, ref)
        self.assertEqual(absolute["fhp_grade"], 3)
        self.assertEqual(neutral["fhp_grade"], 0)
        self.assertTrue(neutral["calibrated"])
        self.assertEqual(neutral["head_forward_z"], -0.3)
        nose.z = -0.36
        forward = self.analyze(points, ref)
        self.assertEqual(forward["fhp_grade"], 2)
        self.assertLess(forward["total_score"], neutral["total_score"])
        self.assertEqual(forward["correction_target"], "neck")
        nose.visibility = 0
        self.assertIsNone(self.analyze(points, ref)["fhp_grade"])

    def test_side_reference_is_independent(self):
        points = make_landmarks(hidden_side="right")
        ear = points[POSE_LANDMARKS["left_ear"]]
        ear.x += 0.10
        raw = self.analyze(points, {"front": {"z": -0.2}})
        self.assertFalse(raw["calibrated"])
        ref = {"side": {"angle": raw["neck_angle_deg"], "ratio": raw["forward_ratio"]}}
        neutral = self.analyze(points, ref)
        self.assertEqual(neutral["fhp_grade"], 0)
        self.assertEqual(neutral["neck_angle_deg"], raw["neck_angle_deg"])
        ear.x += 0.10
        self.assertGreater(self.analyze(points, ref)["fhp_grade"], 0)

    def test_invalid_profiles(self):
        for profile in ({"front": {"z": float("nan")}}, {"side": {}},
                        {"front": {"z": True}}, {"side": {"angle": 80, "ratio": -1}}):
            with self.assertRaises(ValueError):
                parse_baselines(profile)
