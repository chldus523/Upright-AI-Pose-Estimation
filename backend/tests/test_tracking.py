import unittest

from posture import MetricSmoother, build_api_result, compute_metrics
from mediapipe_util import POSE_LANDMARKS
from test_posture import make_landmarks
from test_trunk import world
from tracking import Tracking


class TrackingTests(unittest.TestCase):
    def test_direction(self):
        state = Tracking()
        self.assertIsNone(state.direction(None))
        self.assertEqual(state.direction("front"), "front")
        for _ in range(4):
            self.assertEqual(state.direction("side"), "front")
        self.assertEqual(state.direction(None), "front")
        for _ in range(4):
            self.assertEqual(state.direction("side"), "front")
        self.assertEqual(state.direction("side"), "side")

    def test_hold(self):
        state = Tracking()
        for t, raw, expected in [(0, 0, 0), (1, 2, 0), (1.9, 2, 0), (2, 2, 2),
                                 (3, 0, 2), (4, 0, 2), (4.5, 0, 0)]:
            self.assertEqual(state.stabilize(raw, "front", t), expected)
        self.assertEqual(state.stabilize(3, "side", 5), 3)

    def test_geometry_and_override(self):
        points = world(0)
        points[POSE_LANDMARKS["left_shoulder"]].x = -0.16
        points[POSE_LANDMARKS["left_shoulder"]].z = 0.36
        smoother = MetricSmoother()

        def sample(t, coords, mode="auto"):
            return compute_metrics(make_landmarks(), 640, 480, POSE_LANDMARKS, mode,
                                   world_landmarks=coords, smoother=smoother, timestamp=t)

        self.assertEqual(sample(0, points).view_mode, "side")
        self.assertEqual(sample(2, world(0)).view_mode, "front")
        self.assertEqual(sample(3, points, "front").view_mode, "front")

    def test_reasons(self):
        self.assertEqual(build_api_result(None)["measurement_reason"], "no_pose")
        for joint in ("ear", "shoulder"):
            points = make_landmarks()
            points[POSE_LANDMARKS["left_" + joint]].visibility = 0
            data = build_api_result(compute_metrics(points, 640, 480, POSE_LANDMARKS, "front"))
            self.assertEqual(data["measurement_reason"], joint)
            self.assertFalse(data["measurement_ok"])
