"""Compare Pose Landmarker variants on identical decoded frames (local only)."""
import argparse
from collections import Counter
import csv
import json
import time
from pathlib import Path
from urllib.request import urlretrieve

from experiments.fhp import csv_fields

import cv2
import numpy as np

from mediapipe_util import (POSE_LANDMARKS, VISIBILITY_THRESHOLD, create_pose_landmarker,
                            bundled_model_path, detect_pose)
from posture import MetricSmoother, analyze_landmarks

CACHE = Path(__file__).resolve().parent / ".cache"
STEPS = ("FRONT neutral", "FRONT head forward", "FRONT look down",
         "SIDE neutral", "SIDE head forward", "SIDE look down",
         "FRONT cover one ear", "OUT OF FRAME")
JOINTS = ("left_ear", "right_ear", "left_shoulder", "right_shoulder")


def models():
    paths = {name: bundled_model_path(name) for name in ("lite", "full")}
    path = CACHE / "models" / "heavy.task"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        url = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
               "pose_landmarker_heavy/float16/1/pose_landmarker_heavy.task")
        tmp = path.with_suffix(".part")
        urlretrieve(url, tmp)
        tmp.replace(path)
    paths["heavy"] = path
    return paths


def resize(frame):
    h, w = frame.shape[:2]
    return cv2.resize(frame, (640, round(640*h/w)), interpolation=cv2.INTER_AREA)


def capture(camera):
    cap = cv2.VideoCapture(camera)
    samples = []
    try:
        if not cap.isOpened():
            raise RuntimeError("카메라 연결 및 macOS 카메라 권한을 확인하세요.")
        start = None
        deadline = time.monotonic() + 90
        while True:
            ok, frame = cap.read()
            if not ok:
                raise RuntimeError("카메라 프레임 읽기 실패")
            now = time.monotonic()
            frame = resize(frame)
            label = "SPACE: start | ESC: cancel | Show head to hips"
            if start is None:
                if now > deadline:
                    raise SystemExit("촬영 대기 시간 초과")
            else:
                elapsed = now - start
                step = int(elapsed // 7)
                if step >= len(STEPS):
                    break
                phase = elapsed % 7
                label = f"{step+1}/{len(STEPS)} {STEPS[step]} | "
                label += f"Prepare {3-phase:.1f}s" if phase < 3 else f"Hold {7-phase:.1f}s"
                if phase >= 3 and (not samples or elapsed - samples[-1][0] >= .063):
                    samples.append((elapsed, STEPS[step], frame))
            preview = cv2.flip(frame, 1)
            cv2.rectangle(preview, (0, 0), (640, 40), (0, 0, 0), -1)
            cv2.putText(preview, label, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, .67, (0, 255, 255), 2)
            cv2.imshow("Posture benchmark", preview)
            key = cv2.waitKey(1) & 255
            if key == 27 or cv2.getWindowProperty("Posture benchmark", cv2.WND_PROP_VISIBLE) < 1:
                raise SystemExit("촬영 취소")
            if key == 32 and start is None:
                start = time.monotonic()
    finally:
        cap.release()
        cv2.destroyAllWindows()
    return samples


def video(path, seconds):
    cap = cv2.VideoCapture(str(path))
    samples = []
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        for i in range(int(fps * seconds)):
            ok, frame = cap.read()
            if not ok:
                break
            if not samples or i/fps - samples[-1][0] >= .063:
                samples.append((i/fps, "video", resize(frame)))
    finally:
        cap.release()
    return samples


def run(name, path, samples):
    rows = []
    with create_pose_landmarker(str(path)) as pose:
        blank = np.zeros_like(samples[0][2])
        for i in range(10):
            detect_pose(pose, blank, i)
        smoother = MetricSmoother()
        last = None
        for t, stage, frame in samples:
            if stage != last:
                smoother.reset()
                last = stage
            start = time.perf_counter()
            result = detect_pose(pose, frame, 100 + round(t*1000))
            mid = time.perf_counter()
            data = analyze_landmarks(frame, result, smoother, timestamp=t)
            end = time.perf_counter()
            row = dict(model=name, stage=stage, sec=round(t, 4),
                       infer_ms=(mid-start)*1000, total_ms=(end-start)*1000)
            for key in ("head_direction", "head_pitch_deg", "head_yaw_deg", "measurement_reason", "view_angle_deg", "has_pose", "measurement_ok", "view_mode", "fhp_grade", "neck_angle_deg"):
                row[key] = data[key]
            row.update(csv_fields(data))
            for joint in JOINTS:
                point = result.pose_landmarks[0][POSE_LANDMARKS[joint]] if result.pose_landmarks else None
                visible = point and (point.visibility or 0) >= VISIBILITY_THRESHOLD
                row[joint+"_x"] = point.x * frame.shape[1] if visible else None
                row[joint+"_y"] = point.y * frame.shape[0] if visible else None
            rows.append(row)
    return rows


def summarize(rows):
    valid = [r for r in rows if r["measurement_ok"]]
    times = [r["total_ms"] for r in rows]
    changes = pairs = 0
    shifts = []
    for a, b in zip(rows, rows[1:]):
        if a["stage"] != b["stage"] or not (a["measurement_ok"] and b["measurement_ok"]):
            continue
        pairs += 1
        changes += a["fhp_grade"] != b["fhp_grade"]
        for joint in JOINTS:
            x, y = joint+"_x", joint+"_y"
            if a[x] is not None and b[x] is not None:
                shifts.append(np.hypot(a[x]-b[x], a[y]-b[y]))
    side = [r["neck_angle_deg"] for r in valid if r["view_mode"] == "side"]
    return dict(model=rows[0]["model"], stage=rows[0]["stage"], frames=len(rows),
                failures=dict(Counter(r.get("measurement_reason") for r in rows if not r["measurement_ok"])),
                pose=sum(r["has_pose"] for r in rows), valid=len(valid),
                infer_ms=round(float(np.mean([r["infer_ms"] for r in rows])), 3),
                mean_ms=round(float(np.mean(times)), 3), p95_ms=round(float(np.percentile(times, 95)), 3),
                fps=round(1000/float(np.mean(times)), 1),
                median_motion_px=round(float(np.median(shifts)), 3) if shifts else None,
                oblique_frames=sum(r.get("view_mode") == "oblique" for r in valid),
                side_frames=len(side), side_cva_sd=round(float(np.std(side)), 3) if len(side)>1 else None,
                grade_counts=[sum(r["fhp_grade"] == g for r in valid) for g in range(4)],
                changes=changes, pairs=pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--camera", type=int)
    source.add_argument("--video", type=Path)
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--out", type=Path, default=CACHE / "comparison")
    args = parser.parse_args()
    paths = models()
    samples = capture(args.camera) if args.video is None else video(args.video, args.seconds)
    if not samples:
        parser.error("분석할 영상 프레임이 없습니다.")
    args.out.mkdir(exist_ok=True, parents=True)
    summary = []
    with (args.out / "frames.csv").open("w", newline="") as stream:
        for index, (name, path) in enumerate(paths.items()):
            rows = run(name, path, samples)
            if index == 0:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
            writer.writerows(rows)
            for stage in dict.fromkeys(r["stage"] for r in rows):
                stats = summarize([r for r in rows if r["stage"] == stage])
                summary.append(stats)
                print(stats, flush=True)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
