"""Ciel 3D à l'échelle 1/16 : le relief de la planète prolongé jusqu'à l'horizon.

Monde -> ciel : p_ciel = CAMERA + p_monde / 16.
- dans l'emprise de la map : le relief réel (réduit) pour qu'il n'y ait pas de couture au bord ;
- au-delà : montagnes qui montent en s'éloignant, sauf du côté de la mer de lave (est / sud-est) qui continue ;
- quelques volcans lointains ; une nappe de lave à -256/16 sous toute la salle (visible seulement sur la mer).
"""
import numpy as np
from srctools import Vec
from . import plan as P
from .outils import fbm, crete, smooth, sdf_polygone, lerp
from .geo import boite, dalle, NODRAW, SKY, MAT_SOL, MAT_FALAISE, MAT_LAVE

ECH = 16
CAM = (0, 0, 7624)
DEMI = 4352                  # salle du ciel : ±4352 (= ±69 632 dans le monde)
Z0, Z1 = 7424, 9088
N_DALLES = 16                # 16 x 16 dalles de 544
POW_CIEL = 3

VOLCANS = [((-46000, -30000), 9000, 7000), ((52000, -46000), 7500, 6000), ((-30000, 52000), 8500, 8000),
           ((38000, 58000), 6000, 5000)]       # (centre plan, altitude, rayon) — monde


def _bilin(H, x, y):
    pas = 2 * P.BORD / (H.shape[0] - 1)
    fx = np.clip((x + P.BORD) / pas, 0, H.shape[0] - 1.0001)
    fy = np.clip((y + P.BORD) / pas, 0, H.shape[1] - 1.0001)
    i, j = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = fx - i, fy - j
    return (H[i, j] * (1 - tx) * (1 - ty) + H[i + 1, j] * tx * (1 - ty)
            + H[i, j + 1] * (1 - tx) * ty + H[i + 1, j + 1] * tx * ty)


def hauteur_lointaine(H, WX, WY):
    """Altitude monde du relief lointain (tableaux)."""
    px, py = WX, -WY
    m = np.maximum(np.abs(WX), np.abs(WY))
    d = np.maximum(0, m - P.BORD)
    bord = _bilin(H, WX, WY)                                  # valeur au bord (coordonnées bornées)
    mer = sdf_polygone(px, py, P.mer(80000)) + 900 * fbm(px, py, 9000, 201, 3)
    mont = 3600 + 4200 * smooth(0, 30000, d) * (0.6 + 0.4 * fbm(px, py, 14000, 202, 3)) \
        + 2200 * crete(px, py, 9000, 203, 4)
    for (cx, cy), z, rr in VOLCANS:
        k = np.hypot(px - cx, py - cy) / rr
        mont = np.maximum(mont, z * np.clip(1.15 - k, 0, 1) ** 1.4 - 300 * smooth(0.12, 0.0, k))
    terre = lerp(-330.0, mont, smooth(-1500, 3000, mer))
    h = lerp(bord, terre, smooth(0, 9000, d))
    h = np.where(m <= P.BORD, np.maximum(bord, -200), h)    # sous le monde réel : jamais sous la lave du ciel
    return np.where((m > P.BORD) & (mer < 0) & (h < -250), -330, h)


def ciel(vmf, H):
    cx, cy, cz = CAM
    taille = 2 * DEMI / N_DALLES
    n = 2 ** POW_CIEL
    # grille de sommets du ciel (coordonnées ciel), évaluée une fois
    k = N_DALLES * n + 1
    xs = np.linspace(cx - DEMI, cx + DEMI, k)
    SX, SY = np.meshgrid(xs, np.linspace(cy - DEMI, cy + DEMI, k), indexing="ij")
    WX, WY = (SX - cx) * ECH, (SY - cy) * ECH
    HW = hauteur_lointaine(H, WX, WY)
    HS = cz + HW / ECH
    gx, gy = np.gradient(HW, taille / n * ECH)
    pente = np.hypot(gx, gy)
    alpha = 255 * np.clip(smooth(0.25, 0.8, pente) + 0.4 * smooth(0.1, 0.6, fbm(WX, WY, 20000, 204, 3)), 0, 1)
    pas = taille / n
    x0s, y0s = cx - DEMI, cy - DEMI
    idx = lambda x, y: (int(round((x - x0s) / pas)), int(round((y - y0s) / pas)))
    base = Z0 + 16
    for i in range(N_DALLES):
        for j in range(N_DALLES):
            x0, y0 = cx - DEMI + i * taille, cy - DEMI + j * taille
            dalle(vmf, x0, y0, taille, n, lambda x, y: HS[idx(x, y)], lambda x, y: alpha[idx(x, y)],
                  MAT_SOL, 64, base - 8, ech=0.25)
    # nappe de lave du ciel
    zl = cz + P.LAVE_MER / ECH
    pr = boite(vmf, cx - DEMI, cy - DEMI, base, cx + DEMI, cy + DEMI, zl, NODRAW, ent=vmf.create_ent("func_detail"),
               haut=MAT_LAVE, ech=0.25)
    pr.top.lightmap = 128
    # salle fermée
    e = 16
    boite(vmf, cx - DEMI - e, cy - DEMI - e, Z0 - e, cx + DEMI + e, cy + DEMI + e, Z0 + 8, NODRAW)
    boite(vmf, cx - DEMI - e, cy - DEMI - e, Z1, cx + DEMI + e, cy + DEMI + e, Z1 + e, SKY)
    for a in ((cx - DEMI - e, cy - DEMI, cx - DEMI, cy + DEMI), (cx + DEMI, cy - DEMI, cx + DEMI + e, cy + DEMI),
              (cx - DEMI - e, cy - DEMI - e, cx + DEMI + e, cy - DEMI), (cx - DEMI - e, cy + DEMI, cx + DEMI + e, cy + DEMI + e)):
        boite(vmf, a[0], a[1], Z0 + 8, a[2], a[3], Z1, SKY)
    return dict(min=float(HS.min()), max=float(HS.max()), dalles=N_DALLES ** 2)


def camera(vmf, brouillard):
    c = brouillard
    vmf.create_ent("sky_camera", origin=f"{CAM[0]} {CAM[1]} {CAM[2]}", scale=ECH, fogenable=1, fogblend=0,
                   fogcolor=c["couleur"], fogcolor2=c["couleur"], fogdir="1 0 0",
                   fogstart=900, fogend=7000, fogmaxdensity=0.6, use_angles=0, angles="0 0 0")
