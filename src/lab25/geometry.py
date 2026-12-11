"""Hình học box & thống kê. Hệ chuẩn duy nhất: [xmin, ymin, xmax, ymax] trong 0–1000."""
from __future__ import annotations

import math

from .constants import ABSTAIN_REASONS, BOX_AREA_MAX, BOX_AREA_MIN, DECISIONS


def _is_valid_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def iou(box_a, box_b) -> float:
    """IoU của 2 box [xmin, ymin, xmax, ymax] (cùng hệ toạ độ).

    - Trả 0.0 nếu một trong hai box là None / rỗng / suy biến (diện tích 0).
    - Kết quả nằm trong [0, 1].
    """
    if not isinstance(box_a, (list, tuple)) or not isinstance(box_b, (list, tuple)):
        return 0.0
    if len(box_a) != 4 or len(box_b) != 4:
        return 0.0
    if not all(_is_valid_number(v) for v in box_a) or not all(_is_valid_number(v) for v in box_b):
        return 0.0

    ax1, ay1, ax2, ay2 = map(float, box_a)
    bx1, by1, bx2, by2 = map(float, box_b)

    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    if area_a <= 0.0 or area_b <= 0.0:
        return 0.0

    inter_w = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    inter_h = max(0.0, min(ay2, by2) - max(ay1, by1))
    inter = inter_w * inter_h
    union = area_a + area_b - inter
    if union <= 0.0:
        return 0.0
    return max(0.0, min(1.0, inter / union))


def box_area_ratio(box) -> float:
    """Tỉ lệ diện tích box (0–1000) so với toàn ảnh."""
    x1, y1, x2, y2 = map(float, box)
    return max(0.0, x2 - x1) * max(0.0, y2 - y1) / 1_000_000.0


def box_errors(box) -> list[str]:
    """Danh sách lỗi của một box chuẩn 0–1000 (rỗng = hợp lệ).

    Quy tắc (theo đề, Bước 5 – quy tắc 2):
      * đúng 4 số (int/float, không phải bool, không NaN)
      * 0 <= xmin < xmax <= 1000 và 0 <= ymin < ymax <= 1000
      * BOX_AREA_MIN < area_ratio < BOX_AREA_MAX
    """
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return ["box must be a list or tuple of exactly 4 numbers"]
    if not all(_is_valid_number(v) for v in box):
        return ["box coordinates must be finite int/float values (not bool or NaN)"]

    x1, y1, x2, y2 = map(float, box)
    errors: list[str] = []
    if not (0.0 <= x1 < x2 <= 1000.0):
        errors.append(f"invalid x bounds: xmin={x1}, xmax={x2} (require 0 <= xmin < xmax <= 1000)")
    if not (0.0 <= y1 < y2 <= 1000.0):
        errors.append(f"invalid y bounds: ymin={y1}, ymax={y2} (require 0 <= ymin < ymax <= 1000)")
    if not errors:
        area = box_area_ratio(box)
        if not (BOX_AREA_MIN < area < BOX_AREA_MAX):
            errors.append(
                f"box area ratio {area:.6f} out of allowed range ({BOX_AREA_MIN}, {BOX_AREA_MAX})"
            )
    return errors


def prediction_errors(pred: dict) -> list[str]:
    """Kiểm tra schema + nhất quán abstain/box của 1 dòng prediction (rỗng = hợp lệ).

    Quy tắc 1: abstain == True  -> decision == "ABSTAIN", abstain_reason ∈ ABSTAIN_REASONS,
                                   box_norm1000 là None hoặc [].
    Quy tắc 2: abstain == False -> decision ∈ {APPROVE, REJECT}, abstain_reason là None,
                                   box_norm1000 hợp lệ theo box_errors().
    Cũng yêu cầu: image_id (str), category (str), latency_ms > 0, model_name (str).
    """
    if not isinstance(pred, dict):
        return ["prediction must be a dict"]

    errors: list[str] = []

    for field in ("image_id", "category", "model_name"):
        val = pred.get(field)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"{field} must be a non-empty string")

    lat = pred.get("latency_ms")
    if not _is_valid_number(lat) or lat <= 0:
        errors.append("latency_ms must be a positive number")

    abstain = pred.get("abstain")
    decision = pred.get("decision")
    reason = pred.get("abstain_reason")
    box = pred.get("box_norm1000")

    if not isinstance(abstain, bool):
        errors.append("abstain must be a bool")
        return errors

    if decision not in DECISIONS:
        errors.append(f"decision {decision!r} not in {DECISIONS}")

    if abstain is True:
        if decision != "ABSTAIN":
            errors.append(f"abstain=True requires decision='ABSTAIN', got {decision!r}")
        if reason not in ABSTAIN_REASONS:
            errors.append(f"abstain=True requires abstain_reason in {ABSTAIN_REASONS}, got {reason!r}")
        if box is not None and not (isinstance(box, list) and len(box) == 0):
            errors.append(f"abstain=True requires box_norm1000 to be None or [], got {box!r}")
    else:
        if decision not in ("APPROVE", "REJECT"):
            errors.append(f"abstain=False requires decision in ('APPROVE', 'REJECT'), got {decision!r}")
        if reason is not None:
            errors.append(f"abstain=False requires abstain_reason=None, got {reason!r}")
        errors.extend(box_errors(box))

    return errors


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Khoảng tin cậy Wilson score cho tỉ lệ k/n. n == 0 -> (0.0, 1.0)."""
    if n <= 0:
        return (0.0, 1.0)
    p = max(0.0, min(1.0, k / n))
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    margin = (z / denom) * math.sqrt(max(0.0, (p * (1.0 - p) / n) + (z2 / (4.0 * n * n))))
    lo = max(0.0, center - margin)
    hi = min(1.0, center + margin)
    return (lo, hi)
