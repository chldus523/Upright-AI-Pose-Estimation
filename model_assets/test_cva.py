import unittest
from types import SimpleNamespace
from unittest.mock import patch

import cva_test as cva


def point(x, y, visibility=0.9):
    return SimpleNamespace(x=x, y=y, visibility=visibility)


class CvaTest(unittest.TestCase):
    def test_mirrored_angles_use_pixel_dimensions(self):
        for x in (0.25, 0.75):
            angle = cva.calculate_cva(point(x, 0.25), point(0.5, 0.75), 800, 400)
            self.assertAlmostEqual(angle, 45)

    def test_choose_more_visible_pair(self):
        landmarks = [point(0, 0, 0) for _ in range(33)]
        landmarks[7], landmarks[11] = point(0.25, 0.25), point(0.5, 0.75, 0.6)
        landmarks[8], landmarks[12] = point(0.5, 0.25), point(0.5, 0.75)
        self.assertEqual(cva.measure_cva(landmarks, 800, 400), 90)
        landmarks[8].visibility = 0.1
        self.assertAlmostEqual(cva.measure_cva(landmarks, 800, 400), 45)
        landmarks[11].visibility = None
        self.assertIsNone(cva.measure_cva(landmarks, 800, 400))

    def test_invalid_geometry(self):
        for y in (0.5, 0.7, float("nan")):
            self.assertIsNone(cva.calculate_cva(point(0.5, y), point(0.5, 0.5), 800, 400))

    @patch.object(cva.cv2, "destroyAllWindows")
    @patch.object(cva.cv2, "VideoCapture")
    def test_cleanup_on_model_failure(self, camera, destroy):
        with patch.object(cva, "create_pose_landmarker", side_effect=RuntimeError("model")):
            with self.assertRaisesRegex(RuntimeError, "model"):
                cva.main()
        camera.return_value.release.assert_called_once()
        destroy.assert_called_once()
