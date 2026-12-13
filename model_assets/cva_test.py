import math
import sys
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from mediapipe_util import create_pose_landmarker, default_model_path, detect_pose


def calculate_cva(ear, shoulder, width, height):
    # 좌우 어느 쪽을 보고 앉아도 같은 각도가 나오도록 dx는 절댓값을 사용
    dx = abs(ear.x - shoulder.x) * width
    dy = (shoulder.y - ear.y) * height
    return math.degrees(math.atan2(dy, dx))


def main():
    cap = cv2.VideoCapture(0)

    with create_pose_landmarker(str(default_model_path())) as pose:
        timestamp_ms = 0
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            timestamp_ms = max(timestamp_ms + 1, time.monotonic_ns() // 1_000_000)
            results = detect_pose(pose, frame, timestamp_ms)

            if results.pose_landmarks:
                landmarks = results.pose_landmarks[0]

                ear = landmarks[7]        # 귀
                shoulder = landmarks[11] # C7 대체

                height, width = frame.shape[:2]
                CVA = calculate_cva(ear, shoulder, width, height)

                if CVA < 38:
                    text = "BAD POSTURE"
                else:
                    text = "GOOD POSTURE"

                cv2.putText(frame, f"CVA: {CVA:.2f}", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0,255,0), 2)
                cv2.putText(frame, text, (10, 70),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0,0,255), 2)

            cv2.imshow('CVA Test', frame)

            if cv2.waitKey(1) & 0xFF == 27:
                break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
