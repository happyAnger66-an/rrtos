"""Single point selection with no nearest-neighbour fallback."""
import re
import numpy as np


def point(raw, roi):
    groups = re.findall(r'<points\b[^>]*\bcoords="([^"]+)"', raw)
    if len(groups) != 1:
        return None
    match = re.fullmatch(r'\s*[\d.]+\s+\d+\s+(\d{3,4})\s+(\d{3,4})\s*', groups[0])
    if not match:
        return None
    x, y = map(int, match.groups())
    l, t, r, b = roi
    if x > 1000 or y > 1000 or r <= l or b <= t:
        return None
    return (min(r-1, l+round(x*(r-l)/1000)), min(b-1, t+round(y*(b-t)/1000)))


def select(pixel, masks, depth):
    if pixel is None:
        return None
    x, y = pixel
    if not (0 <= x < depth.shape[1] and 0 <= y < depth.shape[0]):
        return None
    if not np.isfinite(depth[y, x]) or depth[y, x] <= 0:
        return None
    hits = [i for i, mask in enumerate(masks) if mask[y, x]]
    return hits[0] if len(hits) == 1 else None


def intercept(y, age, limits):
    updated = y + .022 * age
    if 0 <= age <= 2 and limits[0] < updated < limits[1]:
        return updated
    return None
