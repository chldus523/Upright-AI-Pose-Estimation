"""Shared world-space features for live inference, training and dataset export."""
import math

import numpy as np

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



def axis_angle(world, indexes, joint):
    ids = [indexes[f"{side}_{joint}"] for side in ("left", "right")]
    if not world or len(world) <= max(ids):
        return None
    left, right = (world[i] for i in ids)
    try:
        dx, dz = abs(left.x - right.x), abs(left.z - right.z)
    except (AttributeError, TypeError):
        return None
    if not math.isfinite(dx + dz) or math.hypot(dx, dz) < (0.1 if joint == "shoulder" else 0.05):
        return None
    return math.degrees(math.atan2(dz, dx))


def head_pose(world, indexes, visible, previous="unknown"):
    """Estimate downward pitch and wearer-relative yaw in MediaPipe world space."""
    unknown = ("unknown", None, None)
    if not world or len(world) <= max(indexes[n] for n in UPPER):
        return unknown
    if "nose" not in visible or not {"left_ear", "right_ear"}.intersection(visible):
        return unknown
    try:
        sl, sr, left, right, nose = world_points(world, indexes, UPPER)
        if not np.isfinite([sl, sr, left, right, nose]).all():
            return unknown
    except (TypeError, ValueError, OverflowError):
        return unknown
    dx, _, dz = left - right
    sx, _, sz = sl - sr
    nx, ny, nz = nose - (left + right) / 2
    if math.hypot(dx, dz) < .04 or math.hypot(sx, sz) < .1 or math.hypot(nx, ny, nz) < .03:
        return unknown
    pitch = math.degrees(math.atan2(ny, math.hypot(nx, nz)))
    yaw = math.degrees(math.atan2(sx*dz - sz*dx, sx*dx + sz*dz))
    if abs(yaw) > 110:
        return unknown
    # Hysteresis prevents repeated resets near an entry threshold.
    turn = "left" if yaw > 0 else "right"
    if abs(yaw) >= (23 if previous == turn else 32):
        state = turn
    elif pitch >= (18 if previous == "down" else 26):
        state = "down"
    else:
        state = "neutral"
    return state, round(pitch, 2), round(yaw, 2)


UPPER = ["left_shoulder", "right_shoulder", "left_ear", "right_ear", "nose"]
UPPER_FEATURES = [joint + "_" + axis for joint in UPPER for axis in "xyz"]


def world_points(world, indexes, joints):
    return np.array([[getattr(world[indexes[name]], axis, None) for axis in "xyz"]
                     for name in joints], dtype=float)


def upper_features(points):
    """Center on shoulder midpoint, preserving yaw. No hips or pixel coordinates."""
    points = np.asarray(points, dtype=float)
    if points.shape[-2:] != (5, 3) or not np.isfinite(points).all():
        raise ValueError("Expected five finite XYZ landmarks")
    center = points[..., :2, :].mean(axis=-2, keepdims=True)
    width = np.linalg.norm(points[..., 0, :] - points[..., 1, :], axis=-1)
    if np.any(width < 0.1):
        raise ValueError("Degenerate shoulders")
    return ((points - center) / width[..., None, None]).reshape(points.shape[:-2] + (15,))
