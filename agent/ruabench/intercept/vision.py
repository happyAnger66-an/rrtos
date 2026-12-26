"""Fixed-camera range geometry, in world metres."""

import numpy as np
from scipy import ndimage
from scipy.spatial.transform import Rotation


class Camera:
    def __init__(self, meta, shape):
        x, y, z, w, i, j, k = meta["pose"]
        self.origin = np.array([x, y, z], np.float32)
        v, u = np.indices(shape)
        K = np.array(meta["intrinsic_matrix"])
        self.rays = (
            np.stack(
                [
                    (u + 0.5 - K[0, 2]) / K[0, 0],
                    (K[1, 2] - v - 0.5) / K[1, 1],
                    -np.ones_like(u),
                ],
                -1,
            )
            @ Rotation.from_quat([i, j, k, w]).as_matrix().T
        ).astype("f")
        self.roi = slice(shape[0] // 2, shape[0] - 20)

    def cloud(self, depth):
        with np.errstate(invalid="ignore"):
            return self.rays[self.roi] * depth[self.roi][..., None] + self.origin

    def find(self, depth):
        p = self.cloud(depth)
        x, y, z = p.transpose(2, 0, 1)
        labels, _ = ndimage.label(
            (z > 0.808) & (z < 0.841) & (x > -0.24) & (x < 0.25) & (abs(y) < 0.56)
        )
        items = []
        for num, (a, b) in enumerate(ndimage.find_objects(labels), 1):
            if not (4 <= a.stop - a.start <= 19 and 6 <= b.stop - b.start <= 22):
                continue
            pts = p[a, b][labels[a, b] == num]
            if len(pts) < 36 or pts[:, 2].max() < 0.831:
                continue
            center = pts.mean(0)[:2] - [0.007, 0]
            for _ in range(3):
                diff = pts - [*center, 0.818]
                dist = np.linalg.norm(diff, axis=1)
                good = abs(dist - 0.018) < 0.006
                if good.sum() < 25:
                    break
                center += np.linalg.lstsq(
                    diff[good, :2] / dist[good, None], dist[good] - 0.018, rcond=None
                )[0]
            if good.sum() >= max(25, len(pts) * 0.8):
                items.append(center)
        return items

    def basket(self, depth):
        p = self.cloud(depth)
        x, y, z = p.transpose(2, 0, 1)
        rim = p[
            (x < -0.085)
            & (x > -0.45)
            & (y < -0.06)
            & (y > -0.48)
            & (z > 0.865)
            & (z < 1.04)
        ]
        if len(rim) < 100:
            return None
        lo, hi = np.percentile(rim, [2, 98], axis=0)
        if np.all((hi - lo)[:2] > 0.105):
            return (lo + hi)[:2] / 2
        return None


class Track:
    def __init__(self):
        self.hist = []
        self.last = -1
        self.serial = 0
        self.previous = []

    def feed(self, t, points):
        if t <= self.last:
            return None
        self.last = t
        h = self.hist
        if h and t - h[-1][0] > 0.205:
            h.clear()
        if h:
            dt = t - h[-1][0]
            pred = h[-1][1] + self.velocity * dt
            near = [
                p
                for p in points
                if np.linalg.norm(p - pred) < 0.009 and p[1] > h[-1][1][1] + 0.004
            ]
            if near:
                h.append((t, min(near, key=lambda p: np.linalg.norm(p - pred))))
        else:
            for s, q in self.previous:
                if not 0.04 < t - s <= 0.2:
                    continue
                for p in points:
                    dx, dy = (p - q) / (t - s)
                    if -0.50 < p[1] < -0.18 and 0.17 < dy < 0.45 and abs(dx) < 0.145:
                        self.serial += 1
                        h.extend([(s, q), (t, p)])
                        self.velocity = (p - q) / (t - s)
                        break
                if h:
                    break
        self.previous = [(t, p) for p in points] + [
            (s, p) for s, p in self.previous if t - s < 0.14
        ]
        if len(h) < 3 or h[-1][0] != t:
            return None
        frames = h[-6:]
        dt = np.array([s - t for s, p in frames])
        xy = np.array([p for s, p in frames])
        self.velocity, loc = np.linalg.lstsq(
            np.c_[dt, np.ones_like(dt)], xy, rcond=None
        )[0]
        return self.serial, t, loc, self.velocity
