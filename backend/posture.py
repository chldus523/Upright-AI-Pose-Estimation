import math
import os
import threading
import time
from tracking import Tracking, MESSAGES, estimate_view, head_pose, FRONT_LIMIT, SIDE_LIMIT
from dataclasses import dataclass
from collections import deque
from functools import lru_cache
from typing import Deque, Dict, Iterable, Optional, Tuple

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_ROOT / ".cache" / "matplotlib"))

from experiments.trunk import classify_trunk
from experiments.fhp import extract as extract_fhp
from angle import distance, line_tilt_degrees
from mediapipe.tasks.python import vision

from mediapipe_util import (
    POSE_LANDMARKS,
    VISIBILITY_THRESHOLD,
    create_pose_landmarker,
    default_model_path,
    detect_pose_image,
)


SHOULDER_Y_LIFT_RATIO = 0.06
SHOULDER_Y_LIFT_MIN_PX = 4

# CVA (Craniovertebral Angle) thresholds — pixel-space proxy, adapted from Yip et al. 2008
# Grade 0 Normal ≥ NECK_GRADE0_DEG, Grade 1 Mild, Grade 2 Moderate, Grade 3 Severe
NECK_GRADE0_DEG = 55.0          # Normal ceiling; above → 100 score
NECK_NORMAL_THRESHOLD = 48.0    # Grade 0→1 boundary (Yip: ~49°)
NECK_WARNING_THRESHOLD = 38.0   # Grade 1→2 boundary (Yip: ~44°, adjusted for proxy)

# Side-view head-forward ratio (ear-shoulder horizontal / torso height)
# Normalized to torso height per Dunk et al. 2004 methodology
SHF_GRADE0_RATIO = 0.08   # Normal
SHF_GRADE1_RATIO = 0.14   # Mild
SHF_GRADE2_RATIO = 0.22   # Moderate
SHF_GRADE3_RATIO = 0.30   # Severe

# Z-depth thresholds (MediaPipe normalized depth, negative = head forward)
HEAD_FORWARD_Z_WARNING_THRESHOLD = -0.02   # Grade 1 onset
HEAD_FORWARD_Z_BAD_THRESHOLD = -0.05       # Grade 2 onset
HEAD_FORWARD_Z_SEVERE_THRESHOLD = -0.08    # Grade 3 onset (new)

# Front-view lateral ear-shoulder forward ratio thresholds
FORWARD_RATIO_WARNING_THRESHOLD = 0.05    # Grade 1
FORWARD_RATIO_BAD_THRESHOLD = 0.10        # Grade 2
FORWARD_RATIO_SEVERE_THRESHOLD = 0.14     # Grade 3 (new)

SHOULDER_NORMAL_THRESHOLD = 4.0
SHOULDER_WARNING_THRESHOLD = 7.0
TRUNK_NORMAL_THRESHOLD = 5.5
TRUNK_WARNING_THRESHOLD = 10.0
TRACKING_SCORE_STEP = 8
TRACKING_SCORE_FHP_BONUS = 12
TOTAL_SCORE_WEIGHTS = {"neck": 0.4, "shoulder": 0.3, "trunk": 0.3}
SMOOTHING_ALPHA = 0.55
ROLLING_WINDOW_SIZE = 5
_IMAGE_LANDMARKER_LOCK = threading.Lock()

_FHP_GRADE_STATUS = ("Good", "Warning", "Needs Correction", "Needs Correction")


@dataclass(frozen=True, slots=True)
class Point:
    x: int
    y: int
    z: float
    visibility: float


@dataclass(frozen=True, slots=True)
class PostureMetrics:
    view_mode: str
    mode_source: str
    mode_confidence: float
    points: Dict[str, Point]
    reference_side: Optional[str]
    face_center: Optional[Point]
    chest_center: Optional[Point]
    hip_center: Optional[Point]
    neck_angle_deg: Optional[float]
    cva_proxy_deg: Optional[float]
    shoulder_tilt_deg: float
    upper_body_tilt_deg: Optional[float]
    asymmetry_deg: float
    asymmetry_detected: bool
    arm_balance_deg: float
    ear_shoulder_distance_px: Optional[float]
    ear_shoulder_ratio: Optional[float]
    head_forward_offset_z: Optional[float]
    forward_ratio: Optional[float]
    side_head_forward_ratio: Optional[float]
    neck_score: Optional[int]
    shoulder_score: Optional[int]
    trunk_score: Optional[int]
    tracking_score: int
    fhp_grade: Optional[int]
    turtle_neck_score: Optional[int]
    turtle_neck: Optional[bool]
    total_score: Optional[int]
    classification: str
    feedback_message: str
    visibility_ok: bool
    forward_head_measurement_ok: bool
    shoulder_measurement_ok: bool
    correction_target: Optional[str]
    trunk_prediction: Optional[Tuple[str, float]] = None
    trunk_first: bool = False
    view_angle_deg: Optional[float] = None
    measurement_reason: Optional[str] = None
    head_direction: str = "unknown"
    head_pitch_deg: Optional[float] = None
    head_yaw_deg: Optional[float] = None


class MetricSmoother:
    def __init__(self, alpha: float = SMOOTHING_ALPHA, window_size: int = ROLLING_WINDOW_SIZE):
        self.alpha = alpha
        self.window_size = window_size
        self._lock = threading.Lock()
        self._ema: Dict[str, Optional[float]] = {}
        self._windows: Dict[str, Deque[float]] = {}
        self._view = None
        self.tracking = Tracking()
        self.last_timestamp = None

    def smooth(self, key: str, value: Optional[float]) -> Optional[float]:
        with self._lock:
            return self._smooth(key, value)

    def smooth_frame(
        self,
        measurements: Iterable[Tuple[str, Optional[float]]],
        *,
        view=None,
    ) -> Tuple[Optional[float], ...]:
        with self._lock:
            if view != self._view:
                self._ema.clear()
                self._windows.clear()
                self._view = view
            return tuple(self._smooth(key, value) for key, value in measurements)

    def _smooth(self, key: str, value: Optional[float]) -> Optional[float]:
        previous = self._ema.get(key)
        if value is None:
            self._ema.pop(key, None)
            self._windows.pop(key, None)
            return None

        ema_value = value if previous is None else (self.alpha * value) + ((1.0 - self.alpha) * previous)
        self._ema[key] = ema_value
        window = self._windows.get(key)
        if window is None:
            window = self._windows[key] = deque(maxlen=self.window_size)
        window.append(ema_value)
        return sum(window) / len(window)

    def reset(self, keep_direction=False) -> None:
        with self._lock:
            self._ema.clear()
            self._windows.clear()
            self._view = None
            if keep_direction:
                self.tracking.clear_grade()
            else:
                self.tracking = Tracking()
                self.last_timestamp = None


_METRIC_SMOOTHER = MetricSmoother()


def to_point(landmark, width: int, height: int) -> Point:
    coords = [getattr(landmark, key, None) for key in ("x", "y", "z")]
    if any(value is None or not math.isfinite(value) for value in coords):
        return Point(x=0, y=0, z=0.0, visibility=0.0)
    x, y, z = coords
    visibility = getattr(landmark, "visibility", None) or 0.0
    presence = getattr(landmark, "presence", None)
    if presence is not None and not (VISIBILITY_THRESHOLD <= presence <= 1):
        visibility = 0.0
    if not (0 <= visibility <= 1 and 0 <= x <= 1 and 0 <= y <= 1):
        visibility = 0.0
    return Point(x=int(x * width), y=int(y * height), z=float(z), visibility=visibility)


def penalty_from_thresholds(value: float, thresholds, penalties) -> int:
    for index, threshold in enumerate(thresholds):
        if value < threshold:
            return penalties[index]
    return penalties[-1]


def penalty_to_score(penalty: int, max_penalty: int) -> int:
    if max_penalty <= 0:
        return 100
    return max(0, int(round(100 * (1 - penalty / max_penalty))))


def weighted_score(score_items) -> int:
    weighted_sum = 0.0
    total_weight = 0.0
    for score, weight in score_items:
        if score is None:
            continue
        weighted_sum += score * weight
        total_weight += weight
    if total_weight == 0:
        return 0
    return int(round(weighted_sum / total_weight))


def midpoint(a: Point, b: Point) -> Point:
    return Point(
        x=int((a.x + b.x) / 2),
        y=int((a.y + b.y) / 2),
        z=(a.z + b.z) / 2.0,
        visibility=min(a.visibility, b.visibility),
    )


def weighted_midpoint(a: Point, b: Point, ratio_from_a: float) -> Point:
    ratio = min(max(ratio_from_a, 0.0), 1.0)
    return Point(
        x=int(a.x + (b.x - a.x) * ratio),
        y=int(a.y + (b.y - a.y) * ratio),
        z=a.z + (b.z - a.z) * ratio,
        visibility=min(a.visibility, b.visibility),
    )


def adjust_shoulder_points(points: Dict[str, Point]) -> Dict[str, Point]:
    adjusted_points = dict(points)
    for side in ("left", "right"):
        shoulder_name = f"{side}_shoulder"
        hip_name = f"{side}_hip"
        shoulder = adjusted_points[shoulder_name]
        hip = adjusted_points[hip_name]
        if hip.y <= shoulder.y or hip.visibility < VISIBILITY_THRESHOLD:
            continue
        torso_height = hip.y - shoulder.y
        lift_px = max(SHOULDER_Y_LIFT_MIN_PX, int(round(torso_height * SHOULDER_Y_LIFT_RATIO)))
        adjusted_points[shoulder_name] = Point(
            x=shoulder.x,
            y=max(0, shoulder.y - lift_px),
            z=shoulder.z,
            visibility=shoulder.visibility,
        )
    return adjusted_points


def average_points(points: Iterable[Point]) -> Optional[Point]:
    point_list = list(points)
    if not point_list:
        return None
    return Point(
        x=int(sum(point.x for point in point_list) / len(point_list)),
        y=int(sum(point.y for point in point_list) / len(point_list)),
        z=sum(point.z for point in point_list) / len(point_list),
        visibility=min(point.visibility for point in point_list),
    )


def vertical_deviation_degrees(start: Point, end: Point) -> Optional[float]:
    dx = end.x - start.x
    dy = end.y - start.y
    if dx == 0 and dy == 0:
        return None
    return math.degrees(math.atan2(abs(dx), max(abs(dy), 1e-6)))


def horizontal_angle_degrees(start: Point, end: Point) -> Optional[float]:
    dx = abs(end.x - start.x)
    dy = start.y - end.y
    if dy <= 0:
        return None
    return math.degrees(math.atan2(dy, max(dx, 1e-6)))


def pick_reference_side(points: Dict[str, Point]) -> Optional[str]:
    candidates = {}
    for side in ("left", "right"):
        joints = [points[f"{side}_{name}"] for name in ("ear", "shoulder", "hip")]
        confidence = [joint.visibility for joint in joints]
        if min(confidence) >= VISIBILITY_THRESHOLD and joints[0].y < joints[1].y < joints[2].y:
            candidates[side] = (min(confidence), sum(confidence))
    return max(candidates, key=candidates.get, default=None)


def safe_ratio(numerator: float, denominator: float) -> float:
    return numerator / max(denominator, 1e-6)


def symmetric_angle(value: Optional[float]) -> Optional[float]:
    if value is None:
        return None
    angle = abs(float(value))
    return min(angle, abs(180.0 - angle))


def classify_metric(value: Optional[float], normal_threshold: float, warning_threshold: float, higher_is_better: bool) -> str:
    if value is None:
        return "Warning"
    if higher_is_better:
        if value > normal_threshold:
            return "Good"
        if value >= warning_threshold:
            return "Warning"
        return "Needs Correction"
    if value < normal_threshold:
        return "Good"
    if value <= warning_threshold:
        return "Warning"
    return "Needs Correction"


def clamp_score(value: float) -> int:
    return int(round(max(0.0, min(100.0, value))))


def soften_penalty(score: int, strength: float) -> int:
    return clamp_score(100.0 - ((100.0 - score) * strength))


def rebalance_high_end_score(score: int) -> int:
    normalized = clamp_score(score)
    if normalized <= 50:
        return normalized
    progress = (normalized - 50.0) / 50.0
    boosted = 50.0 + (50.0 * math.pow(progress, 0.38))
    return clamp_score(boosted)


def score_cva(value: Optional[float]) -> int:
    if value is None:
        return 70
    if value >= 55.0:
        return 100
    if value >= NECK_NORMAL_THRESHOLD:
        span = max(55.0 - NECK_NORMAL_THRESHOLD, 1e-6)
        return clamp_score(84.0 + ((value - NECK_NORMAL_THRESHOLD) / span) * 16.0)
    if value >= NECK_WARNING_THRESHOLD:
        span = max(NECK_NORMAL_THRESHOLD - NECK_WARNING_THRESHOLD, 1e-6)
        return clamp_score(58.0 + ((value - NECK_WARNING_THRESHOLD) / span) * 26.0)
    return clamp_score(54.0 - ((NECK_WARNING_THRESHOLD - value) * 2.4))


def score_cva_smooth(value: Optional[float]) -> int:
    """Smooth 4-zone CVA score. Zones align with Yip 2008 grade boundaries."""
    if value is None:
        return 70
    if value >= NECK_GRADE0_DEG:
        return clamp_score(94.0 + min((value - NECK_GRADE0_DEG) / 15.0, 1.0) * 6.0)
    if value >= NECK_NORMAL_THRESHOLD:
        span = NECK_GRADE0_DEG - NECK_NORMAL_THRESHOLD
        return clamp_score(80.0 + (value - NECK_NORMAL_THRESHOLD) / span * 14.0)
    if value >= NECK_WARNING_THRESHOLD:
        span = NECK_NORMAL_THRESHOLD - NECK_WARNING_THRESHOLD
        return clamp_score(52.0 + (value - NECK_WARNING_THRESHOLD) / span * 28.0)
    return clamp_score(52.0 - (NECK_WARNING_THRESHOLD - value) * 1.8)


def score_head_forward_z_smooth(value: Optional[float]) -> int:
    """Smooth z-depth score with 4-grade intermediate points (no step penalties)."""
    if value is None:
        return 85
    if value >= 0.0:
        return 100
    if value >= -0.015:
        return clamp_score(100.0 - (abs(value) / 0.015) * 10.0)
    if value >= HEAD_FORWARD_Z_WARNING_THRESHOLD:
        return clamp_score(90.0 - ((abs(value) - 0.015) / 0.005) * 10.0)
    if value >= HEAD_FORWARD_Z_BAD_THRESHOLD:
        span = abs(HEAD_FORWARD_Z_BAD_THRESHOLD - HEAD_FORWARD_Z_WARNING_THRESHOLD)
        return clamp_score(80.0 - ((abs(value) - abs(HEAD_FORWARD_Z_WARNING_THRESHOLD)) / span) * 30.0)
    if value >= HEAD_FORWARD_Z_SEVERE_THRESHOLD:
        span = abs(HEAD_FORWARD_Z_SEVERE_THRESHOLD - HEAD_FORWARD_Z_BAD_THRESHOLD)
        return clamp_score(50.0 - ((abs(value) - abs(HEAD_FORWARD_Z_BAD_THRESHOLD)) / span) * 32.0)
    return clamp_score(18.0 - (abs(value) - abs(HEAD_FORWARD_Z_SEVERE_THRESHOLD)) * 150.0)


def score_forward_ratio_smooth(value: Optional[float]) -> int:
    """Smooth front-view forward ratio score with 4-grade zones."""
    if value is None:
        return 85
    r = abs(value)
    if r < 0.03:
        return clamp_score(100.0 - (r / 0.03) * 4.0)
    if r < FORWARD_RATIO_WARNING_THRESHOLD:
        return clamp_score(96.0 - ((r - 0.03) / (FORWARD_RATIO_WARNING_THRESHOLD - 0.03)) * 12.0)
    if r < FORWARD_RATIO_BAD_THRESHOLD:
        span = FORWARD_RATIO_BAD_THRESHOLD - FORWARD_RATIO_WARNING_THRESHOLD
        return clamp_score(84.0 - ((r - FORWARD_RATIO_WARNING_THRESHOLD) / span) * 30.0)
    if r < FORWARD_RATIO_SEVERE_THRESHOLD:
        span = FORWARD_RATIO_SEVERE_THRESHOLD - FORWARD_RATIO_BAD_THRESHOLD
        return clamp_score(54.0 - ((r - FORWARD_RATIO_BAD_THRESHOLD) / span) * 29.0)
    return clamp_score(25.0 - (r - FORWARD_RATIO_SEVERE_THRESHOLD) * 110.0)


def score_shf_smooth(value: Optional[float]) -> int:
    """Side-view head-forward ratio score (Dunk 2004 normalized geometry)."""
    if value is None:
        return 85
    if value < SHF_GRADE0_RATIO:
        return clamp_score(100.0 - (value / SHF_GRADE0_RATIO) * 10.0)
    if value < SHF_GRADE1_RATIO:
        span = SHF_GRADE1_RATIO - SHF_GRADE0_RATIO
        return clamp_score(90.0 - ((value - SHF_GRADE0_RATIO) / span) * 20.0)
    if value < SHF_GRADE2_RATIO:
        span = SHF_GRADE2_RATIO - SHF_GRADE1_RATIO
        return clamp_score(70.0 - ((value - SHF_GRADE1_RATIO) / span) * 28.0)
    if value < SHF_GRADE3_RATIO:
        span = SHF_GRADE3_RATIO - SHF_GRADE2_RATIO
        return clamp_score(42.0 - ((value - SHF_GRADE2_RATIO) / span) * 24.0)
    return clamp_score(18.0 - (value - SHF_GRADE3_RATIO) * 50.0)


def compute_fhp_grade_side(cva_deg: Optional[float], shf_ratio: Optional[float]) -> Optional[int]:
    """
    FHP grade 0-3 for side view.
    Takes the worse of CVA grade and SHF ratio grade.
    Grade 0 Normal, 1 Mild, 2 Moderate, 3 Severe — per Yip 2008 CVA adapted.
    """
    if cva_deg is None and shf_ratio is None:
        return None
    if any(v is not None and not math.isfinite(v) for v in (cva_deg, shf_ratio)):
        return None
    cva_grade = 0
    if cva_deg is not None:
        if cva_deg < NECK_WARNING_THRESHOLD:
            cva_grade = 3
        elif cva_deg < NECK_NORMAL_THRESHOLD:
            cva_grade = 2
        elif cva_deg < NECK_GRADE0_DEG:
            cva_grade = 1
    shf_grade = 0
    if shf_ratio is not None:
        if shf_ratio > SHF_GRADE3_RATIO:
            shf_grade = 3
        elif shf_ratio > SHF_GRADE2_RATIO:
            shf_grade = 2
        elif shf_ratio > SHF_GRADE1_RATIO:
            shf_grade = 1
    return max(cva_grade, shf_grade)


def compute_fhp_grade_front(head_forward_z: Optional[float], forward_ratio=None) -> Optional[int]:
    """The legacy second argument measures lateral displacement, not depth."""
    if head_forward_z is None or not math.isfinite(head_forward_z):
        return None
    if head_forward_z < HEAD_FORWARD_Z_SEVERE_THRESHOLD:
        return 3
    if head_forward_z < HEAD_FORWARD_Z_BAD_THRESHOLD:
        return 2
    if head_forward_z < HEAD_FORWARD_Z_WARNING_THRESHOLD:
        return 1
    return 0


def score_inverse_threshold(value: Optional[float], normal_threshold: float, warning_threshold: float, severe_step: float) -> int:
    if value is None:
        return 70
    if value <= 0:
        return 100
    if value < normal_threshold:
        span = max(normal_threshold, 1e-6)
        return clamp_score(100.0 - (value / span) * 20.0)
    if value <= warning_threshold:
        span = max(warning_threshold - normal_threshold, 1e-6)
        return clamp_score(78.0 - ((value - normal_threshold) / span) * 34.0)
    return clamp_score(44.0 - (value - warning_threshold) * severe_step)


def classify_head_forward_z(value: Optional[float]) -> str:
    if value is None:
        return "Warning"
    deviation = abs(value)
    if deviation > abs(HEAD_FORWARD_Z_BAD_THRESHOLD):
        return "Needs Correction"
    if deviation >= abs(HEAD_FORWARD_Z_WARNING_THRESHOLD):
        return "Warning"
    return "Good"


def classify_forward_ratio(value: Optional[float]) -> str:
    if value is None:
        return "Warning"
    deviation = abs(value)
    if deviation > FORWARD_RATIO_BAD_THRESHOLD:
        return "Needs Correction"
    if deviation >= FORWARD_RATIO_WARNING_THRESHOLD:
        return "Warning"
    return "Good"


def score_head_forward_z(value: Optional[float]) -> int:
    if value is None:
        return 85
    deviation = abs(value)
    if deviation < abs(HEAD_FORWARD_Z_WARNING_THRESHOLD):
        return 100
    if deviation <= abs(HEAD_FORWARD_Z_BAD_THRESHOLD):
        span = max(abs(HEAD_FORWARD_Z_BAD_THRESHOLD) - abs(HEAD_FORWARD_Z_WARNING_THRESHOLD), 1e-6)
        return clamp_score(85.0 - ((deviation - abs(HEAD_FORWARD_Z_WARNING_THRESHOLD)) / span) * 25.0)
    return clamp_score(60.0 - ((deviation - abs(HEAD_FORWARD_Z_BAD_THRESHOLD)) * 250.0))


def score_forward_ratio(value: Optional[float]) -> int:
    if value is None:
        return 85
    deviation = abs(value)
    if deviation < FORWARD_RATIO_WARNING_THRESHOLD:
        span = max(FORWARD_RATIO_WARNING_THRESHOLD, 1e-6)
        return clamp_score(100.0 - (deviation / span) * 12.0)
    if deviation <= FORWARD_RATIO_BAD_THRESHOLD:
        span = max(FORWARD_RATIO_BAD_THRESHOLD - FORWARD_RATIO_WARNING_THRESHOLD, 1e-6)
        return clamp_score(85.0 - ((deviation - FORWARD_RATIO_WARNING_THRESHOLD) / span) * 25.0)
    return clamp_score(60.0 - ((deviation - FORWARD_RATIO_BAD_THRESHOLD) * 200.0))


def combine_statuses(*statuses: str) -> str:
    if any(status == "Needs Correction" for status in statuses):
        return "Needs Correction"
    if any(status == "Warning" for status in statuses):
        return "Warning"
    return "Good"


def classify_total_score(total_score: int) -> str:
    if total_score >= 78:
        return "Good"
    if total_score >= 60:
        return "Warning"
    return "Critical"


def reset_metric_smoothing() -> None:
    _METRIC_SMOOTHER.reset()


_FHP_FEEDBACK = {
    1: "고개가 약간 앞으로 나와 있습니다. 턱을 살짝 당기고 귀가 어깨 위에 오도록 맞춰주세요.",
    2: "목 정렬이 중등도로 무너졌습니다. 턱을 뒤로 당기고 가슴을 열어 경추 중립을 회복해주세요.",
    3: "심한 거북목 자세가 감지되었습니다. 머리를 뒤로 당기고 귀가 어깨 바로 위에 오도록 정렬해주세요.",
}


def build_feedback_message(
    fhp_grade: int,
    shoulder_status: str,
    trunk_status: str,
    neck_angle_deg: Optional[float],
    shoulder_tilt_deg: float,
    upper_body_tilt_deg: Optional[float],
    total_score: int,
) -> str:
    feedback_parts = []
    if fhp_grade > 0:
        feedback_parts.append(_FHP_FEEDBACK[fhp_grade])
    if shoulder_status in ("Warning", "Needs Correction"):
        if shoulder_status == "Warning":
            feedback_parts.append("어깨 균형이 흔들리고 있습니다. 양쪽 어깨 힘을 빼고 좌우 높이를 맞춰주세요.")
        else:
            feedback_parts.append("어깨 불균형이 감지되었습니다. 어깨 자세를 균형 있게 조정해주세요.")
    if trunk_status != "Good":
        if trunk_status == "Warning":
            feedback_parts.append("상체가 기울기 시작했습니다. 몸통 중심을 다시 세워주세요.")
        else:
            feedback_parts.append("상체가 앞으로 기울어져 있습니다. 등을 곧게 펴주세요.")
    if not feedback_parts and total_score < 95:
        feedback_parts.append("자세가 대체로 안정적입니다. 목과 어깨의 중립 자세를 유지하세요.")
    if not feedback_parts:
        return "자세가 안정적입니다."
    return " ".join(feedback_parts[:3])


def build_face_center(points: Dict[str, Point]) -> Optional[Point]:
    face_point_names = (
        "nose",
        "left_eye",
        "right_eye",
        "mouth_left",
        "mouth_right",
        "left_ear",
        "right_ear",
    )
    visible_points = [
        points[name]
        for name in face_point_names
        if points[name].visibility >= VISIBILITY_THRESHOLD
    ]
    if len(visible_points) < 3:
        return None
    return average_points(visible_points)


def average_visible_distances(points: Dict[str, Point], pairs) -> Optional[float]:
    distances = []
    for first_name, second_name in pairs:
        first = points[first_name]
        second = points[second_name]
        if (
            first.visibility >= VISIBILITY_THRESHOLD
            and second.visibility >= VISIBILITY_THRESHOLD
        ):
            distances.append(distance(first, second))
    if not distances:
        return None
    return sum(distances) / len(distances)


def shoulder_height_asymmetry_ratio(points: Dict[str, Point]) -> float:
    left_shoulder = points["left_shoulder"]
    right_shoulder = points["right_shoulder"]
    shoulder_span = max(abs(left_shoulder.x - right_shoulder.x), 1.0)
    return abs(left_shoulder.y - right_shoulder.y) / shoulder_span


CORRECTION_GUIDANCE = {
    "neck": "시선을 정면에 두고 턱을 살짝 뒤로 당겨보세요.",
    "shoulder": "양쪽 어깨에 힘을 빼고 높이를 맞춰보세요.",
    "body": "골반 위로 가슴을 세우고 몸통을 가운데로 맞춰보세요.",
}

CORRECTION_GUIDANCE_FHP = {
    1: "턱을 살짝 당기고 시선을 정면으로 올려 귀와 어깨 선을 맞춰주세요.",
    2: "턱을 뒤로 당기고 가슴을 열어 경추 중립 위치를 회복해주세요.",
    3: "머리를 뒤로 당기고 귀가 어깨 바로 위에 오도록 정렬하세요. 가슴을 위로 끌어올린다는 느낌으로 자세를 세워주세요.",
}


def select_correction(components):
    severity = {"Good": 0, "Warning": 1, "Needs Correction": 2}
    candidates = (
        (severity[status], (100 - score) * weight, target)
        for target, status, score, weight in components
        if status != "Good"
    )
    return max(candidates, key=lambda item: item[:2], default=(0, 0, None))[2]




TRUNK_FIRST_MESSAGE = "몸통이 앞으로 기울었어요. 상체를 먼저 세우고 머리가 어깨 위에 오는지 확인해 주세요."
TRUNK_MIN_CONFIDENCE = 0.90


def build_api_result(metrics: Optional[PostureMetrics]) -> dict:
    head = {
        "head_direction": metrics.head_direction if metrics else "unknown",
        "head_pitch_deg": metrics.head_pitch_deg if metrics else None,
        "head_yaw_deg": metrics.head_yaw_deg if metrics else None,
    }
    if metrics is None or metrics.fhp_grade is None:
        return {
            **head,
            "has_pose": metrics is not None,
            "status": "Unavailable",
            "trunk_label": None, "trunk_confidence": None, "trunk_first": False,
            "measurement_ok": False, "measurement_mode": "unavailable",
            "visibility_ok": bool(metrics and metrics.visibility_ok),
            "shoulder_measurement_ok": False,
            "forward_head_measurement_ok": False,
            "fhp_grade": None, "turtle_neck": None,
            "neck_angle_deg": None, "shoulder_tilt_deg": None, "upper_body_tilt_deg": None,
            "head_forward_z": None, "forward_ratio": None,
            "total_score": None, "neck_score": None, "shoulder_score": None, "trunk_score": None,
            "correction_target": None, "correction_message": "",
            "feedback_message": metrics.feedback_message if metrics else MESSAGES["no_pose"],
            "measurement_reason": metrics.measurement_reason if metrics else "no_pose",
            "view_angle_deg": metrics.view_angle_deg if metrics else None,
            "view_mode": metrics.view_mode if metrics else "unknown",
            "mode_confidence": round(metrics.mode_confidence, 3) if metrics else 0.0,
            "tracking_score": metrics.tracking_score if metrics else 0,
            "coordinates": {},
        }

    target = metrics.correction_target
    if metrics.trunk_first:
        correction_message = TRUNK_FIRST_MESSAGE
    elif target == "neck":
        correction_message = CORRECTION_GUIDANCE_FHP.get(metrics.fhp_grade, CORRECTION_GUIDANCE["neck"])
    else:
        correction_message = CORRECTION_GUIDANCE.get(target, "")
    return {
        **head,
        "has_pose": True,
        "trunk_label": metrics.trunk_prediction[0] if metrics.trunk_prediction else None,
        "trunk_confidence": round(metrics.trunk_prediction[1], 4) if metrics.trunk_prediction else None,
        "trunk_first": metrics.trunk_first,
        "correction_target": target,
        "correction_message": correction_message,
        "status": metrics.classification,
        "fhp_grade": int(metrics.fhp_grade),
        "turtle_neck": bool(metrics.turtle_neck),
        "neck_angle_deg": round(metrics.neck_angle_deg, 2),
        "shoulder_tilt_deg": round(metrics.shoulder_tilt_deg, 2) if metrics.shoulder_measurement_ok else None,
        "upper_body_tilt_deg": round(metrics.upper_body_tilt_deg, 2) if metrics.trunk_score is not None else None,
        "head_forward_z": round(metrics.head_forward_offset_z, 4),
        "forward_ratio": round(metrics.forward_ratio, 4) if metrics.forward_ratio is not None else None,
        "total_score": int(metrics.total_score),
        "neck_score": int(metrics.neck_score),
        "shoulder_score": metrics.shoulder_score,
        "trunk_score": metrics.trunk_score,
        "feedback_message": metrics.feedback_message,
        "visibility_ok": bool(metrics.visibility_ok),
        "measurement_ok": True,
        "measurement_mode": "upper_body" if metrics.trunk_score is None else "full",
        "measurement_reason": None, "view_angle_deg": metrics.view_angle_deg,
        "shoulder_measurement_ok": metrics.shoulder_measurement_ok,
        "forward_head_measurement_ok": bool(metrics.forward_head_measurement_ok),
        "view_mode": metrics.view_mode,
        "mode_confidence": round(float(metrics.mode_confidence or 0.0), 3),
        "tracking_score": int(metrics.tracking_score),
        "coordinates": extract_upper_body_coordinates(metrics),
    }


def parse_baselines(profiles):
    """Keep only finite, view-specific references for one WebSocket connection."""
    if not isinstance(profiles, dict):
        raise ValueError("invalid_baselines")
    limits = {"front": {"z": (-5, 5)}, "oblique": {"z": (-5, 5), "angle": (0, 90)}, "side": {"angle": (0, 90), "ratio": (0, 5)}}
    parsed = {}
    for view, profile in profiles.items():
        if view not in limits or not isinstance(profile, dict):
            raise ValueError("invalid_baselines")
        parsed[view] = {}
        for key, (low, high) in limits[view].items():
            value = profile.get(key)
            if key == "ratio" and value is None:
                continue
            if type(value) not in (float, int) or not low <= value <= high:
                raise ValueError("invalid_baselines")
            parsed[view][key] = float(value)
    return parsed


def compute_metrics(
    pose_landmarks,
    frame_width: int,
    frame_height: int,
    landmark_indexes: Dict[str, int],
    preferred_mode: str = "auto",
    *,
    smoother: Optional[MetricSmoother] = None,
    baselines=None,
    world_landmarks=None,
    timestamp=None,
) -> Optional[PostureMetrics]:
    landmarks = (
        pose_landmarks.landmark
        if hasattr(pose_landmarks, "landmark")
        else pose_landmarks
    )
    if not landmarks or len(landmarks) <= max(landmark_indexes.values()) or min(frame_width, frame_height) <= 0:
        if smoother is not None:
            smoother.reset()
        return None
    points = {
        name: to_point(landmarks[index], frame_width, frame_height)
        for name, index in landmark_indexes.items()
    }
    points = adjust_shoulder_points(points)

    reference_side = pick_reference_side(points)
    # A hidden hip removes torso-dependent metrics, not the ear/shoulder pair.
    sides = ("left", "right")
    pairs = {}
    for side in sides:
        ear, shoulder = points[f"{side}_ear"], points[f"{side}_shoulder"]
        confidence = min(ear.visibility, shoulder.visibility)
        if confidence >= VISIBILITY_THRESHOLD and ear.y < shoulder.y:
            pairs[side] = confidence
    if reference_side is None:
        reference_side = max(pairs, key=pairs.get, default=None)
    now = time.monotonic() if timestamp is None else timestamp
    if smoother:
        if smoother.last_timestamp is not None and not 0 <= now - smoother.last_timestamp <= 1:
            smoother.reset()
        smoother.last_timestamp = now
    candidate, mode_confidence, yaw = estimate_view(
        world_landmarks, landmark_indexes, points, frame_width, VISIBILITY_THRESHOLD,
        smoother.tracking.view if smoother and preferred_mode == "auto" else None,
    )
    if preferred_mode == "auto":
        resolved = smoother.tracking.direction(candidate, now) if smoother else candidate
        view_mode = resolved or "unknown"
        if candidate != resolved:
            mode_confidence = 0.0
    else:
        view_mode = preferred_mode
    mode_source = "auto" if preferred_mode == "auto" else "manual"
    face_center = build_face_center(points)
    uses_depth = view_mode in ("front", "oblique")
    required_pairs = 1 if view_mode == "oblique" else 2
    frontal_visibility_ok = (
        len(pairs) >= required_pairs and (view_mode == "oblique" or face_center is not None)
        and all(points[f"{side}_shoulder"].visibility >= VISIBILITY_THRESHOLD for side in sides)
        and points["nose"].visibility >= VISIBILITY_THRESHOLD
        and points["left_shoulder"].x != points["right_shoulder"].x
    )
    side_visibility_ok = reference_side in pairs
    required_sides = sides if uses_depth else (reference_side,) if reference_side else ()
    torso_visible = bool(required_sides) and all(
        points[f"{side}_hip"].visibility >= VISIBILITY_THRESHOLD for side in required_sides
    )
    geometry_ok = not torso_visible or all(
        points[f"{side}_shoulder"].y < points[f"{side}_hip"].y for side in required_sides
    )
    visibility_ok = geometry_ok and (
        frontal_visibility_ok if uses_depth else view_mode == "side" and side_visibility_ok
    )

    shoulder_mid = midpoint(points["left_shoulder"], points["right_shoulder"])
    hip_mid = midpoint(points["left_hip"], points["right_hip"])
    chest_center = weighted_midpoint(shoulder_mid, hip_mid, 0.35)

    shoulder_tilt_deg = symmetric_angle(line_tilt_degrees(points["left_shoulder"], points["right_shoulder"])) or 0.0

    cva_proxy_deg = None
    neck_angle_deg = None
    ear_shoulder_distance_px = None
    ear_shoulder_ratio = None
    head_forward_offset_z = None
    forward_ratio = None
    side_head_forward_ratio = None
    ear_tilt_deg = symmetric_angle(line_tilt_degrees(points["left_ear"], points["right_ear"])) or 0.0
    mouth_tilt_deg = symmetric_angle(line_tilt_degrees(points["mouth_left"], points["mouth_right"])) or 0.0
    elbow_tilt_deg = symmetric_angle(line_tilt_degrees(points["left_elbow"], points["right_elbow"])) or 0.0
    wrist_tilt_deg = symmetric_angle(line_tilt_degrees(points["left_wrist"], points["right_wrist"])) or 0.0
    arm_balance_deg = max(elbow_tilt_deg, wrist_tilt_deg)
    asymmetry_deg = max(shoulder_tilt_deg, ear_tilt_deg, mouth_tilt_deg, arm_balance_deg)
    asymmetry_detected = asymmetry_deg >= SHOULDER_WARNING_THRESHOLD

    if uses_depth:
        shoulder_width = distance(points["left_shoulder"], points["right_shoulder"])
        upper_body_tilt_deg = symmetric_angle(vertical_deviation_degrees(hip_mid, shoulder_mid))
        cva_candidates = []
        ratio_candidates = []
        distance_candidates = []
        for side in ("left", "right"):
            ear_point = points[f"{side}_ear"]
            shoulder_point = points[f"{side}_shoulder"]
            if side not in pairs:
                continue
            current_distance = distance(ear_point, shoulder_point)
            distance_candidates.append(current_distance)
            cva_candidate = horizontal_angle_degrees(shoulder_point, ear_point)
            if cva_candidate is not None:
                cva_candidates.append(cva_candidate)
            if shoulder_width > 1.0:
                ratio_candidates.append(current_distance / shoulder_width)
        ear_shoulder_distance_px = sum(distance_candidates) / len(distance_candidates) if distance_candidates else None
        ear_shoulder_ratio = sum(ratio_candidates) / len(ratio_candidates) if ratio_candidates else None
        neck_angle_deg = sum(cva_candidates) / len(cva_candidates) if cva_candidates else None
        cva_proxy_deg = neck_angle_deg
        forward_head_measurement_ok = frontal_visibility_ok
        if forward_head_measurement_ok:
            head_forward_offset_z = points["nose"].z - shoulder_mid.z
        required_names = (
            "nose",
            "left_eye",
            "right_eye",
            "left_ear",
            "right_ear",
            "mouth_left",
            "mouth_right",
            "left_shoulder",
            "right_shoulder",
            "left_elbow",
            "right_elbow",
            "left_wrist",
            "right_wrist",
            "left_hip",
            "right_hip",
        )
    else:
        forward_head_measurement_ok = side_visibility_ok
        if reference_side is not None:
            ear_point = points[f"{reference_side}_ear"]
            shoulder_point = points[f"{reference_side}_shoulder"]
            hip_point = points[f"{reference_side}_hip"]
            torso_height_px = max(abs(hip_point.y - shoulder_point.y), 1.0)
            ear_shoulder_distance_px = distance(ear_point, shoulder_point)
            shoulder_width = distance(points["left_shoulder"], points["right_shoulder"])
            side_head_forward_ratio = safe_ratio(abs(ear_point.x - shoulder_point.x), torso_height_px)
            ear_shoulder_ratio = safe_ratio(ear_shoulder_distance_px, shoulder_width)
            cva_proxy_deg = horizontal_angle_degrees(shoulder_point, ear_point)
            neck_angle_deg = cva_proxy_deg
            upper_body_tilt_deg = symmetric_angle(vertical_deviation_degrees(hip_point, shoulder_point))
            asymmetry_deg = shoulder_tilt_deg
            asymmetry_detected = asymmetry_deg >= SHOULDER_WARNING_THRESHOLD
            head_forward_offset_z = ear_point.z - shoulder_point.z
            forward_ratio = side_head_forward_ratio
        else:
            upper_body_tilt_deg = symmetric_angle(vertical_deviation_degrees(hip_mid, shoulder_mid))
        required_names = (
            f"{reference_side}_ear",
            f"{reference_side}_shoulder",
            f"{reference_side}_hip",
        ) if reference_side is not None else ()

    if not torso_visible:
        upper_body_tilt_deg = hip_mid = chest_center = None
        forward_ratio = side_head_forward_ratio = None
        required_names = tuple(name for name in required_names if not name.endswith("_hip"))

    low_visibility_count = sum(
        points[name].visibility < VISIBILITY_THRESHOLD for name in required_names
    )

    tracking_score = max(0, 100 - low_visibility_count * TRACKING_SCORE_STEP)
    if not required_names:
        tracking_score = 0
    if forward_head_measurement_ok:
        tracking_score = min(100, tracking_score + TRACKING_SCORE_FHP_BONUS)

    shoulder_measurement_ok = points["left_shoulder"].x != points["right_shoulder"].x and all(
        points[name].visibility >= VISIBILITY_THRESHOLD
        for name in ("left_shoulder", "right_shoulder")
    )
    if not torso_visible and view_mode == "side":
        shoulder_measurement_ok = False
    measurement_ok = visibility_ok and neck_angle_deg is not None and (
        not torso_visible or upper_body_tilt_deg is not None
    )
    visible = {name for name, point in points.items() if point.visibility >= VISIBILITY_THRESHOLD}
    direction, pitch, head_yaw = head_pose(
        world_landmarks, landmark_indexes, visible, smoother.tracking.head if smoother else "unknown"
    )
    if smoother:
        smoother.tracking.head = direction
    reason = None
    if not measurement_ok:
        reason = "orientation" if view_mode == "unknown" else "geometry"
        if view_mode != "unknown":
            for joint in ("ear", "shoulder"):
                count = sum(points[f"{side}_{joint}"].visibility >= VISIBILITY_THRESHOLD for side in sides)
                needed = 2 if uses_depth and joint == "shoulder" else required_pairs
                if count < needed:
                    reason = joint
                    break
    if direction in ("left", "right", "down") and reason not in ("shoulder", "orientation"):
        measurement_ok = False
        reason = "head_" + direction
    if not measurement_ok:
        tracking_score = 0
        if smoother:
            smoother.reset(keep_direction=True)
    if smoother is not None and measurement_ok:
        (
            neck_angle_deg,
            shoulder_tilt_deg,
            upper_body_tilt_deg,
            asymmetry_deg,
            head_forward_offset_z,
            forward_ratio,
        ) = smoother.smooth_frame((
            ("neck_angle_deg", neck_angle_deg),
            ("shoulder_tilt_deg", shoulder_tilt_deg if shoulder_measurement_ok else None),
            ("upper_body_tilt_deg", upper_body_tilt_deg),
            ("asymmetry_deg", asymmetry_deg),
            ("head_forward_z", head_forward_offset_z),
            ("forward_ratio", forward_ratio),
        ), view=(view_mode, reference_side if view_mode == "side" else None, torso_visible))
        shoulder_tilt_deg = shoulder_tilt_deg or 0.0
        asymmetry_deg = asymmetry_deg or 0.0

    baseline = (baselines or {}).get(view_mode)
    if not measurement_ok:
        fhp_grade = turtle_neck = turtle_neck_score = None
        neck_score = shoulder_score = trunk_score = total_score = None
        classification = "Unavailable"
        feedback_message = MESSAGES[reason]
        corrections = []
    elif view_mode == "side":
        side_head_forward_ratio = forward_ratio
        # Keep the original measurements for display and future recalibration.
        angle, ratio = neck_angle_deg, forward_ratio
        if baseline:
            # Align the first grade boundary with the dashboard's 8° neck margin.
            angle = NECK_GRADE0_DEG + 8.0 + (angle - baseline["angle"])
            if ratio is not None and "ratio" in baseline:
                ratio = max(0.0, ratio - baseline["ratio"])
        fhp_grade = compute_fhp_grade_side(angle, ratio)
        neck_score = score_cva_smooth(angle)
        if ratio is not None:
            neck_score = clamp_score(0.65 * neck_score + 0.35 * score_shf_smooth(ratio))
    else:
        depth = head_forward_offset_z
        if baseline:
            depth -= baseline["z"]
        fhp_grade = compute_fhp_grade_front(depth)
        neck_score = score_head_forward_z_smooth(depth)
        if view_mode == "oblique":
            angle = neck_angle_deg
            if baseline:
                angle = NECK_GRADE0_DEG + 8.0 + (angle - baseline["angle"])
            # Keep a contribution from both signals even during a pending switch.
            weight = 0.5 if yaw is None else min(0.8, max(0.2, (yaw - FRONT_LIMIT) / (SIDE_LIMIT - FRONT_LIMIT)))
            angle_grade = compute_fhp_grade_side(angle, None)
            fhp_grade = math.floor((1 - weight) * fhp_grade + weight * angle_grade + 0.5)
            neck_score = clamp_score((1 - weight) * neck_score + weight * score_cva_smooth(angle))

    if measurement_ok:
        if smoother:
            key = (view_mode, reference_side if view_mode == "side" else None, torso_visible)
            fhp_grade = smoother.tracking.stabilize(fhp_grade, key, now)
        turtle_neck = fhp_grade >= 1
        neck_status = _FHP_GRADE_STATUS[fhp_grade]
        shoulder_score = score_inverse_threshold(
            shoulder_tilt_deg,
            SHOULDER_NORMAL_THRESHOLD,
            SHOULDER_WARNING_THRESHOLD,
            severe_step=3.0,
        )
        trunk_score = score_inverse_threshold(
            upper_body_tilt_deg,
            TRUNK_NORMAL_THRESHOLD,
            TRUNK_WARNING_THRESHOLD,
            severe_step=2.5,
        ) if torso_visible else None
        turtle_neck_score = neck_score if forward_head_measurement_ok else None

        components = [(neck_score, TOTAL_SCORE_WEIGHTS["neck"]), (trunk_score, TOTAL_SCORE_WEIGHTS["trunk"])]
        if shoulder_measurement_ok:
            components.append((shoulder_score, TOTAL_SCORE_WEIGHTS["shoulder"]))
        total_score = weighted_score(components)
        total_score = rebalance_high_end_score(total_score)
        shoulder_status = classify_metric(
            shoulder_tilt_deg if shoulder_measurement_ok else None,
            SHOULDER_NORMAL_THRESHOLD, SHOULDER_WARNING_THRESHOLD, higher_is_better=False,
        )
        if not shoulder_measurement_ok:
            shoulder_status = "Good"
        trunk_status = classify_metric(
            upper_body_tilt_deg, TRUNK_NORMAL_THRESHOLD, TRUNK_WARNING_THRESHOLD, higher_is_better=False
        ) if torso_visible else "Good"
        corrections = [
            ("neck", neck_status, neck_score, TOTAL_SCORE_WEIGHTS["neck"]),
            ("body", trunk_status, trunk_score, TOTAL_SCORE_WEIGHTS["trunk"]),
        ]
        if shoulder_measurement_ok:
            corrections.append(("shoulder", shoulder_status, shoulder_score, TOTAL_SCORE_WEIGHTS["shoulder"]))
        classification = classify_total_score(total_score)
        feedback_message = build_feedback_message(
            fhp_grade,
            shoulder_status,
            trunk_status,
            neck_angle_deg,
            shoulder_tilt_deg,
            upper_body_tilt_deg,
            total_score,
        )
    target = select_correction(corrections)
    prediction = None
    if measurement_ok and torso_visible and view_mode == "front":
        prediction = classify_trunk(world_landmarks, landmark_indexes)
    # The model has no neck labels. Change coaching order only, preserving FHP evidence.
    trunk_first = (target == "neck" and prediction is not None
                   and prediction[0] == "TLF" and prediction[1] >= TRUNK_MIN_CONFIDENCE)
    if trunk_first:
        target = "body"
        feedback_message = TRUNK_FIRST_MESSAGE
    return PostureMetrics(
        view_mode=view_mode,
        mode_source=mode_source,
        mode_confidence=mode_confidence,
        points=points,
        reference_side=reference_side,
        face_center=face_center,
        chest_center=chest_center,
        hip_center=hip_mid,
        neck_angle_deg=neck_angle_deg,
        cva_proxy_deg=cva_proxy_deg,
        shoulder_tilt_deg=shoulder_tilt_deg,
        upper_body_tilt_deg=upper_body_tilt_deg,
        asymmetry_deg=asymmetry_deg,
        asymmetry_detected=asymmetry_detected,
        arm_balance_deg=arm_balance_deg,
        ear_shoulder_distance_px=ear_shoulder_distance_px,
        ear_shoulder_ratio=ear_shoulder_ratio,
        head_forward_offset_z=head_forward_offset_z,
        forward_ratio=forward_ratio,
        side_head_forward_ratio=side_head_forward_ratio,
        neck_score=neck_score,
        shoulder_score=shoulder_score if measurement_ok and shoulder_measurement_ok else None,
        trunk_score=trunk_score,
        tracking_score=tracking_score,
        fhp_grade=fhp_grade,
        turtle_neck_score=turtle_neck_score,
        turtle_neck=turtle_neck,
        total_score=total_score,
        classification=classification,
        feedback_message=feedback_message,
        visibility_ok=visibility_ok,
        forward_head_measurement_ok=measurement_ok,
        shoulder_measurement_ok=measurement_ok and shoulder_measurement_ok,
        correction_target=target,
        trunk_prediction=prediction,
        trunk_first=trunk_first,
        view_angle_deg=yaw, measurement_reason=reason,
        head_direction=direction, head_pitch_deg=pitch, head_yaw_deg=head_yaw,
    )


def analyze_posture(frame, *, smoother: Optional[MetricSmoother] = None) -> dict:
    with _IMAGE_LANDMARKER_LOCK:
        results = detect_pose_image(_get_image_landmarker(), frame)
    return analyze_landmarks(frame, results, smoother)


def analyze_landmarks(frame, results, smoother, baselines=None, timestamp=None, *, audit=False):
    pose_landmarks = results.pose_landmarks[0] if results.pose_landmarks else None
    worlds = getattr(results, "pose_world_landmarks", None)
    metrics = compute_metrics(
        world_landmarks=worlds[0] if worlds else None,
        pose_landmarks=pose_landmarks,
        frame_width=frame.shape[1],
        frame_height=frame.shape[0],
        landmark_indexes=POSE_LANDMARKS,
        smoother=smoother,
        baselines=baselines,
        timestamp=timestamp,
    )
    data = build_api_result(metrics)
    data["fhp_features"] = extract_fhp(
        metrics, pose_landmarks, worlds[0] if worlds else None, POSE_LANDMARKS,
        frame.shape[1], frame.shape[0], VISIBILITY_THRESHOLD, (baselines or {}).get(data["view_mode"]), audit=audit,
    )
    data["calibrated"] = data["measurement_ok"] and data["view_mode"] in (baselines or {})
    return data


@lru_cache(maxsize=1)
def _get_image_landmarker() -> vision.PoseLandmarker:
    return create_pose_landmarker(
        str(default_model_path()),
        running_mode=vision.RunningMode.IMAGE,
    )


def extract_upper_body_coordinates(
    metrics: PostureMetrics,
) -> Dict[str, Tuple[int, int, float]]:
    coordinates = {
        name: (point.x, point.y, point.z) for name, point in metrics.points.items()
        if metrics.trunk_score is not None or not name.endswith("_hip")
    }
    if metrics.face_center is not None:
        coordinates["face_center"] = (
            metrics.face_center.x,
            metrics.face_center.y,
            metrics.face_center.z,
        )
    if metrics.chest_center is not None:
        coordinates["chest_center"] = (
            metrics.chest_center.x,
            metrics.chest_center.y,
            metrics.chest_center.z,
        )
    if metrics.hip_center is not None:
        coordinates["hip_center"] = (
            metrics.hip_center.x,
            metrics.hip_center.y,
            metrics.hip_center.z,
        )
    if "mouth_left" in metrics.points and "mouth_right" in metrics.points:
        mouth_center = midpoint(metrics.points["mouth_left"], metrics.points["mouth_right"])
        coordinates["mouth_center"] = (mouth_center.x, mouth_center.y, mouth_center.z)
    return coordinates
