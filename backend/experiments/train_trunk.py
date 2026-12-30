"""Train the lightweight linear trunk classifier on MultiPosture v1."""
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

if __package__:
    from .multiposture import load_rows
    from .trunk import FEATURES, JOINTS, LABELS, features
else:
    from multiposture import load_rows
    from trunk import FEATURES, JOINTS, LABELS, features

HERE = Path(__file__).resolve().parent


def dataset():
    rows, points = load_rows(JOINTS)
    return (features(points), np.array([LABELS.index(r["upperbody_label"]) for r in rows]),
            np.array([int(r["subject"]) for r in rows]))


def save(name, data):
    (HERE / name).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def main():
    x, y, groups = dataset()
    model = make_pipeline(StandardScaler(), LogisticRegression(
        solver="saga", random_state=42, max_iter=3000))
    predicted = np.full_like(y, -1)
    people = {}
    for train, test in LeaveOneGroupOut().split(x, y, groups):
        model.fit(x[train], y[train])
        predicted[test] = model.predict(x[test])
        people[int(groups[test[0]])] = accuracy_score(y[test], predicted[test])
    assert (predicted >= 0).all()
    report = classification_report(y, predicted, target_names=LABELS,
                                   output_dict=True, zero_division=0)
    save("evaluation.json", {"logistic": dict(
        report=report, subject_accuracy=people,
        confusion=confusion_matrix(y, predicted).tolist())})
    print("logistic", report["accuracy"], report["macro avg"]["f1-score"],
          min(people.values()), np.mean(list(people.values())), flush=True)

    logistic = model.fit(x, y)
    scaler, clf = logistic.steps[0][1], logistic.steps[1][1]
    weights = clf.coef_ / scaler.scale_
    bias = clf.intercept_ - np.einsum("ij,j->i", weights, scaler.mean_)
    scores = np.einsum("ij,kj->ik", x, weights) + bias
    assert np.array_equal(scores.argmax(1), logistic.predict(x))
    save("trunk_linear.json", dict(labels=LABELS, features=FEATURES, weights=weights.tolist(), bias=bias.tolist()))


if __name__ == "__main__":
    main()
