"""Replay Full landmarks through current and archived posture modules."""
import csv
import json
from collections import Counter
import previous_posture as previous
from compare_models import CACHE, video
from mediapipe_util import create_pose_landmarker, default_model_path, detect_pose
import posture


def evaluate(paths):
    output = []
    for path, expected in paths:
        frames = video(path, 10)
        if not frames:
            raise ValueError(str(path))
        smoothers = [previous.MetricSmoother(), posture.MetricSmoother()]
        with create_pose_landmarker(str(default_model_path())) as model:
            for t, _, frame in frames:
                result = detect_pose(model, frame, round(t*1000))
                for version, module, smoother in zip(("before", "after"), (previous, posture), smoothers):
                    kwargs = {"timestamp": t}
                    data = module.analyze_landmarks(frame, result, smoother, **kwargs)
                    output.append(dict(clip=path.name, expected=expected, version=version,
                                       time=t, view=data["view_mode"], valid=data["measurement_ok"],
                                       mode=data.get("measurement_mode"), grade=data["fhp_grade"], reason=data.get("measurement_reason"),
                                       angle=data.get("view_angle_deg")))
    with (CACHE / "views.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]))
        writer.writeheader()
        writer.writerows(output)
    summary = []
    for path, expected in paths:
        for version in ("before", "after"):
            rows = [r for r in output if r["clip"] == path.name and r["version"] == version]
            changes = sum(a["grade"] != b["grade"] for a,b in zip(rows,rows[1:]) if a["valid"] and b["valid"])
            summary.append(dict(clip=path.name, expected=expected, version=version, frames=len(rows),
                                views=dict(Counter(r["view"] for r in rows)),
                                switches=sum(a["view"] != b["view"] for a,b in zip(rows,rows[1:])),
                                correct=sum(r["view"] == expected for r in rows),
                                upper=sum(r["mode"] == "upper_body" for r in rows),
                                valid=sum(r["valid"] for r in rows), changes=changes,
                                failures=dict(Counter(r["reason"] or "unspecified" for r in rows if not r["valid"]))))
    (CACHE / "views.json").write_text(json.dumps(summary, indent=2))
    print(summary)


if __name__ == "__main__":
    evaluate([(CACHE / f"hum{i}.mp4", mode) for i,mode in [(7,"front"),(8,"front"),(13,"side"),(76,"side"),(16,"front"),(86,"side"),(21,"side"),(87,"side"),(88,"side"),(101,"side")]
              if (CACHE / f"hum{i}.mp4").exists()])
