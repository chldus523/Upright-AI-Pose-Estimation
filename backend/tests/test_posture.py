import unittest
from types import SimpleNamespace

from mediapipe_util import POSE_LANDMARKS, default_model_path
from posture import MetricSmoother, build_api_result, compute_metrics, select_correction


def make_landmarks(hidden_side=None):
    landmarks = [
        SimpleNamespace(x=0.5, y=0.3, z=0.0, visibility=0.95)
        for _ in range(33)
    ]
    for side, x in (("left", 0.35), ("right", 0.65)):
        for joint, y in (("ear", 0.25), ("shoulder", 0.45), ("elbow", 0.60),
                         ("wrist", 0.70), ("hip", 0.80)):
            landmark = landmarks[POSE_LANDMARKS[f"{side}_{joint}"]]
            landmark.x = x
            landmark.y = y
            if side == hidden_side:
                landmark.visibility = 0.15
    return landmarks


def metrics(landmarks, mode="auto"):
    return compute_metrics(landmarks, 640, 480, POSE_LANDMARKS, mode, smoother=None)


class PostureTests(unittest.TestCase):
    def test_bundled_model_exists(self):
        self.assertTrue(default_model_path().is_file())

    def test_empty_pose(self):
        self.assertIsNone(metrics([]))

    def test_front_pose_and_forward_head_penalty(self):
        landmarks = make_landmarks()
        upright = metrics(landmarks)
        self.assertEqual(upright.view_mode, "front")
        self.assertTrue(upright.visibility_ok)
        self.assertEqual(upright.shoulder_tilt_deg, 0.0)
        self.assertEqual(upright.upper_body_tilt_deg, 0.0)
        self.assertEqual(upright.classification, "Good")

        landmarks[POSE_LANDMARKS["nose"]].z = -0.15
        leaning = metrics(landmarks)
        self.assertTrue(leaning.turtle_neck)
        self.assertLess(leaning.total_score, upright.total_score)
        self.assertEqual(build_api_result(leaning)["correction_target"], "neck")
        self.assertEqual(build_api_result(leaning)["coordinates"]["nose"], (320, 144, -0.15))

    def test_side_pose_uses_visible_side(self):
        landmarks = make_landmarks(hidden_side="right")
        side = metrics(landmarks)
        self.assertEqual((side.view_mode, side.reference_side), ("side", "left"))
        self.assertTrue(side.forward_head_measurement_ok)
        self.assertEqual(side.side_head_forward_ratio, 0.0)
        self.assertFalse(metrics(landmarks, mode="front").visibility_ok)

    def test_out_of_frame_hip_invalidates_measurement(self):
        landmarks = make_landmarks()
        landmarks[POSE_LANDMARKS["left_hip"]].y = 1.2
        result = build_api_result(metrics(landmarks, mode="front"))
        self.assertTrue(result["has_pose"])
        self.assertFalse(result["measurement_ok"])
        self.assertIsNone(result["correction_target"])

    def test_side_view_can_measure_without_both_shoulders(self):
        result = build_api_result(metrics(make_landmarks(hidden_side="right")))
        self.assertTrue(result["measurement_ok"])
        self.assertFalse(result["shoulder_measurement_ok"])
        self.assertNotEqual(result["correction_target"], "shoulder")

    def test_prioritizes_severity_then_weighted_loss(self):
        self.assertEqual(select_correction([
            ("neck", "Warning", 40, 0.4),
            ("body", "Needs Correction", 60, 0.3),
            ("shoulder", "Needs Correction", 40, 0.3),
        ]), "shoulder")
        self.assertIsNone(select_correction([("neck", "Good", 99, 0.4)]))

    def test_smoothing_resets_for_missing_measurement_and_view_change(self):
        smoother = MetricSmoother()
        smoother.smooth_frame((("neck", 40),), view=("front", None))
        self.assertEqual(smoother.smooth_frame((("neck", None),), view=("front", None)), (None,))
        self.assertEqual(smoother.smooth_frame((("neck", 70),), view=("front", None)), (70,))
        self.assertEqual(smoother.smooth_frame((("neck", 20),), view=("side", "left")), (20,))

    def test_batch_smoothing_matches_single_measurement_updates(self):
        batch = MetricSmoother(alpha=0.5, window_size=2)
        single = MetricSmoother(alpha=0.5, window_size=2)
        for neck, shoulder in ((10, None), (20, 5), (None, 10), (40, None), (60, 15)):
            measurements = (("neck", neck), ("shoulder", shoulder))
            self.assertEqual(batch.smooth_frame(measurements), tuple(
                single.smooth(key, value) for key, value in measurements
            ))
        batch.reset()
        self.assertEqual(batch.smooth_frame((("neck", None),)), (None,))


if __name__ == "__main__":
    unittest.main()
