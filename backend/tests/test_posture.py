import unittest
from types import SimpleNamespace

from mediapipe_util import POSE_LANDMARKS, default_model_path
from posture import (
    CORRECTION_GUIDANCE_FHP,
    MetricSmoother,
    build_api_result,
    compute_fhp_grade_front,
    compute_fhp_grade_side,
    compute_metrics,
    score_cva_smooth,
    score_forward_ratio_smooth,
    score_head_forward_z_smooth,
    score_shf_smooth,
    select_correction,
)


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
        self.assertEqual(default_model_path().name, "pose_landmarker_full.task")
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

    def test_out_of_frame_hip_enables_upper_body(self):
        landmarks = make_landmarks()
        landmarks[POSE_LANDMARKS["left_hip"]].y = 1.2
        result = build_api_result(metrics(landmarks, mode="front"))
        self.assertTrue(result["has_pose"])
        self.assertTrue(result["measurement_ok"])
        self.assertEqual(result["measurement_mode"], "upper_body")
        self.assertIsNone(result["trunk_score"])
        self.assertIsNone(result["upper_body_tilt_deg"])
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


class FHPGradeTests(unittest.TestCase):
    def test_grade_side_normal(self):
        self.assertEqual(compute_fhp_grade_side(60.0, 0.05), 0)

    def test_grade_side_mild_cva(self):
        # 48 <= cva < 55 → Grade 1
        self.assertEqual(compute_fhp_grade_side(50.0, 0.05), 1)

    def test_grade_side_moderate_cva(self):
        # 38 <= cva < 48 → Grade 2
        self.assertEqual(compute_fhp_grade_side(43.0, 0.05), 2)

    def test_grade_side_severe_cva(self):
        # cva < 38 → Grade 3
        self.assertEqual(compute_fhp_grade_side(30.0, 0.05), 3)

    def test_grade_side_shf_dominates(self):
        # Normal CVA but SHF ratio > 0.30 (Grade 3) → SHF wins
        self.assertEqual(compute_fhp_grade_side(60.0, 0.35), 3)

    def test_grade_side_moderate_shf_mild_cva_gives_moderate(self):
        # SHF grade 2 (0.22-0.30) beats CVA grade 1
        self.assertEqual(compute_fhp_grade_side(50.0, 0.25), 2)

    def test_grade_front_normal(self):
        self.assertEqual(compute_fhp_grade_front(0.0, 0.0), 0)

    def test_grade_front_mild_z(self):
        # -0.05 < z < -0.02 → Grade 1
        self.assertEqual(compute_fhp_grade_front(-0.03, 0.0), 1)

    def test_grade_front_moderate_z(self):
        # -0.08 < z < -0.05 → Grade 2
        self.assertEqual(compute_fhp_grade_front(-0.06, 0.0), 2)

    def test_grade_front_severe_z(self):
        self.assertEqual(compute_fhp_grade_front(-0.15, 0.0), 3)

    def test_front_lateral_motion_does_not_change_grade_or_score(self):
        self.assertEqual(compute_fhp_grade_front(0.0, 0.20), 0)
        landmarks = make_landmarks()
        upright = metrics(landmarks)
        for name in ("left_ear", "right_ear", "nose"):
            landmarks[POSE_LANDMARKS[name]].x += 0.10
        shifted = metrics(landmarks)
        self.assertEqual(shifted.fhp_grade, 0)
        self.assertEqual(shifted.neck_score, upright.neck_score)
        self.assertIsNone(build_api_result(shifted)["forward_ratio"])

    def test_unavailable_is_not_normal(self):
        self.assertIsNone(compute_fhp_grade_front(None))
        self.assertIsNone(compute_fhp_grade_side(None, None))
        for landmarks in ([], make_landmarks()[:10], make_landmarks(hidden_side="left")):
            result = build_api_result(metrics(landmarks, mode="front"))
            self.assertFalse(result["measurement_ok"])
            self.assertFalse(result["forward_head_measurement_ok"])
            self.assertEqual(result["status"], "Unavailable")
            for key in ("fhp_grade", "turtle_neck", "total_score", "neck_score",
                        "neck_angle_deg", "correction_target"):
                self.assertIsNone(result[key])

    def test_invalid_landmark_data(self):
        for name, key, value in (("nose", "z", float("nan")), ("nose", "visibility", None),
                                 ("nose", "presence", 0.1), ("left_hip", "y", 0.45),
                                 ("left_ear", "y", 0.6), ("nose", "x", float("inf"))):
            with self.subTest(name=name, key=key):
                landmarks = make_landmarks()
                setattr(landmarks[POSE_LANDMARKS[name]], key, value)
                self.assertFalse(build_api_result(metrics(landmarks))["measurement_ok"])

    def test_side_selection_ignores_visible_wrists_with_hidden_hip(self):
        landmarks = make_landmarks()
        for name in ("left_hip", "right_elbow", "right_wrist"):
            landmarks[POSE_LANDMARKS[name]].visibility = 0.1
        side = metrics(landmarks, "side")
        self.assertEqual(side.reference_side, "right")
        self.assertTrue(build_api_result(side)["measurement_ok"])

    def test_side_grade_uses_filtered_ratio_and_resets_after_gap(self):
        smoother = MetricSmoother(alpha=0.1, window_size=4)

        def measure(points):
            return compute_metrics(points, 640, 480, POSE_LANDMARKS, "side", smoother=smoother)

        landmarks = make_landmarks(hidden_side="right")
        measure(landmarks)
        landmarks[POSE_LANDMARKS["left_ear"]].x += 0.12
        spike = measure(landmarks)
        self.assertEqual(spike.side_head_forward_ratio, spike.forward_ratio)
        self.assertEqual(spike.fhp_grade, 0)
        measure([])
        self.assertEqual(measure(landmarks).fhp_grade, 3)

    def test_upright_pose_fhp_grade_zero(self):
        m = metrics(make_landmarks())
        self.assertEqual(m.fhp_grade, 0)
        self.assertFalse(m.turtle_neck)

    def test_severe_nose_forward_fhp_grade_three(self):
        landmarks = make_landmarks()
        landmarks[POSE_LANDMARKS["nose"]].z = -0.15
        m = metrics(landmarks)
        self.assertEqual(m.fhp_grade, 3)
        self.assertTrue(m.turtle_neck)

    def test_mild_nose_forward_fhp_grade_one(self):
        landmarks = make_landmarks()
        landmarks[POSE_LANDMARKS["nose"]].z = -0.03
        m = metrics(landmarks)
        self.assertGreaterEqual(m.fhp_grade, 1)
        self.assertTrue(m.turtle_neck)

    def test_api_result_includes_fhp_grade(self):
        result = build_api_result(metrics(make_landmarks()))
        self.assertIn("fhp_grade", result)
        self.assertIsInstance(result["fhp_grade"], int)
        self.assertEqual(result["fhp_grade"], 0)

    def test_grade_specific_correction_message_for_neck(self):
        landmarks = make_landmarks()
        landmarks[POSE_LANDMARKS["nose"]].z = -0.15
        result = build_api_result(metrics(landmarks))
        self.assertEqual(result["correction_target"], "neck")
        self.assertEqual(result["correction_message"], CORRECTION_GUIDANCE_FHP[3])

    def test_score_cva_smooth_monotone_increasing(self):
        values = [20.0, 30.0, 38.0, 44.0, 48.0, 55.0, 65.0, 80.0]
        scores = [score_cva_smooth(v) for v in values]
        for i in range(len(scores) - 1):
            self.assertLessEqual(scores[i], scores[i + 1],
                msg=f"score_cva_smooth not monotone at index {i}: {scores[i]} > {scores[i+1]}")

    def test_score_head_forward_z_smooth_monotone_decreasing(self):
        # More negative z → worse → lower score
        values = [-0.20, -0.10, -0.08, -0.05, -0.02, 0.0, 0.02]
        scores = [score_head_forward_z_smooth(v) for v in values]
        for i in range(len(scores) - 1):
            self.assertLessEqual(scores[i], scores[i + 1],
                msg=f"score_head_forward_z_smooth not monotone at index {i}: {scores[i]} > {scores[i+1]}")

    def test_score_forward_ratio_smooth_monotone_decreasing(self):
        # Larger ratio → worse → lower score
        values = [0.0, 0.03, 0.05, 0.10, 0.14, 0.20, 0.30]
        scores = [score_forward_ratio_smooth(v) for v in values]
        for i in range(len(scores) - 1):
            self.assertGreaterEqual(scores[i], scores[i + 1],
                msg=f"score_forward_ratio_smooth not monotone at index {i}: {scores[i]} < {scores[i+1]}")

    def test_score_shf_smooth_monotone_decreasing(self):
        values = [0.0, 0.08, 0.14, 0.22, 0.30, 0.40]
        scores = [score_shf_smooth(v) for v in values]
        for i in range(len(scores) - 1):
            self.assertGreaterEqual(scores[i], scores[i + 1],
                msg=f"score_shf_smooth not monotone at index {i}: {scores[i]} < {scores[i+1]}")

    def test_score_grade_boundaries_no_jump(self):
        # Score at each CVA grade boundary should differ by < 20 (no cliff)
        boundaries = [38.0, 48.0, 55.0]
        for b in boundaries:
            below = score_cva_smooth(b - 0.1)
            above = score_cva_smooth(b + 0.1)
            self.assertLess(abs(above - below), 20,
                msg=f"Large jump at CVA boundary {b}: below={below}, above={above}")


if __name__ == "__main__":
    unittest.main()
