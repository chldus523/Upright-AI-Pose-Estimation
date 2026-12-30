import unittest

import numpy as np
from experiments.pose_features import UPPER, upper_features, world_points, features
from mediapipe_util import POSE_LANDMARKS
from test_head_pose import world


class FeatureTests(unittest.TestCase):
    def test_batch_matches_single_and_translation_scale(self):
        p = world_points(world(body=45), POSE_LANDMARKS, UPPER)
        x = upper_features(p)
        self.assertEqual(x.shape, (15,))
        np.testing.assert_allclose(upper_features(np.stack([p, 2*p + 1])), [x, x], atol=1e-10)

    def test_reject_invalid_points(self):
        for value in (0, float("nan")):
            with self.assertRaises(ValueError):
                upper_features(np.full((5, 3), value))

    def test_trunk_feature_order(self):
        xyz = np.array([[1, 0, -1], [-1, 0, -1], [1, 2, 0], [-1, 2, 0]])
        np.testing.assert_allclose(features(xyz), [0, -1, -.5, 0, 0, 0, 0])
