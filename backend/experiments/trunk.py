"""Lightweight inference on hip-centred MediaPipe world coordinates."""
import json
import logging
from functools import lru_cache
from pathlib import Path

import numpy as np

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



@lru_cache(maxsize=1)
def load_linear():
    try:
        model = json.loads(Path(__file__).with_name("trunk_linear.json").read_text())
        if model["features"] != FEATURES or model["labels"] != LABELS:
            raise ValueError("unexpected feature order")
        weights = np.asarray(model["weights"], dtype=float)
        bias = np.asarray(model["bias"], dtype=float)
        if (weights.shape != (len(LABELS), len(FEATURES)) or bias.shape != (len(LABELS),)
                or not np.isfinite(weights).all() or not np.isfinite(bias).all()):
            raise ValueError("invalid coefficients")
        return weights, bias
    except (OSError, KeyError, TypeError, ValueError, OverflowError) as error:
        logging.getLogger(__name__).warning("Trunk classifier disabled: %s", error)
        return None


def classify_trunk(world, indexes):
    if not world or len(world) <= max(indexes[j] for j in JOINTS):
        return None
    model = load_linear()
    if model is None:
        return None
    try:
        points = np.array([[getattr(world[indexes[j]], axis, None) for axis in "xyz"]
                           for j in JOINTS], dtype=float)
        # Avoid side-on poses, even when the visibility heuristic chose front.
        shoulders = points[0] - points[1]
        if abs(shoulders[0]) <= abs(shoulders[2]):
            return None
        x = features(points)
    except (TypeError, ValueError, OverflowError):
        return None
    weights, bias = model
    logits = np.einsum("ij,j->i", weights, x) + bias
    probabilities = np.exp(logits - logits.max())
    probabilities /= probabilities.sum()
    winner = int(probabilities.argmax())
    return LABELS[winner], float(probabilities[winner])
