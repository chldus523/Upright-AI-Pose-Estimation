import unittest

from mediapipe_util import POSE_LANDMARKS
from posture import MetricSmoother, build_api_result, compute_metrics, parse_baselines
from test_head_pose import world
from test_posture import make_landmarks


class ObliqueTests(unittest.TestCase):
    def setUp(self):
        self.pose = make_landmarks()

    def measure(self, angle, **options):
        return build_api_result(compute_metrics(
            self.pose, 640, 480, POSE_LANDMARKS, world_landmarks=world(body=angle), **options))

    def test_both_directions_and_manual_override(self):
        for angle, expected in [(10, "front"), (35, "oblique"), (45, "oblique"), (75, "side")]:
            for sign in (-1, 1):
                result = self.measure(sign * angle)
                self.assertEqual(result["view_mode"], expected)
                self.assertTrue(result["measurement_ok"])
        self.assertEqual(self.measure(0, preferred_mode="oblique")["view_mode"], "oblique")

    def test_blend_and_personal_reference(self):
        self.pose[0].z = -.15
        front = self.measure(0)
        diagonal = self.measure(40)
        side = self.measure(80)
        self.assertLess(front["neck_score"], diagonal["neck_score"])
        self.assertLess(diagonal["neck_score"], side["neck_score"])
        self.assertEqual(diagonal["fhp_grade"], 2)
        refs = parse_baselines({"oblique": {"angle": 90, "z": -.15}})
        self.assertEqual(self.measure(40, baselines=refs)["fhp_grade"], 0)
        self.assertEqual(self.measure(0, baselines=refs)["fhp_grade"], 3)

    def test_partial_and_occlusion(self):
        for joint in ("left_hip", "right_hip", "left_ear"):
            self.pose[POSE_LANDMARKS[joint]].visibility = 0
        result = self.measure(45)
        self.assertEqual(result["measurement_mode"], "upper_body")
        self.assertIsNone(result["trunk_score"])
        self.pose[POSE_LANDMARKS["right_ear"]].visibility = 0
        self.assertFalse(self.measure(45)["measurement_ok"])

    def test_hysteresis_and_five_frames(self):
        smoother = MetricSmoother()
        for angle in [10, 22, 21, 22, 21, 22] + [40] * 4:
            self.assertEqual(self.measure(angle, smoother=smoother)["view_mode"], "front")
        self.assertEqual(self.measure(40, smoother=smoother)["view_mode"], "oblique")
        for angle in [19] * 6 + [75] * 4:
            self.assertEqual(self.measure(angle, smoother=smoother)["view_mode"], "oblique")
        self.assertEqual(self.measure(75, smoother=smoother)["view_mode"], "side")
