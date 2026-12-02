"""Cherche les trous et défauts visibles du relief et des props, sans compiler.

PYTHONIOENCODING=utf8 python -P tools/trous.py

1. Marches de lave : deux dalles voisines dont l'écart de niveau dépasse l'épaisseur de la dalle haute
   -> vide visible sous la cascade.
2. Bord de lave : sommet de terre voisin d'une case de lave plus bas que la surface -> on voit le côté de la dalle.
3. Props en l'air : sol plus bas que le dessous du prop de plus de 64 sous un coin de l'empreinte
   (posés « moy », roches) ou prop enterré au-delà de 60 % de sa hauteur.
4. Spawns : dans le sol ou en l'air.
5. Pentes infranchissables sur la chaussée elle-même (poids de route > 0,95, marche > 45°) ; les talus des cols sont des parois.
"""
import sys, json, math
from pathlib import Path
import numpy as np
from srctools import Keyvalues, Vec
from srctools.vmf import VMF

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "generator"))
from oricon import plan as P, relief, geo
from oricon.batiments import GROTTE
from oricon.relief import PAS


def main():
    n = int(round(2 * P.BORD / PAS)) + 1
    ax = -P.BORD + PAS * np.arange(n)
    X, Y = np.meshgrid(ax, ax, indexing="ij")
    R = relief.hauteurs(X, Y)
    H, lave, route = R["h"], R["lave"], R["route"]
    rapport = {}

    # 1-2. lave
    L = np.nan_to_num(lave, nan=-1e9)
    case = np.maximum.reduce([L[:-1, :-1], L[1:, :-1], L[:-1, 1:], L[1:, 1:]])
    marches = []
    for di, dj in ((1, 0), (0, 1)):
        a, b = case[:case.shape[0] - di, :case.shape[1] - dj], case[di:, dj:]
        m = (a > -1e8) & (b > -1e8) & (np.abs(a - b) > geo.EPAISSEUR_LAVE - 32)
        for i, j in zip(*np.nonzero(m)):
            marches.append((round(float(X[i, j])), round(float(Y[i, j])), round(float(abs(a[i, j] - b[i, j])))))
    rapport["marches_lave_trop_hautes"] = marches[:40]
    rapport["nb_marches_lave"] = len(marches)
    pc = np.pad(case, 1, constant_values=-1e9)
    exige = np.maximum.reduce([pc[a:a + n, b:b + n] for a in (0, 1) for b in (0, 1)])
    terre = np.isnan(lave)
    bas = terre & (exige > -1e8) & (H < exige + 8)
    rapport["bords_lave_sous_surface"] = [(round(float(X[i, j])), round(float(Y[i, j])), round(float(exige[i, j] - H[i, j])))
                                         for i, j in list(zip(*np.nonzero(bas)))[:40]]
    rapport["nb_bords_lave_sous_surface"] = int(bas.sum())

    # 3-4. props et spawns (lus dans le VMF)
    with open(RACINE / "maps_src" / "oricon_test.vmf", encoding="utf8") as f:
        vmf = VMF.parse(Keyvalues.parse(f))
    cat = json.loads((RACINE / "build" / "catalogue_modeles.json").read_text(encoding="utf8"))

    def sol(x, y):
        fx, fy = (x + P.BORD) / PAS, (y + P.BORD) / PAS
        i, j = min(n - 2, max(0, int(fx))), min(n - 2, max(0, int(fy)))
        tx, ty = fx - i, fy - j
        return (H[i, j] * (1 - tx) * (1 - ty) + H[i + 1, j] * tx * (1 - ty) + H[i, j + 1] * (1 - tx) * ty
                + H[i + 1, j + 1] * tx * ty)

    en_lair, enterres = [], []
    gx_, gy_ = P.monde(*GROTTE["c"])
    dans_grotte = lambda o: abs(o.x - gx_) < GROTTE["L"] / 2 + 320 and abs(o.y - gy_) < GROTTE["W"] / 2 + 80
    tous = [e for cls in ("prop_static", "prop_dynamic") for e in vmf.by_class[cls]]
    pos = [Vec.from_str(e["origin"]) for e in tous]
    for cls in ("prop_static", "prop_dynamic"):
        for e in vmf.by_class[cls]:
            m = e["model"]
            c = cat[m]
            mn, mx = Vec(*c.get("reel_min", c["min"])), Vec(*c.get("reel_max", c["max"]))
            o = Vec.from_str(e["origin"])
            pitch, yaw, roll = (float(v) for v in e["angles"].split())
            if abs(pitch) > 36 or abs(roll) > 36:
                continue                       # épaves très inclinées : contrôlées à l'œil
            cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            sp, cp = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
            sr, cr = math.sin(math.radians(roll)), math.cos(math.radians(roll))
            rz = lambda u, v, w: -sp * u + sr * cp * v + cr * cp * w
            ecarts, hs = [], []
            for u in (mn.x * 0.8, 0, mx.x * 0.8):
                for v in (mn.y * 0.8, 0, mx.y * 0.8):
                    h = sol(o.x + u * cy - v * sy, o.y + u * sy + v * cy)
                    hs.append(h)
                    ecarts.append(o.z + rz(u, v, mn.z) - h)        # > 0 : dessous du prop au-dessus du sol
            bas_z = o.z + min(rz(u, v, mn.z) for u in (mn.x, mx.x) for v in (mn.y, mx.y))
            vide = max(ecarts)
            haut = mx.z - mn.z
            nom = m.split("/")[-1]
            empile = any(abs(q.x - o.x) < 200 and abs(q.y - o.y) < 200 and q.z < o.z - 100 for q in pos)
            if dans_grotte(o):
                continue                       # sol et toit de la grotte en brushes : contrôlés à l'œil
            if vide > 64 and not empile:          # (étage d'une aiguille posé sur la roche du dessous : normal)
                en_lair.append((nom, round(o.x), round(o.y), round(vide)))
            roche = "anaxes" in nom or "rock_wall" in nom or "landeplattform" in nom     # affleurements et aires d'atterrissage : voulu
            if not roche and max(hs) - bas_z > 0.6 * haut and haut > 150:
                enterres.append((nom, round(o.x), round(o.y), round(max(hs) - bas_z), round(haut)))
    rapport["props_en_lair"] = en_lair
    rapport["props_trop_enterres"] = enterres

    sp = []
    for e in vmf.by_class["info_player_start"] | vmf.by_class["info_player_teamspawn"]:
        o = Vec.from_str(e["origin"])
        d = o.z - sol(o.x, o.y)
        if d < 0 or d > 48:
            sp.append((round(o.x), round(o.y), round(d)))
    rapport["spawns_mal_places"] = sp

    # 5. routes : marche infranchissable
    gx = np.abs(np.diff(H, axis=0)) / PAS
    gy = np.abs(np.diff(H, axis=1)) / PAS
    rx = (route[:-1, :] > 0.95) & (route[1:, :] > 0.95) & (gx > 1.0)
    ry = (route[:, :-1] > 0.95) & (route[:, 1:] > 0.95) & (gy > 1.0)
    rapport["nb_routes_trop_raides"] = int(rx.sum() + ry.sum())
    rapport["routes_trop_raides"] = [(round(float(X[i, j])), round(float(Y[i, j]))) for i, j in
                                     list(zip(*np.nonzero(rx))) + list(zip(*np.nonzero(ry)))][:40]

    out = RACINE / "build" / "trous.json"
    out.write_text(json.dumps(rapport, indent=1), encoding="utf8")
    for k, v in rapport.items():
        print(k, ":", v if isinstance(v, int) else len(v))


if __name__ == "__main__":
    main()
