import math
import unittest
from types import SimpleNamespace

import numpy as np

from experiments.fhp import COLUMNS, profile, spatial
from posture import analyze_landmarks
from test_head_pose import world
from test_posture import make_landmarks


class FeatureTests(unittest.TestCase):
    def test_scale_yaw_and_translation(self):
        xyz = np.array([[.2,0,0],[-.2,0,0],[.07,-.2,-.08],[-.07,-.2,-.08],
                        [0,-.2,-.17],[.1,.4,0],[-.1,.4,0]])
        ref = spatial(xyz)
        self.assertAlmostEqual(ref["ear_forward_sw"], .2)
        self.assertAlmostEqual(ref["neck_relative_deg"], math.degrees(math.atan(.4)))
        for angle in (-90,-45,0,45,90):
            a = math.radians(angle)
            c,s = math.cos(a),math.sin(a)
            transformed = 2 * xyz @ np.array([[c,0,s],[0,1,0],[-s,0,c]]) + 1
            for k,v in spatial(transformed).items():
                self.assertAlmostEqual(v, ref[k])
        self.assertIsNone(spatial(xyz[:5])["neck_relative_deg"])

    def test_mirror_and_missing_eye(self):
        a = profile((0,0),(10,-10),(20,-10),(16,-16))
        b = profile((0,0),(-20,-20),(-40,-20),(-32,-32))
        self.assertEqual(a,b)
        self.assertAlmostEqual(a["eye_shoulder_deg"],45)
        self.assertIsNone(profile((0,0),(10,-10),(20,-10),None)["eye_shoulder_deg"])
        self.assertIsNone(profile((0,0),(10,-10),(10,-10),None)["ear_forward_face"])

    def test_head_gate_and_personal_delta(self):
        pose = make_landmarks()
        pose[0].z = -.26
        frame = SimpleNamespace(shape=(480,640,3))
        results = SimpleNamespace(pose_landmarks=[pose], pose_world_landmarks=[world(down=40)])
        self.assertIsNone(analyze_landmarks(frame, results, None)["fhp_features"])
        audit = analyze_landmarks(frame, results, None, audit=True)
        self.assertIsNone(audit["fhp_grade"])
        self.assertIsNotNone(audit["fhp_features"])
        results.pose_world_landmarks = [world()]
        result = analyze_landmarks(frame, results, None, {"front":{"z":-.2}})
        values = result["fhp_features"]["values"]
        self.assertEqual(tuple(values), COLUMNS)
        self.assertEqual(values["depth_delta"], .06)
        self.assertIsNone(values["ear_shoulder_deg"])
