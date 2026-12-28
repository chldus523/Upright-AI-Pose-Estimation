import math
import sys
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from mediapipe_util import (
    POSE_LANDMARKS, VISIBILITY_THRESHOLD, create_pose_landmarker,
    default_model_path, detect_pose,
)
from posture import NECK_WARNING_THRESHOLD


def calculate_cva(ear, shoulder, width, height):
    # 좌우 어느 쪽을 보고 앉아도 같은 각도가 나오도록 dx는 절댓값을 사용
    dx = abs(ear.x - shoulder.x) * width
    dy = (shoulder.y - ear.y) * height
    if not math.isfinite(dx) or not math.isfinite(dy) or dy <= 0:
        return None
    return math.degrees(math.atan2(dy, dx))


def measure_cva(landmarks, width, height):
    best_visibility = VISIBILITY_THRESHOLD
    best_angle = None
    for side in ("left", "right"):
        ear = landmarks[POSE_LANDMARKS[f"{side}_ear"]]
        shoulder = landmarks[POSE_LANDMARKS[f"{side}_shoulder"]]
        if not all((point.visibility or 0) >= best_visibility for point in (ear, shoulder)):
            continue
        angle = calculate_cva(ear, shoulder, width, height)
        if angle is not None:
            best_visibility = min(ear.visibility, shoulder.visibility)
            best_angle = angle
    return best_angle


def main():
    cap = cv2.VideoCapture(0)

    try:
        if not cap.isOpened():
            raise RuntimeError("카메라를 열 수 없습니다. 연결 상태와 접근 권한을 확인하세요.")
        with create_pose_landmarker(str(default_model_path())) as pose:
            timestamp_ms = 0
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break

                timestamp_ms = max(timestamp_ms + 1, time.monotonic_ns() // 1_000_000)
                results = detect_pose(pose, frame, timestamp_ms)

                angle = None
                if results.pose_landmarks:
                    height, width = frame.shape[:2]
                    angle = measure_cva(results.pose_landmarks[0], width, height)

                if angle is None:
                    label, color = "CVA: N/A", (0, 200, 255)
                else:
                    bad = angle < NECK_WARNING_THRESHOLD
                    status = "BAD POSTURE" if bad else "GOOD POSTURE"
                    label = f"CVA: {angle:.2f}  {status}"
                    color = (0, 0, 255) if bad else (0, 255, 0)
                cv2.putText(frame, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)

                cv2.imshow('CVA Test', frame)

                if cv2.waitKey(1) & 0xFF == 27:
                    break

    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
