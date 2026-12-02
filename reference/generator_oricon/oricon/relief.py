"""Relief de toute la planète (vectorisé) et nappes de lave.

hauteurs(WX, WY) -> dict(h, lave, route, nappes)
  h      : altitude du sol (u)
  lave   : niveau de lave au-dessus du sommet (NaN = pas de lave)
  route  : poids 0..1 de la route (terre battue)
  nappes : liste de (x0, y0, x1, y1, niveau) en coordonnées monde, calées sur la grille des sommets

Principe de la lave : une nappe = un brush plat au niveau L. Dans son rectangle, tout sommet qui n'est pas de la lave
est relevé à L+32 au moins (levées de lave) ; les sommets de lave sont creusés à L-64. La nappe n'est donc visible
que là où il y a de la lave, et ses bords sont toujours enterrés.
"""
import math
import numpy as np
from . import plan as P
from .outils import (fbm, crete, smooth, lerp, dist_segment, dist_polyligne, sdf_polygone, sdf_ellipse, sdf_rect,
                     reechantillonne, longueur)

PAS = 62                      # espacement des sommets du terrain (992 / 16)
LEVEE, CREUX = 32, 64


def cale_bas(v):
    return -P.BORD + math.floor((v + P.BORD) / PAS) * PAS


def cale_haut(v):
    return -P.BORD + math.ceil((v + P.BORD) / PAS) * PAS


def rect_monde(px0, py0, px1, py1, marge=0):
    """Rectangle plan -> rectangle monde calé sur les sommets, borné au terrain."""
    x0, x1 = px0 - marge, px1 + marge
    y0, y1 = -py1 - marge, -py0 + marge
    b = P.BORD
    return (max(-b, cale_bas(x0)), max(-b, cale_bas(y0)), min(b, cale_haut(x1)), min(b, cale_haut(y1)))


def dans(WX, WY, r):
    return (WX >= r[0]) & (WX <= r[2]) & (WY >= r[1]) & (WY <= r[3])


def terrasses_coulee():
    """Découpe la coulée en terrasses : [(points plan, rectangle monde, niveau)]."""
    pts = reechantillonne(P.COULEE, 120)
    n = P.COULEE_TERRASSES
    L = longueur(pts)
    niveaux = np.linspace(P.LAVE_DOUVE, P.LAVE_MER, n)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff([p[0] for p in pts]), np.diff([p[1] for p in pts])))])
    out = []
    for k in range(n):
        idx = [i for i in range(len(pts)) if L * k / n - 1 <= s[i] <= L * (k + 1) / n + 1]
        # tronçons de ~360 u : de petits rectangles qui collent au chenal (levées étroites, pas de plateaux carrés)
        for a in range(0, len(idx) - 1, 3):
            seg = [pts[i] for i in idx[a:a + 4]]
            xs, ys = [p[0] for p in seg], [p[1] for p in seg]
            r = rect_monde(min(xs), min(ys), max(xs), max(ys), marge=P.COULEE_LARGEUR + 70)
            out.append((seg, r, float(round(niveaux[k]))))
    return out


TERRASSES = terrasses_coulee()


def _sillon(px, py):
    s = P.SILLON
    a = math.radians(s["angle"])
    dx, dy = px - s["c"][0], py - s["c"][1]
    u = math.cos(a) * dx + math.sin(a) * dy
    v = -math.sin(a) * dx + math.cos(a) * dy
    return u, v


def hauteurs(WX, WY, avec_nappes=True):
    px, py = WX, -WY
    r = np.hypot(px, py)
    # coordonnées déformées : les formes du plan (plateaux, crêtes, failles) perdent leurs bords droits
    qx = px + 1100 * fbm(px, py, 5200, 301, 3)
    qy = py + 1100 * fbm(px, py, 5200, 302, 3)
    ang_x, ang_y = 3000 * px / np.maximum(r, 1), 3000 * py / np.maximum(r, 1)
    r_w = r * (1 + 0.05 * fbm(ang_x, ang_y, 1400, 304, 3))        # bord du cratère irrégulier

    # --- 1. sol de base : ondulations douces + modelé fin
    base = 70 * fbm(px, py, 2600, 3, 3)
    h = base + 30 * fbm(px, py, 700, 5, 3)

    # --- 2. crêtes de secteur (arêtes rocheuses, plus basses côté volcan)
    for k, (a, b) in enumerate(P.CRETES):
        d, t = dist_segment(qx, qy, a, b)
        d = d * (1 + 0.35 * fbm(px, py, 1800, 45 + k, 3))
        prof = np.clip(1 - d / 1300, 0, 1) ** 1.6
        haut = 2300 * (0.8 + 0.2 * fbm(px, py, 3000, 40 + k, 2)) * (0.35 + 0.65 * smooth(0, 0.18, t))
        h = h + haut * prof + 520 * crete(px, py, 900, 50 + k, 3) * prof

    # --- 3. montagnes du bord (sauf côté mer, la lave continue dans le ciel 3D)
    sdf_mer = sdf_polygone(px, py, P.mer()) + 260 * fbm(px, py, 1600, 11, 3)
    m = np.maximum(np.abs(px), np.abs(py))
    terre = smooth(-800, 1500, sdf_mer)
    h = h + (3300 * (0.75 + 0.25 * fbm(px, py, 2200, 13, 3)) + 600 * crete(px, py, 1100, 14, 3)) \
        * smooth(13900 + 1300 * fbm(px, py, 3000, 15, 3), P.BORD, np.maximum(np.abs(qx), np.abs(qy))) * terre

    # --- 4. caldeira : cône, crête, cratère, douve, rampes
    C = P.CALDEIRA
    cone = P.Z_BORD_CRATERE * np.clip((C["r_cone"] * (1 + 0.12 * fbm(ang_x, ang_y, 900, 305, 3)) - r_w)
                                      / (C["r_cone"] - C["r_bord"]), 0, 1) ** 1.5
    ravines = 0.86 + 0.14 * crete(px, py, 1500, 21, 2) + 0.03 * fbm(px, py, 400, 24, 2)
    h_ext = h + cone * ravines
    rim = base + P.Z_BORD_CRATERE * (0.86 + 0.14 * crete(px, py, 1500, 21, 2) + 0.03 * fbm(px, py, 400, 24, 2))
    h_int = P.Z_CRATERE + 15 * fbm(px, py, 400, 22, 2) + (rim - P.Z_CRATERE) * smooth(C["r_fond"], C["r_bord"], r_w)
    h = np.where(r_w < C["r_bord"], h_int, h_ext)
    w_rampes = np.zeros_like(h)
    for ux, uy in P.RAMPES:
        t = px * ux + py * uy
        s = np.abs(px * uy - py * ux)
        z = np.where(t < C["r_bord"],
                     P.Z_CRATERE + (P.Z_RAMPE_HAUT - P.Z_CRATERE) * smooth(1800, C["r_bord"], t),
                     P.Z_RAMPE_HAUT * np.clip((6400 - t) / (6400 - C["r_bord"]), 0, 1)
                     + base * smooth(C["r_bord"], 6400, t))
        larg = np.where(t < C["r_bord"], smooth(420, 256, s), smooth(760, 256, s))
        w = larg * smooth(1700, 1850, t) * smooth(6900, 6400, t)
        h = lerp(h, z, w)
        w_rampes = np.maximum(w_rampes, w)

    lave = np.full(h.shape, np.nan)
    douve = (np.abs(r - sum(C["douve"]) / 2) < (C["douve"][1] - C["douve"][0]) / 2 + 25 * fbm(px, py, 300, 23, 2)) \
        & (w_rampes < 0.5)
    lave = np.where(douve, P.LAVE_DOUVE, lave)

    # --- 5. régions aplanies
    def aplanit(sdf, cible, plume):
        nonlocal h
        h = lerp(h, cible, smooth(plume, 0, sdf))

    aplanit(sdf_rect(qx, qy, *P.ATTERRISSAGE, r=1400), P.Z_PLATEAU + 14 * fbm(px, py, 900, 31, 2), 1000)
    aplanit(sdf_rect(qx, qy, *P.AVANT_POSTE, r=1200), P.Z_PLAINE + 8 * fbm(px, py, 900, 32, 2), 700)
    aplanit(sdf_polygone(qx, qy, P.OBSIDIENNE) + 300 * fbm(px, py, 1500, 33, 2),
            P.Z_PLATEAU + 180 * fbm(px, py, 1400, 34, 3) + 120 * crete(px, py, 500, 35, 3), 1400)
    sdf_mine = sdf_rect(qx, qy, *P.MINES, r=1300) + 250 * fbm(px, py, 900, 37, 3)
    h = lerp(h, -384 + 10 * fbm(px, py, 500, 36, 2), smooth(0, 700, -sdf_mine))

    # --- 6. route circulaire (terre battue, taille des cols dans les crêtes)
    r_route = P.ROUTE_R + 900 * fbm(ang_x, ang_y, 2600, 303, 3)
    w_route = smooth(430, 230, np.abs(r - r_route)) * (1 - w_rampes)
    h = lerp(h, base, w_route)

    # --- 7. Grande Fracture
    _, s_riv = dist_polyligne(px, py, P.RIVIERE)
    L_riv = longueur(P.RIVIERE)
    depuis_pointe = L_riv - s_riv
    profond = 0.15 + 0.85 * smooth(0, 3200, depuis_pointe)
    # les canyons se referment avant le bord de la map (sinon on voit le relief du ciel 3D coupé au bout)
    ferme = smooth(P.BORD - 700, P.BORD - 3400, np.maximum(np.abs(px), np.abs(py)) + 500 * fbm(px, py, 1500, 46, 2))
    sdf_f = sdf_polygone(qx, qy, P.FAILLE) + 240 * fbm(px, py, 800, 41, 3)
    fond = P.Z_FOND_FAILLE + 60 * fbm(px, py, 600, 42, 3)
    # la route circulaire franchit la tête de la faille sur un pont de roche (sinon descente à plus de 45°)
    h = lerp(h, lerp(h, fond, profond), smooth(0, 420, -sdf_f) * (1 - smooth(0.35, 0.9, w_route)) * ferme)
    sdf_c = sdf_polygone(qx, qy, P.FAILLE_NORD) + 200 * fbm(px, py, 700, 43, 3)
    h = np.minimum(h, lerp(h, P.Z_FOND_CANYON + 50 * fbm(px, py, 500, 44, 2), smooth(0, 320, -sdf_c) * ferme))
    d_riv, _ = dist_polyligne(px, py, P.RIVIERE)
    riviere = (d_riv < 160 + 40 * fbm(px, py, 400, 45, 2)) & (depuis_pointe > 2400) & (sdf_f < -200) & (ferme > 0.97)
    lave = np.where(riviere, P.LAVE_FAILLE, lave)

    # --- 8. sillon du croiseur écrasé
    u, v = _sillon(px, py)
    s = P.SILLON
    long_ = smooth(s["L"] + 400, s["L"] - 200, np.abs(u))
    h = h - 260 * smooth(s["l"] + 100, s["l"] - 250, np.abs(v)) * long_ * (0.6 + 0.4 * smooth(s["L"], -s["L"], u))
    h = h + 240 * np.exp(-((np.abs(v) - s["l"] - 250) / 260) ** 2) * long_
    h = h + 420 * np.exp(-((u + s["L"] + 300) / 400) ** 2) * smooth(s["l"] + 300, 0, np.abs(v))

    # --- 9. mer de lave, îles, chaussées de basalte
    h = np.where(sdf_mer < 0, -330 + 12 * fbm(px, py, 500, 51, 2), lerp(-200, h, smooth(0, 700, sdf_mer)))
    for k, (forme, prm, z, rug) in enumerate(P.ILES):
        # déformation locale : côtes découpées, ni ovales parfaits ni coins de rectangle
        ix = px + 650 * fbm(px, py, 2400, 110 + k, 3)
        iy = py + 650 * fbm(px, py, 2400, 120 + k, 3)
        sdf_i = (sdf_ellipse(ix, iy, *prm) if forme == "ellipse" else sdf_rect(ix, iy, *prm, r=1100)) \
            + 420 * fbm(px, py, 1500, 60 + k, 3) + 150 * fbm(px, py, 500, 65 + k, 2) \
            + 160 * crete(px, py, 900, 130 + k, 2)
        cible = z + rug * crete(px, py, 700, 70 + k, 3)
        h = lerp(h, cible, smooth(450, 0, sdf_i))
    for k, (a, b) in enumerate(P.CHAUSSEES):
        d, _ = dist_segment(px, py, a, b)
        d = d + 140 * fbm(px, py, 900, 80 + k, 2)
        w = smooth(400, 220, d)
        h = h + np.maximum(0, 48 + 20 * fbm(px, py, 250, 90 + k, 2) - h) * w
    lave = np.where((sdf_mer < 0) & (h < -300), P.LAVE_MER, lave)

    # --- 10. bassin de lave des mines (deux lobes autour de l'îlot du sceau, pont de roche au milieu)
    B = P.MINE_BASSIN
    bassin = (sdf_ellipse(px, py, *B["c"], B["rx"], B["ry"]) + 40 * fbm(px, py, 300, 95, 2) < 0) \
        & (np.abs(py - B["c"][1]) > B["pont"]) & (np.hypot(px - B["c"][0], py - B["c"][1]) > B["ilot"])
    lave = np.where(bassin, P.LAVE_MINE, lave)

    # --- 11. coulée en terrasses (chenal ; la route passe au-dessus sur une levée)
    d_c, _ = dist_polyligne(px, py, reechantillonne(P.COULEE, 120))
    chenal = (d_c < P.COULEE_LARGEUR + 35 * fbm(px, py, 300, 96, 2)) & (w_route < 0.3)
    deja = np.zeros(h.shape, bool)
    prec = float(P.LAVE_DOUVE)
    for seg, rr, _ in TERRASSES:
        m_ = dans(WX, WY, rr) & ~deja
        deja |= dans(WX, WY, rr)
        if not (m_ & chenal).any():
            continue
        # niveau calé sous le terrain du tronçon (chenal creusé, pas perché), toujours en descente vers la mer
        niv = math.floor((np.percentile(h[m_ & chenal], 20) - 96) / 16) * 16
        niv = max(float(P.LAVE_MER), min(prec, niv))
        prec = niv
        lave = np.where(m_ & chenal, niv, lave)
        # bosse de la route au-dessus du chenal
        dr, _ = dist_polyligne(px, py, seg)            # bosse le long du chenal, pas du rectangle
        h = np.where(w_route > 0, np.maximum(h, lerp(h, niv + 48, smooth(700, P.COULEE_LARGEUR, dr) * w_route)), h)

    # --- 12. modelé fin (hors lave et route), puis falaises adoucies (plus de dents de scie sur la grille de 62)
    h = h + 14 * fbm(px, py, 220, 99, 2) * (1 - w_route)
    h_route = h
    h = lisse_falaises(h)
    # le lissage déborde sur la chaussée là où elle taille une crête (montée à plus de 45°) : chaussée reprise
    h = lerp(h, h_route, smooth(0.6, 0.95, w_route))

    nappes = []
    if avec_nappes:
        h, nappes = applique_nappes(h, lave)
    return dict(h=h, lave=lave, route=w_route, rampes=w_rampes, nappes=nappes)


def _voisins(a, f, remplissage):
    """f appliqué à a et à ses 8 voisins (bords remplis)."""
    p = np.pad(a, 1, constant_values=remplissage)
    n0, n1 = a.shape
    return [p[1 + di:1 + di + n0, 1 + dj:1 + dj + n1] for di in (-1, 0, 1) for dj in (-1, 0, 1)]


TALUS = 2.0                    # pente max après érosion (63°) : au-delà, la grille de 62 crénelle les parois


def lisse_falaises(h, passes=110, talus=TALUS):
    """Érosion thermique : là où la pente dépasse `talus`, de la matière glisse du sommet vers le voisin plus bas.
    Les parois restent raides mais n'ont plus de marches de centaines d'unités entre deux sommets (dents de scie)."""
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
    n0, n1 = h.shape
    for _ in range(passes):
        p = np.pad(h, 1, mode="edge")
        delta = np.zeros_like(h)
        for di, dj in dirs:
            voisin = p[1 + di:1 + di + n0, 1 + dj:1 + dj + n1]
            exces = np.maximum(0.0, h - voisin - talus * PAS * math.hypot(di, dj))
            t = exces * 0.09                          # 8 voisins : < 1/2 de l'excès au total, stable
            delta -= t
            # ce qui part vers (di, dj) arrive chez ce voisin
            arr = np.zeros((n0 + 2, n1 + 2))
            arr[1 + di:1 + di + n0, 1 + dj:1 + dj + n1] = t
            delta += arr[1:-1, 1:-1]
        h = h + delta
    return h


PENTE_LEVEE = 0.75             # pente extérieure des levées de lave (u par u)


def fusion(m):
    """Masque de cases -> rectangles (i0, j0, i1, j1) inclusifs : bandes le long de j fusionnées le long de i."""
    out, actifs = [], {}
    for i in range(m.shape[0] + 1):
        runs = set()
        if i < m.shape[0]:
            ligne = np.concatenate([[False], m[i], [False]])
            d = np.flatnonzero(np.diff(ligne.astype(np.int8)))
            runs = {(int(a), int(b) - 1) for a, b in zip(d[::2], d[1::2])}
        for r in list(actifs):
            if r not in runs:
                out.append((actifs.pop(r), r[0], i - 1, r[1]))
        for r in runs:
            actifs.setdefault(r, i)
    return out


def applique_nappes(h, lave):
    """Nappes de lave qui suivent la lave case par case (cases de 62 entre sommets) au lieu de grands rectangles.
    Une case prend le niveau le plus haut de ses coins de lave. Les sommets de terre qui touchent une case sont
    relevés à niveau + LEVEE (la dalle passe sous le sol), puis la levée descend en pente douce : plus de plateaux
    carrés autour de la lave. Les sommets de lave sont creusés à lave - CREUX."""
    L = np.nan_to_num(lave, nan=-1e9)
    case = np.maximum.reduce([L[:-1, :-1], L[1:, :-1], L[:-1, 1:], L[1:, 1:]])
    nappes = []
    for niv in np.unique(case[case > -1e8]):
        for i0, j0, i1, j1 in fusion(case == niv):
            nappes.append((-P.BORD + i0 * PAS, -P.BORD + j0 * PAS, -P.BORD + (i1 + 1) * PAS, -P.BORD + (j1 + 1) * PAS,
                           float(niv)))
    # niveau exigé à chaque sommet = case de lave la plus haute qui le touche
    pc = np.pad(case, 1, constant_values=-1e9)
    n = h.shape[0]
    exige = np.maximum.reduce([pc[a:a + n, b:b + n] for a in (0, 1) for b in (0, 1)])
    terre = np.isnan(lave)
    R = np.where(terre & (exige > -1e8), exige + LEVEE, -1e9)
    pas_d = [PAS * math.hypot(di, dj) * PENTE_LEVEE for di in (-1, 0, 1) for dj in (-1, 0, 1)]
    for _ in range(24):                                   # talus : chanfrein propagé vers l'extérieur
        R = np.maximum.reduce([v - d for v, d in zip(_voisins(R, None, -1e9), pas_d)])
    h = np.where(terre, np.maximum(h, R), np.minimum(h, lave - CREUX))
    return h, nappes
