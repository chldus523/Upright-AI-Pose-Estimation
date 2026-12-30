import unittest
from types import SimpleNamespace
from unittest.mock import patch

from experiments.trunk import JOINTS
from mediapipe_util import POSE_LANDMARKS
from posture import analyze_landmarks
from test_posture import make_landmarks


def world(depth):
    result = [None] * 33
    coordinates = [(0.18, -0.4, depth), (-0.18, -0.4, depth),
                   (0.11, 0, 0), (-0.11, 0, 0)]
    for joint, (x, y, z) in zip(JOINTS, coordinates):
        result[POSE_LANDMARKS[joint]] = SimpleNamespace(x=x, y=y, z=z)
    return result


class TrunkTests(unittest.TestCase):
    def setUp(self):
        self.pose = make_landmarks()
        self.pose[POSE_LANDMARKS["nose"]].z = -0.18

    def run_pose(self, points, baselines=None):
        results = SimpleNamespace(pose_landmarks=[self.pose], pose_world_landmarks=[points])
        return analyze_landmarks(SimpleNamespace(shape=(480, 640, 3)), results, None, baselines)

    def test_lean_changes_guidance_only(self):
        upright = self.run_pose(world(0))
        lean = self.run_pose(world(-0.25))
        self.assertEqual(upright["trunk_label"], "TUP")
        self.assertEqual(upright["correction_target"], "neck")
        self.assertEqual(lean["trunk_label"], "TLF")
        self.assertTrue(lean["trunk_first"])
        self.assertEqual(lean["correction_target"], "body")
        self.assertIn("상체", lean["correction_message"])
        for key in ("fhp_grade", "neck_score", "total_score", "turtle_neck"):
            self.assertEqual(upright[key], lean[key])

    def test_personal_reference_prevents_spurious_neck_correction(self):
        data = self.run_pose(world(-0.25), {"front": {"z": -0.18}})
        self.assertTrue(data["calibrated"])
        self.assertFalse(data["trunk_first"])
        self.assertIsNone(data["correction_target"])

    def test_unusable_input_preserves_rules(self):
        rotated = world(-0.25)
        rotated[POSE_LANDMARKS["left_shoulder"]].z = 0.2
        ambiguous = self.run_pose(rotated)
        self.assertEqual(ambiguous["view_mode"], "oblique")
        self.assertIsNone(ambiguous["trunk_label"])
        self.assertTrue(ambiguous["measurement_ok"])
        for points in (None, [], world(float("nan"))):
            result = self.run_pose(points)
            self.assertIsNone(result["trunk_label"])
            self.assertEqual(result["correction_target"], "neck")
        with patch("experiments.trunk.load_linear", return_value=None):
            self.assertEqual(self.run_pose(world(-0.25))["correction_target"], "neck")

    def test_low_confidence_preserves_neck_cue(self):
        with patch("posture.classify_trunk", return_value=("TLF", 0.89)):
            self.assertEqual(self.run_pose(world(-0.25))["correction_target"], "neck")

    def test_side_and_unavailable_skip_model(self):
        self.pose = make_landmarks(hidden_side="right")
        self.assertIsNone(self.run_pose(world(-0.25))["trunk_label"])
        self.pose[POSE_LANDMARKS["left_hip"]].visibility = 0
        data = self.run_pose(world(-0.25))
        self.assertFalse(data["measurement_ok"])
        self.assertIsNone(data["correction_target"])
