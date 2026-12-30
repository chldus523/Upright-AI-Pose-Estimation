"""Match the manually reviewed COCO person to Full, saving local features only."""
import csv
import json
from urllib.request import urlretrieve

from experiments.fhp import csv_fields

import cv2
import numpy as np
from mediapipe_util import POSE_LANDMARKS, default_model_path, create_pose_landmarker, detect_pose_image, vision
from experiments.prepare_fhp import ROOT, reviewed, write
from experiments.pose_features import UPPER, UPPER_FEATURES, upper_features, world_points
from posture import analyze_landmarks


def extract(model, row):
    path = ROOT/"photos"/row["image"]
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        urlretrieve(row["url"].replace("images.cocodataset.org", "s3.amazonaws.com/images.cocodataset.org"), path)
    frame = cv2.imread(str(path))
    x,y,w,h = json.loads(row["bbox"])
    x0, y0 = max(0,int(x-.12*w)), max(0,int(y-.12*h))
    crop = frame[y0:int(y+1.12*h), x0:int(x+1.12*w)]
    result = detect_pose_image(model, crop)
    if not result.pose_world_landmarks:
        return "no_pose"
    data = analyze_landmarks(crop, result, None, audit=True)
    row.update(predicted_view=data["view_mode"], head=data["head_direction"])
    kp = json.loads(row["keypoints"])
    errors = []
    for name, idx in [("nose",0), (row["side"]+"_ear",3), (row["side"]+"_shoulder",5)]:
        point = result.pose_landmarks[0][POSE_LANDMARKS[name]]
        start = (idx + int(idx > 0 and row["side"]=="right"))*3
        errors.append(np.hypot(point.x*crop.shape[1]+x0-kp[start],
                               point.y*crop.shape[0]+y0-kp[start+1]))
    row["max_error_ratio"] = round(max(errors)/float(row["torso_px"]),4)
    if row["max_error_ratio"] > .3:
        return "check_match"
    try:
        x = upper_features(world_points(result.pose_world_landmarks[0], POSE_LANDMARKS, UPPER))
    except ValueError:
        return "geometry"
    row.update(zip(UPPER_FEATURES, x))
    row.update(csv_fields(data), withheld=data["measurement_reason"], pitch=data["head_pitch_deg"], yaw=data["head_yaw_deg"])
    return "matched"


if __name__ == "__main__":
    from collections import Counter
    rows = reviewed()
    with create_pose_landmarker(str(default_model_path()), vision.RunningMode.IMAGE) as model:
        for row in rows:
            row.update(predicted_view="", head="", max_error_ratio="", withheld="", pitch="", yaw="")
            row.update(dict.fromkeys(UPPER_FEATURES))
            row.update(csv_fields({}))
            row["match"] = extract(model, row)
    write("side_features.csv", rows)
    print(Counter(r["match"] for r in rows))
