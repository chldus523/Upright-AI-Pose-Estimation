import math

MESSAGES = {
    "head_down": "고개를 숙이고 있어요. 고개를 들면 자세 측정을 재개합니다.",
    "head_left": "고개를 왼쪽으로 돌렸어요. 몸통과 같은 방향을 바라봐 주세요.",
    "head_right": "고개를 오른쪽으로 돌렸어요. 몸통과 같은 방향을 바라봐 주세요.",
    "no_pose": "카메라 앞에 앉아주세요.",
    "ear": "귀가 보이도록 위치를 조정해주세요.",
    "shoulder": "어깨가 화면 안에 들어오도록 해주세요.",
    "hip": "골반까지 보이도록 카메라를 조금 멀리 두세요.",
    "orientation": "정면이나 측면을 향해주세요.",
    "geometry": "머리와 몸통이 보이도록 자세를 잠시 유지해주세요.",
}


def shoulder_angle(world, indexes):
    ids = [indexes[k] for k in ("left_shoulder", "right_shoulder")]
    if not world or len(world) <= max(ids):
        return None
    left, right = (world[i] for i in ids)
    try:
        dx, dz = abs(left.x - right.x), abs(left.z - right.z)
    except (AttributeError, TypeError):
        return None
    if not math.isfinite(dx + dz) or dx + dz < 1e-6:
        return None
    return math.degrees(math.atan2(dz, dx))


class Tracking:
    def __init__(self):
        self.head = "unknown"
        self.view = self.pending = None
        self.count = 0
        self.clear_grade()

    def clear_grade(self):
        self.grade = self.candidate = self.key = None

    def direction(self, candidate):
        if candidate is None or candidate == self.view:
            self.pending, self.count = None, 0
        elif self.view is None:
            self.view = candidate
        else:
            self.count = self.count + 1 if candidate == self.pending else 1
            self.pending = candidate
            if self.count >= 5:
                self.view, self.pending, self.count = candidate, None, 0
        return self.view

    def stabilize(self, grade, key, now):
        if key != self.key or self.grade is None:
            self.key, self.grade, self.candidate = key, grade, None
        if grade == self.grade:
            self.candidate = None
        elif grade != self.candidate:
            self.candidate, self.since = grade, now
        elif now - self.since >= (1 if grade > self.grade else 1.5):
            self.grade, self.candidate = grade, None
        return self.grade


def head_pose(world, indexes, visible, previous="unknown"):
    """Estimate downward pitch and wearer-relative yaw in MediaPipe world space."""
    names = ("left_ear", "right_ear", "nose", "left_shoulder", "right_shoulder")
    unknown = ("unknown", None, None)
    if not world or len(world) <= max(indexes[n] for n in names):
        return unknown
    if "nose" not in visible or not any(n in visible for n in names[:2]):
        return unknown
    left, right, nose, sl, sr = (world[indexes[n]] for n in names)
    try:
        if not all(math.isfinite(v) for p in (left, right, nose, sl, sr) for v in (p.x, p.y, p.z)):
            return unknown
    except (AttributeError, TypeError):
        return unknown
    dx, dz = left.x - right.x, left.z - right.z
    sx, sz = sl.x - sr.x, sl.z - sr.z
    nx = nose.x - (left.x + right.x) / 2
    ny = nose.y - (left.y + right.y) / 2
    nz = nose.z - (left.z + right.z) / 2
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
