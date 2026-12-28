import unittest

from compare_models import JOINTS, summarize


def sample(grade, x=0):
    row = dict(model="test", stage="SIDE neutral", infer_ms=9, total_ms=10,
               measurement_ok=grade is not None, has_pose=grade is not None,
               fhp_grade=grade, view_mode="side", neck_angle_deg=45)
    for joint in JOINTS:
        row[joint+"_x"] = x
        row[joint+"_y"] = 0
    return row


class ComparisonTests(unittest.TestCase):
    def test_missing_pose_is_not_grade_zero(self):
        result = summarize([sample(None)])
        self.assertEqual(result["grade_counts"], [0]*4)
        self.assertIsNone(result["side_cva_sd"])
        self.assertIsNone(result["median_motion_px"])

    def test_gap_breaks_transitions(self):
        result = summarize([sample(0), sample(1, 3), sample(None), sample(3)])
        self.assertEqual(result["pairs"], 1)
        self.assertEqual(result["changes"], 1)
        self.assertEqual(result["grade_counts"], [1, 1, 0, 1])
        self.assertEqual(result["median_motion_px"], 3)
        self.assertEqual(result["fps"], 100)
