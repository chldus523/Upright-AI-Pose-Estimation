"""Train on MultiPosture v1, evaluate by held-out participant, export portable models."""
import csv
import hashlib
import json
from pathlib import Path
from urllib.request import urlretrieve

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / ".cache/ml"
URL = "https://zenodo.org/api/records/14230872/files/data.csv/content"
LABELS = ["TLB", "TLF", "TLL", "TLR", "TUP"]
JOINTS = ["left_shoulder", "right_shoulder", "left_hip", "right_hip"]
FEATURES = ["torso_x", "torso_y", "torso_z", "shoulder_y", "shoulder_z", "hip_y", "hip_z"]


def features(points):
    left, right, hip_l, hip_r = np.moveaxis(points, -2, 0)
    trunk = (left + right - hip_l - hip_r) / 2
    shoulder, hip = left - right, hip_l - hip_r
    scale = np.linalg.norm(shoulder, axis=-1, keepdims=True)
    if not np.isfinite(points).all() or np.any(scale < 1e-6):
        raise ValueError("Invalid pose")
    return np.concatenate([trunk, shoulder[..., 1:], hip[..., 1:]], axis=-1) / scale


def dataset():
    CACHE.mkdir(exist_ok=True, parents=True)
    path = CACHE / "data.csv"
    if not path.exists():
        urlretrieve(URL, path)
    if hashlib.md5(path.read_bytes()).hexdigest() != "7efbc94d653acf32eefecec3ff26d6c6":
        raise ValueError("Unexpected MultiPosture v1 file")
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    points = np.array([[[float(r[j+"_"+axis]) for axis in "xyz"] for j in JOINTS] for r in rows])
    return (features(points), np.array([LABELS.index(r["upperbody_label"]) for r in rows]),
            np.array([int(r["subject"]) for r in rows]))


def save(name, data):
    (HERE / name).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def linear_predict(model, x):
    scaler, clf = model[0], model[1]
    scores = np.einsum("ij,kj->ik", scaler.transform(x), clf.coef_) + clf.intercept_
    assert np.isfinite(scores).all()
    return scores.argmax(1)


def main():
    x, y, groups = dataset()
    models = {
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(solver="saga", random_state=42, max_iter=3000)),
        "forest": RandomForestClassifier(n_estimators=80, max_depth=7, min_samples_leaf=5,
                                         random_state=42, n_jobs=2),
        "xgboost": XGBClassifier(n_estimators=60, max_depth=3, learning_rate=0.1,
                                 random_state=42, n_jobs=2, tree_method="hist"),
    }
    scores = {}
    for name, model in models.items():
        predicted = np.full_like(y, -1)
        people = {}
        for train, test in LeaveOneGroupOut().split(x, y, groups):
            model.fit(x[train], y[train])
            if name == "logistic":
                predicted[test] = linear_predict(model, x[test])
            else:
                predicted[test] = model.predict(x[test])
            people[int(groups[test[0]])] = accuracy_score(y[test], predicted[test])
        assert (predicted >= 0).all()
        report = classification_report(y, predicted, target_names=LABELS, output_dict=True, zero_division=0)
        scores[name] = dict(report=report, subject_accuracy=people,
                            confusion=confusion_matrix(y, predicted).tolist())
        print(name, report["accuracy"], report["macro avg"]["f1-score"],
              min(people.values()), np.mean(list(people.values())), flush=True)
    save("evaluation.json", scores)
    logistic = models["logistic"].fit(x, y)
    scaler, clf = logistic.steps[0][1], logistic.steps[1][1]
    weights = clf.coef_ / scaler.scale_
    bias = clf.intercept_ - np.einsum("ij,j->i", weights, scaler.mean_)
    assert np.array_equal((np.einsum("ij,kj->ik", x, weights) + bias).argmax(1), linear_predict(logistic, x))
    save("trunk_linear.json", dict(labels=LABELS, features=FEATURES, weights=weights.tolist(), bias=bias.tolist()))
    booster = models["xgboost"].fit(x, y)
    booster.save_model(HERE / "trunk_xgb.ubj")
    restored = XGBClassifier()
    restored.load_model(HERE / "trunk_xgb.ubj")
    assert np.array_equal(restored.predict(x), booster.predict(x))


if __name__ == "__main__":
    main()
