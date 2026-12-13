import math
from typing import Optional, Protocol


class XYPoint(Protocol):
    x: float
    y: float


def distance(a: XYPoint, b: XYPoint) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def calculate_angle(a: XYPoint, b: XYPoint, c: XYPoint) -> Optional[float]:
    ab_mag = distance(a, b)
    cb_mag = distance(c, b)
    if ab_mag < 1e-6 or cb_mag < 1e-6:
        return None
    ab_x = a.x - b.x
    ab_y = a.y - b.y
    cb_x = c.x - b.x
    cb_y = c.y - b.y
    dot_product = ab_x * cb_x + ab_y * cb_y
    cosine = max(-1.0, min(1.0, dot_product / (ab_mag * cb_mag)))
    return math.degrees(math.acos(cosine))


def line_tilt_degrees(start: XYPoint, end: XYPoint) -> float:
    return abs(math.degrees(math.atan2(end.y - start.y, end.x - start.x)))