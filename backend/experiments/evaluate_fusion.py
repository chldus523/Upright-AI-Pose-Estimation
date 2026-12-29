"""Compare forward-lean evidence on MultiPosture, conditional on a neck cue."""
from time import perf_counter
import numpy as np
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.metrics import precision_recall_fscore_support
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from scipy.special import softmax
from xgboost import XGBClassifier
from train_trunk import dataset, LABELS, save


def evaluate():
    x, y, groups = dataset()
    target = LABELS.index("TLF")
    results = {}
    for method in ("rules", "linear", "xgb"):
        predictions = np.zeros(len(y), dtype=bool)
        elapsed = 0
        for train, test in LeaveOneGroupOut().split(x, y, groups):
            if method == "linear":
                scale = StandardScaler().fit(x[train])
                model = LogisticRegression(solver="saga", random_state=42, max_iter=3000)
                model.fit(scale.transform(x[train]), y[train])
                weights = model.coef_ / scale.scale_
                bias = model.intercept_ - np.einsum("ij,j->i", weights, scale.mean_)
            elif method == "xgb":
                model = XGBClassifier(n_estimators=60, max_depth=3, learning_rate=.1,
                                      random_state=42, n_jobs=2, tree_method="hist")
                model.fit(x[train], y[train])
                booster = model.get_booster()
            start = perf_counter()
            for i in test:
                # Rule-only keeps the original neck cue. No trunk override.
                if method == "rules":
                    continue
                if method == "linear":
                    p = softmax(np.einsum("ij,j->i", weights, x[i]) + bias)
                else:
                    p = booster.inplace_predict(x[i:i+1])[0]
                predictions[i] = p[target] >= .90 and abs(x[i,4]) < .707
            elapsed += perf_counter() - start
        precision, recall, f1, _ = precision_recall_fscore_support(
            y == target, predictions, average="binary", zero_division=0)
        results[method] = dict(precision=float(precision) if predictions.any() else None,
                               recall=float(recall), f1=float(f1), extra_ms=1000*elapsed/len(y))
    save("fusion.json", results)


if __name__ == "__main__":
    evaluate()
