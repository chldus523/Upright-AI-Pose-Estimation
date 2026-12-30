"""Compare forward-lean evidence on MultiPosture, conditional on a neck cue."""
from time import perf_counter
import numpy as np
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.metrics import precision_recall_fscore_support
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from scipy.special import softmax
from train_trunk import dataset, LABELS, save


def evaluate():
    x, y, groups = dataset()
    target = LABELS.index("TLF")
    results = {}
    for method in ("rules", "linear"):
        predictions = np.zeros(len(y), dtype=bool)
        elapsed = 0
        for train, test in LeaveOneGroupOut().split(x, y, groups):
            if method == "rules":
                continue
            scale = StandardScaler().fit(x[train])
            model = LogisticRegression(solver="saga", random_state=42, max_iter=3000)
            model.fit(scale.transform(x[train]), y[train])
            weights = model.coef_ / scale.scale_
            bias = model.intercept_ - np.einsum("ij,j->i", weights, scale.mean_)
            start = perf_counter()
            for i in test:
                p = softmax(np.einsum("ij,j->i", weights, x[i]) + bias)
                predictions[i] = p[target] >= .90 and abs(x[i,4]) < .707
            elapsed += perf_counter() - start
        precision, recall, f1, _ = precision_recall_fscore_support(
            y == target, predictions, average="binary", zero_division=0)
        results[method] = dict(precision=float(precision) if predictions.any() else None,
                               recall=float(recall), f1=float(f1), extra_ms=1000*elapsed/len(y))
    save("fusion.json", results)


if __name__ == "__main__":
    evaluate()
