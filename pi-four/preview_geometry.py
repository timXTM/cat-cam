"""Find the live preview's view within a saved, already-rotated photograph."""
import math

DEFAULT_ROTATION = 90
# IMX708 preview mode: the centre 2304x1728 of the 4608x2592 sensor.
DEFAULT_PREVIEW_CROP = (0.25, 1 / 6, 0.5, 2 / 3)


def validate_geometry(rotation, preview_crop):
    """Return checked (rotation, preview_crop), or raise ValueError."""
    if type(rotation) is not int or rotation not in (0, 90, 180, 270):
        raise ValueError('rotation must be 0, 90, 180 or 270')
    if (not isinstance(preview_crop, (list, tuple)) or len(preview_crop) != 4
            or any(type(n) not in (int, float) or not math.isfinite(n)
                   for n in preview_crop)):
        raise ValueError('preview_crop must be four numbers')
    x, y, width, height = preview_crop
    if not (x >= 0 and y >= 0 and width > 0 and height > 0
            and x + width <= 1.001 and y + height <= 1.001):
        raise ValueError('preview_crop is outside the photograph')
    return rotation, tuple(preview_crop)


def preview_box(photo_size, rotation=DEFAULT_ROTATION,
                preview_crop=DEFAULT_PREVIEW_CROP):
    """Return the pixel box (left, top, right, bottom) of the preview's view.

    preview_crop is the part of the unrotated sensor frame that the preview
    shows, as (x, y, width, height) fractions. rotation is the clockwise
    rotation applied to the saved photo.
    """
    x1, y1, crop_w, crop_h = preview_crop
    x2, y2 = x1 + crop_w, y1 + crop_h
    left, top, right, bottom = {
        0: (x1, y1, x2, y2),
        90: (1 - y2, x1, 1 - y1, x2),
        180: (1 - x2, 1 - y2, 1 - x1, 1 - y1),
        270: (y1, 1 - x2, y2, 1 - x1),
    }[rotation]
    width, height = photo_size
    return (max(0, round(left * width)), max(0, round(top * height)),
            min(width, round(right * width)), min(height, round(bottom * height)))
