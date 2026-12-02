"""Outils numériques vectorisés (numpy) : bruit, distances signées, courbes.

Toutes les fonctions prennent des tableaux de coordonnées et renvoient des tableaux de même forme.
"""
import numpy as np


def _hash(ix, iy, seed):
    h = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return h.astype(np.float64) / 0xFFFFFFFF * 2.0 - 1.0


def bruit(x, y, echelle, seed=1):
    """Bruit de valeur lissé, -1..1."""
    fx, fy = np.asarray(x, float) / echelle, np.asarray(y, float) / echelle
    ix, iy = np.floor(fx), np.floor(fy)
    tx, ty = fx - ix, fy - iy
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    ix, iy = ix.astype(np.int64) + 100000, iy.astype(np.int64) + 100000
    a = _hash(ix, iy, seed) + (_hash(ix + 1, iy, seed) - _hash(ix, iy, seed)) * tx
    b = _hash(ix, iy + 1, seed) + (_hash(ix + 1, iy + 1, seed) - _hash(ix, iy + 1, seed)) * tx
    return a + (b - a) * ty


def fbm(x, y, echelle, seed=1, octaves=4, gain=0.5):
    tot, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        tot = tot + bruit(x, y, echelle / 2 ** o, seed + 101 * o) * amp
        norm += amp
        amp *= gain
    return tot / norm


def crete(x, y, echelle, seed=1, octaves=4):
    """Bruit « en crêtes » 0..1 : arêtes vives, pour les rochers et les montagnes."""
    tot, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        n = 1.0 - np.abs(bruit(x, y, echelle / 2 ** o, seed + 77 * o))
        tot = tot + n * n * amp
        norm += amp
        amp *= 0.5
    return tot / norm


def smooth(e0, e1, v):
    t = np.clip((np.asarray(v, float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def dist_segment(x, y, a, b):
    """-> (distance, paramètre 0..1 du point le plus proche)."""
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0.0, 1.0)
    return np.hypot(x - ax - t * dx, y - ay - t * dy), t


def dist_polyligne(x, y, pts):
    """-> (distance, abscisse curviligne du point le plus proche)."""
    best = np.full(np.shape(x), np.inf)
    s_best = np.zeros(np.shape(x))
    s0 = 0.0
    for a, b in zip(pts, pts[1:]):
        L = float(np.hypot(b[0] - a[0], b[1] - a[1]))
        d, t = dist_segment(x, y, a, b)
        m = d < best
        best = np.where(m, d, best)
        s_best = np.where(m, s0 + t * L, s_best)
        s0 += L
    return best, s_best


def longueur(pts):
    return sum(float(np.hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(pts, pts[1:]))


def sdf_polygone(x, y, pts):
    """Distance signée à un polygone (négative dedans)."""
    d = np.full(np.shape(x), np.inf)
    dedans = np.zeros(np.shape(x), bool)
    n = len(pts)
    for k in range(n):
        a, b = pts[k], pts[(k + 1) % n]
        d = np.minimum(d, dist_segment(x, y, a, b)[0])
        if a[1] != b[1]:
            cond = ((a[1] > y) != (b[1] > y)) & (x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0])
            dedans ^= cond
    return np.where(dedans, -d, d)


def sdf_ellipse(x, y, cx, cy, rx, ry):
    """Approximation de distance signée à une ellipse (négative dedans)."""
    k = np.hypot((x - cx) / rx, (y - cy) / ry)
    return (k - 1.0) * min(rx, ry)


def sdf_rect(x, y, x0, y0, x1, y1, r=0.0):
    """Rectangle (coins arrondis de rayon r), négatif dedans."""
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 - r, (y1 - y0) / 2 - r
    qx, qy = np.abs(x - cx) - hx, np.abs(y - cy) - hy
    out = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))
    inn = np.minimum(np.maximum(qx, qy), 0)
    return out + inn - r


def bezier(p0, p1, p2, p3, n=24):
    t = np.linspace(0, 1, n)
    pts = [((1 - u) ** 3 * p0[0] + 3 * (1 - u) ** 2 * u * p1[0] + 3 * (1 - u) * u * u * p2[0] + u ** 3 * p3[0],
            (1 - u) ** 3 * p0[1] + 3 * (1 - u) ** 2 * u * p1[1] + 3 * (1 - u) * u * u * p2[1] + u ** 3 * p3[1]) for u in t]
    return [(float(a), float(b)) for a, b in pts]


def reechantillonne(pts, pas):
    """Points régulièrement espacés le long d'une polyligne."""
    L = longueur(pts)
    n = max(2, int(round(L / pas)) + 1)
    out, seg, s0 = [], 0, 0.0
    lens = [float(np.hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(pts, pts[1:])]
    for k in range(n):
        s = L * k / (n - 1)
        while seg < len(lens) - 1 and s > s0 + lens[seg]:
            s0 += lens[seg]
            seg += 1
        t = 0 if lens[seg] == 0 else min(1.0, (s - s0) / lens[seg])
        a, b = pts[seg], pts[seg + 1]
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out
