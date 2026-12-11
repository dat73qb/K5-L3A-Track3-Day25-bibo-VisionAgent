"""Bước 6 — Visual overlay: Gold box (xanh lá) + Predicted box (đỏ)."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

GOLD_COLOR = (0, 200, 0)
PRED_COLOR = (230, 0, 0)


def norm1000_to_pixels(box, img_w: int, img_h: int) -> list[int]:
    """[xmin, ymin, xmax, ymax] 0–1000 -> pixel của ảnh kích thước (img_w, img_h)."""
    x1, y1, x2, y2 = map(float, box)
    px1 = max(0, min(img_w, int(round(x1 * img_w / 1000.0))))
    py1 = max(0, min(img_h, int(round(y1 * img_h / 1000.0))))
    px2 = max(0, min(img_w, int(round(x2 * img_w / 1000.0))))
    py2 = max(0, min(img_h, int(round(y2 * img_h / 1000.0))))
    return [px1, py1, px2, py2]


def _load_font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _draw_labeled_box(
    draw: ImageDraw.ImageDraw,
    box,
    img_w: int,
    img_h: int,
    color: tuple[int, int, int],
    label: str,
    line_w: int,
    font,
) -> None:
    if box is None or not isinstance(box, (list, tuple)) or len(box) != 4:
        return
    x1, y1, x2, y2 = norm1000_to_pixels(box, img_w, img_h)
    rx1, rx2 = sorted((max(0, min(img_w - 1, x1)), max(0, min(img_w - 1, x2))))
    ry1, ry2 = sorted((max(0, min(img_h - 1, y1)), max(0, min(img_h - 1, y2))))
    draw.rectangle([rx1, ry1, rx2, ry2], outline=color, width=line_w)

    bbox = draw.textbbox((0, 0), label, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad = max(2, line_w)
    tag_w = tw + 2 * pad
    tag_h = th + 2 * pad

    tx = max(0, min(img_w - tag_w, rx1))
    ty = ry1 - tag_h if ry1 - tag_h >= 0 else min(img_h - tag_h, ry1)
    ty = max(0, ty)
    draw.rectangle([tx, ty, min(img_w - 1, tx + tag_w), min(img_h - 1, ty + tag_h)], fill=color)
    draw.text((tx + pad - bbox[0], ty + pad - bbox[1]), label, fill=(255, 255, 255), font=font)


def draw_overlay(image_path, gold_box, pred_box, out_path, caption: str = "") -> Path:
    """Vẽ gold (xanh lá) và pred (đỏ) lên ảnh gốc, lưu PNG vào out_path.

    - gold_box / pred_box: box 0–1000 hoặc None (bỏ qua box None).
    - Độ dày nét tỉ lệ với kích thước ảnh (≥ 3 px), có nhãn "GOLD"/"PRED".
    - caption (tuỳ chọn) in ở góc trên trái trên nền đen.
    """
    with Image.open(image_path) as im:
        img = ImageOps.exif_transpose(im).convert("RGB")

    w, h = img.size
    draw = ImageDraw.Draw(img)
    line_w = max(3, round(min(w, h) / 150))
    font = _load_font(max(12, round(min(w, h) / 30)))

    _draw_labeled_box(draw, gold_box, w, h, GOLD_COLOR, "GOLD", line_w, font)
    _draw_labeled_box(draw, pred_box, w, h, PRED_COLOR, "PRED", line_w, font)

    if caption:
        bbox = draw.textbbox((0, 0), caption, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad = max(4, line_w)
        draw.rectangle([0, 0, min(w - 1, tw + 2 * pad), min(h - 1, th + 2 * pad)], fill=(0, 0, 0))
        draw.text((pad - bbox[0], pad - bbox[1]), caption, fill=(255, 255, 255), font=font)

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, format="PNG")
    return out
