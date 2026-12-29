import unittest
from mediapipe_util import POSE_LANDMARKS
from posture import MetricSmoother, build_api_result, compute_metrics, parse_baselines
from test_posture import make_landmarks
from test_trunk import world


def analyze(points, **kwargs):
    return build_api_result(compute_metrics(points, 640, 480, POSE_LANDMARKS, **kwargs))


class UpperBodyTests(unittest.TestCase):
    def test_switch_and_skip_trunk(self):
        points = make_landmarks()
        smoother = MetricSmoother()
        for visibility, mode in [(1, "full"), (0, "upper_body"), (1, "full")]:
            for side in ("left", "right"):
                points[POSE_LANDMARKS[side + "_hip"]].visibility = visibility
            points[0].z = -0.15 if visibility == 0 else 0
            data = analyze(points, smoother=smoother, world_landmarks=world(-0.25))
            self.assertEqual(data["measurement_mode"], mode)
            if visibility == 0:
                self.assertEqual(data["correction_target"], "neck")
                self.assertIsNone(data["trunk_label"])
                self.assertNotIn("left_hip", data["coordinates"])
                self.assertEqual(data["fhp_grade"], 3)
            else:
                self.assertEqual(data["fhp_grade"], 0)

    def test_side_without_hips_uses_angle_only(self):
        points = make_landmarks(hidden_side="right")
        points[POSE_LANDMARKS["left_hip"]].visibility = 0
        points[POSE_LANDMARKS["left_ear"]].x += 0.2
        data = analyze(points)
        self.assertEqual(data["measurement_mode"], "upper_body")
        self.assertEqual(data["view_mode"], "side")
        self.assertGreater(data["fhp_grade"], 0)
        for key in ("trunk_score", "shoulder_score", "forward_ratio", "upper_body_tilt_deg"):
            self.assertIsNone(data[key])
        ref = parse_baselines({"side": {"angle": data["neck_angle_deg"], "ratio": None}})
        self.assertEqual(analyze(points, baselines=ref)["fhp_grade"], 0)

    def test_no_shoulders(self):
        points = make_landmarks()
        for side in ("left", "right"):
            points[POSE_LANDMARKS[side + "_shoulder"]].visibility = 0
        self.assertEqual(analyze(points)["measurement_mode"], "unavailable")
