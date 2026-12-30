"""FHP candidate features. Never derive training labels from these measurements."""
import math

import numpy as np

from .pose_features import UPPER, world_points

VERSION = "fhp-v1"
WORLD = ("ear_forward_sw", "nose_forward_sw", "ear_height_sw", "neck_pitch_deg",
         "torso_pitch_deg", "neck_relative_deg")
PROFILE = ("nose_shoulder_deg", "eye_shoulder_deg", "ear_shoulder_deg", "ear_nose_deg",
           "nose_height_face", "eye_height_face", "ear_height_face", "ear_forward_face")
PERSONAL = ("depth_delta", "angle_drop_deg")
COLUMNS = WORLD + PROFILE + PERSONAL


def _valid(v):
    return v is not None and np.isfinite(v).all()


def _pitch(forward, up):
    return math.degrees(math.atan2(forward, up)) if up > 1e-6 else None


def spatial(points):
    """World-space input in UPPER order, optionally followed by both hips."""
    out = dict.fromkeys(WORLD)
    if len(points) < 5 or not _valid(points[:2]):
        return out
    left, right, ear_l, ear_r, nose = points[:5]
    axis = left - right
    span = math.hypot(axis[0], axis[2])
    if span < .1:
        return out
    center = (left + right) / 2
    forward = np.array([axis[2], 0., -axis[0]]) / span

    def project(point):
        offset = point - center
        return float(np.dot(offset, forward)) / span, -float(offset[1]) / span

    if _valid(nose):
        out["nose_forward_sw"] = project(nose)[0]
    if _valid(ear_l) and _valid(ear_r):
        x, y = project((ear_l + ear_r) / 2)
        out.update(ear_forward_sw=x, ear_height_sw=y, neck_pitch_deg=_pitch(x, y))
    if len(points) >= 7 and _valid(points[5:7]):
        x, y = project((points[5] + points[6]) / 2)
        out["torso_pitch_deg"] = _pitch(-x, -y)
        if out["neck_pitch_deg"] is not None and out["torso_pitch_deg"] is not None:
            out["neck_relative_deg"] = out["neck_pitch_deg"] - out["torso_pitch_deg"]
    return out


def profile(shoulder, ear, nose, eye):
    """Pixel coordinates before shoulder lifting. Either side may face the camera."""
    out = dict.fromkeys(PROFILE)
    if shoulder is None or ear is None:
        return out
    def vector(p):
        return p[0] - shoulder[0], shoulder[1] - p[1]
    for name, p in (("nose", nose), ("eye", eye), ("ear", ear)):
        if p is not None:
            dx, dy = vector(p)
            if dy > 0:
                out[name + "_shoulder_deg"] = math.degrees(math.atan2(dy, abs(dx)))
    if nose is None or min(vector(ear)[1], vector(nose)[1]) <= 0:
        return out
    ex, ey = vector(ear)
    nx, ny = vector(nose)
    out["ear_nose_deg"] = math.degrees(math.atan2(abs(ex*ny-ey*nx), ex*nx+ey*ny))
    scale = math.dist(nose, ear)
    if scale >= 5 and abs(nx-ex) >= .25*scale:
        out.update(nose_height_face=ny/scale, ear_height_face=ey/scale,
                   ear_forward_face=ex*math.copysign(1, nx-ex)/scale)
        if eye is not None and vector(eye)[1] > 0:
            out["eye_height_face"] = vector(eye)[1]/scale
    return out


def extract(metrics, landmarks, world, indexes, width, height, threshold, baseline, *, audit=False):
    """Read-only feature branch shared by streaming, stills and offline export."""
    if metrics is None:
        return None
    if metrics.fhp_grade is None and not (audit and metrics.measurement_reason in
                                         ("head_down", "head_left", "head_right")):
        return None
    visible = {k for k, p in metrics.points.items() if p.visibility >= threshold}
    values = dict.fromkeys(COLUMNS)
    names = UPPER + ["left_hip", "right_hip"]
    if world and len(world) > max(indexes[n] for n in UPPER):
        if len(world) <= max(indexes[n] for n in names):
            names = UPPER
        coords = world_points(world, indexes, names)
        for i, name in enumerate(names):
            if name not in visible:
                coords[i] = np.nan
        values.update(spatial(coords))
    side = metrics.reference_side if metrics.view_mode in ("side", "oblique") else None
    if side:
        def pixel(name):
            if name not in visible:
                return None
            p = landmarks[indexes[name]]
            return p.x * width, p.y * height
        values.update(profile(pixel(side+"_shoulder"), pixel(side+"_ear"),
                              pixel("nose"), pixel(side+"_eye")))
    if baseline:
        if "z" in baseline and metrics.head_forward_offset_z is not None:
            values["depth_delta"] = baseline["z"] - metrics.head_forward_offset_z
        if "angle" in baseline and metrics.neck_angle_deg is not None:
            values["angle_drop_deg"] = baseline["angle"] - metrics.neck_angle_deg
    return {"version": VERSION, "side": side, "values": {
        k: round(float(v), 6) if v is not None and math.isfinite(v) else None
        for k, v in values.items()}}


def csv_fields(data):
    packet = data.get("fhp_features") or {}
    values = packet.get("values", {})
    return {"fhp_version": VERSION, "fhp_side": packet.get("side"),
            **{"fhp_" + key: values.get(key) for key in COLUMNS}}
