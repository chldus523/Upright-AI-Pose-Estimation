"""Export real HuMoLs features separately from rotated MultiPosture samples."""
import argparse
import csv
import json
from urllib.request import urlretrieve
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from experiments.multiposture import CACHE, load_rows
from experiments.pose_features import UPPER, UPPER_FEATURES, upper_features, world_points
from mediapipe_util import POSE_LANDMARKS, create_pose_landmarker, default_model_path, detect_pose
from posture import MetricSmoother, analyze_landmarks

OUT = CACHE / "views"
HERE = Path(__file__).parent / "experiments"


def augmented():
    rows, points = load_rows(UPPER)
    ids = np.array([int(row["subject"]) for row in rows])
    split = np.where(ids <= 9, "train", np.where(ids <= 11, "validation", "test"))
    labels = np.array([r["upperbody_label"] for r in rows])
    counts = {}
    rng = np.random.default_rng(42)
    for view, bounds in (("front", (0, 17)), ("oblique", (24, 48)), ("side", (65, 89))):
        # Rotate around vertical only. Preserve the original posture relative to shoulders.
        axis = points[:, 0] - points[:, 1]
        target = rng.uniform(*bounds, len(rows)) * rng.choice([-1, 1], size=len(rows))
        theta = (np.radians(target) - np.arctan2(axis[:, 2], axis[:, 0]))[:, None]
        rotated = points.copy()
        x, z = points[:, :, 0], points[:, :, 2]
        rotated[:, :, 0] = x*np.cos(theta) - z*np.sin(theta)
        rotated[:, :, 2] = x*np.sin(theta) + z*np.cos(theta)
        np.savez_compressed(OUT / f"synthetic_{view}.npz", X=upper_features(rotated),
                            columns=UPPER_FEATURES, subject=ids, split=split, source_row=np.arange(len(rows)),
                            trunk_label=labels, target_yaw=target)
        counts[view] = dict(Counter(split.tolist()))
    return counts


def extract(path):
    cap = cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened():
            raise ValueError(str(path))
        fps = cap.get(cv2.CAP_PROP_FPS)
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        smoother = MetricSmoother()
        with create_pose_landmarker(str(default_model_path())) as model:
            for index in range(min(30, count)):
                frame_no = index * max(1, int(fps / 3))
                if frame_no >= count:
                    break
                if index:
                    for _ in range(max(1, int(fps / 3))-1):
                        cap.grab()
                ok, frame = cap.read()
                if not ok:
                    break
                h, w = frame.shape[:2]
                frame = cv2.resize(frame, (640, round(h*640/w)), interpolation=cv2.INTER_AREA)
                t = frame_no / fps
                result = detect_pose(model, frame, round(t*1000))
                data = analyze_landmarks(frame, result, smoother, timestamp=t)
                row = dict(clip=path.stem, frame=frame_no, predicted_view=data["view_mode"],
                           reason=data["measurement_reason"], valid=data["measurement_ok"],
                           head=data["head_direction"], angle=data["view_angle_deg"])
                if result.pose_world_landmarks:
                    points = world_points(result.pose_world_landmarks[0], POSE_LANDMARKS, UPPER)
                    try:
                        row.update(zip(UPPER_FEATURES, upper_features(points)))
                    except ValueError:
                        pass
                yield row
    finally:
        cap.release()


# HuMoLs published labels and visual review of a single sample at t=1s.
# Review is a weak label. Never replace this with the output of estimate_view.
PUBLISHED_SIDE = {13, 21, 76, 86, 87, 88, 101}
REVIEW = {
    "side": [13, 21],
    "oblique": [24, 26, 76, 87, 88, 89, 96],
    "uncertain": [3, 4, 10, 25, 70, 71, 78, 84, 85, 86, 91, 95, 97, 101],
    "front": [5, 6, 7, 8, 11, 14, 15, 16, 17, 18, 19, 20, 23, 65, 66, 67, 68,
              69, 72, 73, 74, 75, 77, 79, 82, 83, 90, 92, 93, 94, 98, 99, 100],
}


def export_real():
    groups = {}
    fields = ["clip", "frame", "published_view", "review_view", "predicted_view",
              "reason", "valid", "head", "angle", *UPPER_FEATURES]
    for view, clips in REVIEW.items():
        rows = []
        for number in clips:
            data = json.loads((OUT / f"hum{number}.json").read_text())
            for row in data:
                row.update(review_view=view, published_view="side" if number in PUBLISHED_SIDE else "front")
                rows.append(row)
        with (OUT / f"real_{view}.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        groups[view] = dict(clips=len(clips), frames=len(rows),
                            usable=sum(r["valid"] and "nose_x" in r for r in rows))
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--extract", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    counts = augmented()
    if args.download or args.extract:
        for number in sorted(n for ids in REVIEW.values() for n in ids):
            path = CACHE.parent / f"hum{number}.mp4"
            if args.download and not path.exists():
                tmp = path.with_suffix(".part")
                urlretrieve(f"https://datashare.ed.ac.uk/bitstream/handle/10283/8851/{number}.mp4", tmp)
                tmp.replace(path)
            target = OUT / (path.stem + ".json")
            if not target.exists():
                rows = list(extract(path))
                if not rows:
                    raise ValueError(str(path))
                target.write_text(json.dumps(rows, allow_nan=False))
                print(path.stem, len(rows), flush=True)
        report = dict(real=export_real(), synthetic=counts)
        (OUT / "manifest.json").write_text(json.dumps(report, indent=2))
        print(report)
    else:
        print(counts)


if __name__ == "__main__":
    main()
