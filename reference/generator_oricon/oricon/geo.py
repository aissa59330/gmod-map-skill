"""Géométrie VMF : dalles de terrain en déplacements, nappes de lave, coque, blocs de visibilité."""
import math
from array import array
import numpy as np
from srctools import Vec
from srctools.vmf import UVAxis, DispVertex
from . import plan as P
from .outils import smooth, fbm

NODRAW, SKY, TRIGGER, CLIP = "tools/toolsnodraw", "tools/toolsskybox", "tools/toolstrigger", "tools/toolsplayerclip"
MAT_SOL = "rp_anaxes/rp_anaxes_darkdirt_2_darkpurp_rock_blend"      # alpha 0 terre sombre, 255 roche violette
MAT_FALAISE = "rp_anaxes/rp_anaxes_rockface1_dirtpurtple_blend"     # alpha 0 paroi rocheuse, 255 terre sombre
MAT_LAVE = "stormfox2/effects/terrain/lava_ground"                  # auto-illuminée
MATERIAUX = (MAT_SOL, MAT_FALAISE, MAT_LAVE)

DALLE = 992                  # 32 x 32 dalles sur ±15 872
POW = 4
N_SOM = 2 ** POW             # 16 intervalles par dalle
ECH_TEX = 0.75               # 1 024 px -> 768 u par répétition


def uv(side, scale):
    n = side.normal()
    if abs(n.z) > 0.5:
        u, v = (1, 0, 0), (0, -1, 0)
    elif abs(n.x) >= abs(n.y):
        u, v = (0, 1, 0), (0, 0, -1)
    else:
        u, v = (1, 0, 0), (0, 0, -1)
    side.uaxis = UVAxis(*u, offset=0, scale=scale)
    side.vaxis = UVAxis(*v, offset=0, scale=scale)


def boite(vmf, x0, y0, z0, x1, y1, z1, mat, ent=None, haut=None, ech=0.25):
    """Boîte ; `haut` = matériau de la face du dessus seulement (les autres en `mat`)."""
    pr = vmf.make_prism(Vec(x0, y0, z0), Vec(x1, y1, z1), mat)
    for sd in pr.solid.sides:
        uv(sd, ech)
    if haut:
        pr.top.mat = haut
    (ent.solids.append(pr.solid) if ent is not None else vmf.add_brush(pr.solid))
    return pr


# ------------------------------------------------------------------ texture du sol
def peinture(H, lave, route, X, Y):
    """-> (matériau par dalle, alpha par sommet pour chacun des deux matériaux)."""
    gx, gy = np.gradient(H, P.BORD * 2 / (H.shape[0] - 1))
    pente = np.hypot(gx, gy)
    est_lave = ~np.isnan(lave)
    pres = est_lave.copy()
    for _ in range(3):                              # basalte sombre autour de la lave
        pres = pres | np.roll(pres, 1, 0) | np.roll(pres, -1, 0) | np.roll(pres, 1, 1) | np.roll(pres, -1, 1)
    taches = smooth(0.1, 0.55, fbm(X, -Y, 1300, 7, 3))
    roche = np.clip(smooth(0.45, 1.0, pente) + 0.12 * taches + 0.8 * pres, 0, 1) * (1 - 0.9 * route)   # roche violette quasi noire : pentes et abords de lave seulement
    a_sol = 255 * roche
    a_fal = 255 * (1 - smooth(0.55, 1.05, pente)) * (1 - pres)
    n = H.shape[0] // N_SOM
    mats = {}
    for i in range(n):
        for j in range(n):
            blk = pente[i * N_SOM:(i + 1) * N_SOM + 1, j * N_SOM:(j + 1) * N_SOM + 1]
            mats[i, j] = MAT_FALAISE if (blk > 0.95).mean() > 0.22 else MAT_SOL
    return mats, a_sol, a_fal


def dalle(vmf, x0, y0, taille, n, hauteur_de, alpha_de, mat, lm, base_z, ech=ECH_TEX):
    """Une dalle de déplacement (puissance POW) au-dessus d'un prisme nodraw de 8 u posé à base_z.
    hauteur_de(x, y) / alpha_de(x, y) : valeurs au sommet de coordonnées monde (x, y)."""
    pr = vmf.make_prism(Vec(x0, y0, base_z), Vec(x0 + taille, y0 + taille, base_z + 8), NODRAW)
    top = pr.top
    assert top.normal().z < -0.99 or top.normal().z > 0.99
    top.mat, top.lightmap = mat, lm
    uv(top, ech)
    p = [Vec(v) for v in top.planes]
    coins = [p[0], p[1], p[2], p[0] + p[2] - p[1]]
    k = min(range(4), key=lambda c: (round(coins[c].x), round(coins[c].y)))
    c = coins[k:] + coins[:k]
    assert n in (4, 8, 16)
    top.disp_power, top.disp_pos = {4: 2, 8: 3, 16: 4}[n], Vec(c[0])
    top._disp_verts = [DispVertex(x, y) for y in range(n + 1) for x in range(n + 1)]
    top.disp_allowed_vert = array("i", (-1,) * 10)
    for v in top._disp_verts:
        # ligne i le long de c0 -> c1, colonne j le long de c0 -> c3 (CCoreDispInfo ; vérifié avec une rampe dans Plumber)
        a = c[0] + (c[1] - c[0]) * (v.y / n)
        b = c[3] + (c[2] - c[3]) * (v.y / n)
        q = a + (b - a) * (v.x / n)
        d = hauteur_de(q.x, q.y) - (base_z + 8)
        v.normal, v.distance = Vec(0, 0, 1 if d >= 0 else -1), abs(d)
        v.alpha = max(0.0, min(255.0, alpha_de(q.x, q.y)))
    vmf.add_brush(pr.solid)


def terrain(vmf, H, mats, a_sol, a_fal):
    n = H.shape[0] // N_SOM
    pas = DALLE / N_SOM
    idx = lambda x, y: (int(round((x + P.BORD) / pas)), int(round((y + P.BORD) / pas)))
    for i in range(n):
        for j in range(n):
            x0, y0 = -P.BORD + i * DALLE, -P.BORD + j * DALLE
            mat = mats[i, j]
            A = a_sol if mat == MAT_SOL else a_fal
            m = max(abs(x0 + DALLE / 2), abs(y0 + DALLE / 2))
            dalle(vmf, x0, y0, DALLE, N_SOM, lambda x, y: H[idx(x, y)], lambda x, y: A[idx(x, y)], mat,
                  32 if m < 14500 else 64, P.BASE_Z)
    return n * n


# ------------------------------------------------------------------ lave
EPAISSEUR_LAVE = 384


def nappes(vmf, liste):
    """Dalles de lave (func_detail) + trigger_hurt juste au-dessus.
    Dalle épaisse de EPAISSEUR_LAVE (384 : plus que la plus haute marche entre deux niveaux, sinon vide sous la cascade) avec des côtés en lave : là où une terrasse de la coulée tombe sur la suivante,
    le côté visible forme une cascade de lave. Partout ailleurs les côtés sont enterrés sous les levées."""
    det = vmf.create_ent("func_detail")
    hurts = {}
    for x0, y0, x1, y1, niv in liste:
        pr = boite(vmf, x0, y0, niv - EPAISSEUR_LAVE, x1, y1, niv, MAT_LAVE, ent=det, ech=1.0)
        pr.bottom.mat = NODRAW
        for sd in pr.solid.sides:
            sd.lightmap = 128
        if niv not in hurts:          # un seul trigger_hurt par niveau de lave (plusieurs brushes)
            hurts[niv] = vmf.create_ent("trigger_hurt", targetname="or_lave", spawnflags=3, damage=60, damagecap=60,
                                        damagetype=8, damagemodel=0, nodmgforce=1, origin=f"0 0 {niv}")
        boite(vmf, x0, y0, niv - 64, x1, y1, niv + 24, TRIGGER, ent=hurts[niv])


def lumieres_lave(vmf, X, Y, lave, pas=1536):
    """Lueur orange répartie sur la lave (lumières précalculées, portée limitée)."""
    n = 0
    est = ~np.isnan(lave)
    cell = np.floor((X + P.BORD) / pas).astype(int) * 1000 + np.floor((Y + P.BORD) / pas).astype(int)
    vus = set()
    ii, jj = np.nonzero(est)
    # sommet de lave le plus proche du centre de chaque case
    for a, b in zip(ii, jj):
        c = cell[a, b]
        if c in vus:
            continue
        cx = -P.BORD + (c // 1000 + 0.5) * pas
        cy = -P.BORD + (c % 1000 + 0.5) * pas
        m = est & (cell == c)
        aa, bb = np.nonzero(m)
        k = np.argmin((X[aa, bb] - cx) ** 2 + (Y[aa, bb] - cy) ** 2)
        a2, b2 = aa[k], bb[k]
        vus.add(c)
        vmf.create_ent("light", origin=f"{X[a2, b2]:.0f} {Y[a2, b2]:.0f} {lave[a2, b2] + 140:.0f}",
                       _light="255 104 32 420", _fifty_percent_distance=520, _zero_percent_distance=1500,
                       _quadratic_attn=0, _linear_attn=1, _constant_attn=0)
        n += 1
    return n


# ------------------------------------------------------------------ coque, clip, visibilité
def coque(vmf):
    b, e = P.BORD, 16
    boite(vmf, -b - e, -b - e, P.BASE_Z - e, b + e, b + e, P.BASE_Z, NODRAW)
    boite(vmf, -b - e, -b - e, P.PLAFOND, b + e, b + e, P.PLAFOND + e, SKY)
    for x0, y0, x1, y1 in ((-b - e, -b, -b, b), (b, -b, b + e, b), (-b - e, -b - e, b + e, -b), (-b - e, b, b + e, b + e)):
        boite(vmf, x0, y0, P.BASE_Z, x1, y1, P.PLAFOND, SKY)
    J, e = P.JOUABLE, 32
    for x0, y0, x1, y1 in ((-J - e, -J - e, J + e, -J), (-J - e, J, J + e, J + e), (-J - e, -J, -J, J), (J, -J, J + e, J)):
        boite(vmf, x0, y0, P.BASE_Z + 8, x1, y1, P.PLAFOND, CLIP)


Z_VISCLUSTER = 3328


def blocs_sous_relief(vmf, H):
    """Blocs nodraw world sous le relief (un par dalle, fusionnés en bandes) : ils cachent ce qui est derrière."""
    n = H.shape[0] // N_SOM
    tops = np.zeros((n, n), int)
    for i in range(n):
        for j in range(n):
            mn = H[i * N_SOM:(i + 1) * N_SOM + 1, j * N_SOM:(j + 1) * N_SOM + 1].min()
            tops[i, j] = min(int((mn - 48) // 128 * 128), Z_VISCLUSTER - 128)
    nb = 0
    for j in range(n):
        i = 0
        while i < n:
            t = tops[i, j]
            k = i
            while k + 1 < n and tops[k + 1, j] == t:
                k += 1
            if t > P.BASE_Z + 8 + 128:
                boite(vmf, -P.BORD + i * DALLE, -P.BORD + j * DALLE, P.BASE_Z + 8,
                      -P.BORD + (k + 1) * DALLE, -P.BORD + (j + 1) * DALLE, t, NODRAW)
                nb += 1
            i = k + 1
    vc = vmf.create_ent("func_viscluster")
    boite(vmf, -P.BORD, -P.BORD, Z_VISCLUSTER, P.BORD, P.BORD, P.PLAFOND, TRIGGER, ent=vc)
    return nb
