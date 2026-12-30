import math

from experiments.pose_features import axis_angle, head_pose

MESSAGES = {
    "head_down": "고개를 숙이고 있어요. 고개를 들면 자세 측정을 재개합니다.",
    "head_left": "고개를 왼쪽으로 돌렸어요. 몸통과 같은 방향을 바라봐 주세요.",
    "head_right": "고개를 오른쪽으로 돌렸어요. 몸통과 같은 방향을 바라봐 주세요.",
    "no_pose": "카메라 앞에 앉아주세요.",
    "ear": "귀가 보이도록 위치를 조정해주세요.",
    "shoulder": "어깨가 화면 안에 들어오도록 해주세요.",
    "hip": "골반까지 보이도록 카메라를 조금 멀리 두세요.",
    "orientation": "양쪽 어깨가 보이도록 몸의 방향을 맞춰주세요.",
    "geometry": "머리와 몸통이 보이도록 자세를 잠시 유지해주세요.",
}


FRONT_LIMIT = 20.0
SIDE_LIMIT = 60.0
VIEW_MARGIN = 3.0


def estimate_view(world, indexes, points, width, threshold, previous=None):
    """Use torso geometry only, so moving the head cannot rotate the body."""
    left, right = points["left_shoulder"], points["right_shoulder"]
    visible = [p.visibility >= threshold for p in (left, right)]
    if not any(visible):
        return None, 0.0, None
    angle = axis_angle(world, indexes, "shoulder")
    projected = None
    if all(visible):
        # Image-space z uses approximately the same units as normalized x.
        dx, dz = abs(left.x - right.x), abs(left.z - right.z) * width
        if dx + dz > 1:
            projected = math.degrees(math.atan2(dz, dx))
    if angle is None:
        angle = projected
    occluded = False
    if not all(visible):
        far = "right" if visible[0] else "left"
        near = "left" if visible[0] else "right"
        occluded = (points[f"{far}_ear"].visibility < threshold
                    and points[f"{near}_ear"].visibility >= threshold)
    if angle is None:
        return ("side", 0.55, None) if occluded else (None, 0.0, None)
    front = FRONT_LIMIT + (VIEW_MARGIN if previous == "front" else -VIEW_MARGIN if previous == "oblique" else 0)
    side = SIDE_LIMIT + (-VIEW_MARGIN if previous == "side" else VIEW_MARGIN if previous == "oblique" else 0)
    if angle <= front:
        return "front", 1 - angle / (2 * front), angle
    if angle >= side:
        return "side", 0.5 + 0.5 * (angle - side) / (90 - side), angle
    # A near-profile shoulder estimate needs a second cue to count as side.
    if angle >= side - 10:
        hips_visible = all(points[f"{s}_hip"].visibility >= threshold for s in ("left", "right"))
        hip = axis_angle(world, indexes, "hip") if hips_visible else None
        if occluded or (projected is not None and projected >= 65) or (hip is not None and hip >= 60):
            return "side", 0.5, angle
    confidence = 0.5 + min(angle - front, side - angle) / (side - front)
    return "oblique", confidence, angle


class Tracking:
    def __init__(self):
        self.uncertain_since = None
        self.head = "unknown"
        self.view = self.pending = None
        self.count = 0
        self.clear_grade()

    def clear_grade(self):
        self.grade = self.candidate = self.key = None

    def direction(self, candidate, now=0.0):
        if candidate is None:
            if self.uncertain_since is None:
                self.uncertain_since = now
            elif now - self.uncertain_since >= 1.0:
                self.view = None
        else:
            self.uncertain_since = None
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
