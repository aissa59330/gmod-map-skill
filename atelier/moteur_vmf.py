"""Moteur « map .vmf » de l'Atelier : pour une map qui n'a pas de générateur à elle.

    python moteur_vmf.py <dossier du projet>

Lit le .vmf d'origine du projet (clé « source » de atelier.json), qui n'est JAMAIS modifié, applique les retouches
de l'éditeur (objets déplacés / tournés / supprimés, objets ajoutés) et écrit :
  - la copie retouchée (clé « vmf », celle qu'on compile),
  - <objets> : props de la map + catalogue pour l'éditeur,
  - <relief> : hauteur du sol (pour poser les objets), calculée depuis les brushes et les déplacements.
Les objets de la map sont identifiés « ent:<id Hammer> ».
"""
import json, math, struct, sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import reglages as RG  # noqa: E402
import morceau as MC  # noqa: E402
from srctools.vmf import VMF  # noqa: E402

PROPS = ("prop_static", "prop_dynamic", "prop_dynamic_override", "prop_physics", "prop_physics_multiplayer",
         "prop_physics_override")
OUTILS = ("tools/toolsskybox", "tools/toolsskybox2d", "tools/toolsclip", "tools/toolsplayerclip", "tools/toolsnpcclip",
          "tools/toolstrigger", "tools/toolshint", "tools/toolsskip", "tools/toolsareaportal", "tools/toolsinvisible",
          "tools/toolsblock_los", "tools/toolsfog", "tools/toolsoccluder", "tools/toolsorigin", "tools/toolsblocklight")


# ---------------------------------------------------------------- taille des modèles (contenu du projet + jeux de Gmod)
class Modeles:
    def __init__(self, contenus):
        from srctools.filesys import FileSystemChain, RawFileSystem, VPKFileSystem
        self.fs = FileSystemChain()
        for c in contenus:
            if Path(c).is_dir():
                self.fs.add_sys(RawFileSystem(str(c)))
        g = RG.reglages()["gmod"]
        if g:
            g = Path(g)
            self.fs.add_sys(RawFileSystem(str(g / "garrysmod")))
            for v in [g / "garrysmod" / "garrysmod_dir.vpk"] + sorted((g / "sourceengine").glob("*_dir.vpk")):
                if v.exists() and "sound" not in v.name:
                    try:
                        self.fs.add_sys(VPKFileSystem(str(v)))
                    except Exception:
                        pass
        self.cache = {}

    def boite(self, chemin):
        """(min, max) du modèle, ou None s'il est introuvable."""
        chemin = chemin.replace("\\", "/").lower()
        if chemin not in self.cache:
            try:
                with self.fs.open_bin(chemin) as h:
                    d = h.read(160)
                if d[:4] != b"IDST":
                    raise ValueError
                hmin, hmax = struct.unpack_from("<3f", d, 104), struct.unpack_from("<3f", d, 116)
                vmin, vmax = struct.unpack_from("<3f", d, 128), struct.unpack_from("<3f", d, 140)
                self.cache[chemin] = (vmin, vmax) if any(vmin) or any(vmax) else (hmin, hmax)
            except Exception:
                self.cache[chemin] = None
        return self.cache[chemin]


# ---------------------------------------------------------------- relief (hauteur du sol)
def _outil(side):
    return side.mat.lower().replace("\\", "/") in OUTILS


def _points_disp(side, solide):
    """Positions monde des sommets d'un déplacement posé sur une face horizontale vers le haut (cas du terrain)."""
    bb_min, bb_max = solide.get_bbox()
    z = bb_max.z
    coins = [(bb_min.x, bb_min.y), (bb_min.x, bb_max.y), (bb_max.x, bb_max.y), (bb_max.x, bb_min.y)]  # sens horaire vu du dessus
    sp = side.disp_pos
    d0 = min(range(4), key=lambda i: (coins[i][0] - sp.x) ** 2 + (coins[i][1] - sp.y) ** 2)
    p = [coins[(d0 + i) % 4] for i in range(4)]
    n = side.disp_size
    pts = []
    for v in side._disp_verts:
        i, j = v.y / (n - 1), v.x / (n - 1)
        e0 = (p[0][0] + (p[1][0] - p[0][0]) * i, p[0][1] + (p[1][1] - p[0][1]) * i)
        e1 = (p[3][0] + (p[2][0] - p[3][0]) * i, p[3][1] + (p[2][1] - p[3][1]) * i)
        x = e0[0] + (e1[0] - e0[0]) * j + v.normal.x * v.distance + v.offset.x
        y = e0[1] + (e1[1] - e0[1]) * j + v.normal.y * v.distance + v.offset.y
        h = z + v.normal.z * v.distance + v.offset.z + (side.disp_elevation or 0)
        pts.append((x, y, h))
    return pts


def relief(vmf):
    """Grille n×n de hauteurs : le dessus du déplacement s'il y en a un, sinon le dessus du plus bas des brushes
    (le sol) ; les brushes d'outils (ciel, clip, trigger…) sont ignorés."""
    solides = list(vmf.brushes)
    for e in vmf.by_class["func_detail"]:
        solides += list(e.solids)
    boites, disps = [], []
    lim = 512
    for s in solides:
        faces = list(s.sides)
        if all(_outil(f) for f in faces):
            continue
        mn, mx = s.get_bbox()
        lim = max(lim, abs(mn.x), abs(mx.x), abs(mn.y), abs(mx.y))
        boites.append((mn.x, mn.y, mx.x, mx.y, mx.z))
        for f in faces:
            if f.is_disp and f.normal().z < -0.7:          # srctools : normale vers l'intérieur du brush
                try:
                    disps.append(_points_disp(f, s))
                except Exception:
                    pass
    bord = min(16384.0, math.ceil(lim / 512) * 512)
    n = 257
    pas = 2 * bord / (n - 1)
    H = [None] * (n * n)
    ind = lambda v: (v + bord) / pas
    for (x0, y0, x1, y1, z) in boites:
        for i in range(max(0, math.ceil(ind(x0))), min(n - 1, math.floor(ind(x1))) + 1):
            for j in range(max(0, math.ceil(ind(y0))), min(n - 1, math.floor(ind(y1))) + 1):
                k = i * n + j
                if H[k] is None or z < H[k]:
                    H[k] = z
    D = [None] * (n * n)
    for pts in disps:            # chaque sommet de déplacement marque la case la plus proche (on garde le plus haut)
        for x, y, z in pts:
            i, j = round(ind(x)), round(ind(y))
            if 0 <= i < n and 0 <= j < n:
                k = i * n + j
                D[k] = z if D[k] is None else max(D[k], z)
    if any(v is not None for v in D):   # bouche les trous entre les sommets (déplacements plus espacés que la grille)
        for _ in range(4):
            D2 = list(D)
            for i in range(n):
                for j in range(n):
                    if D[i * n + j] is None:
                        vois = [D[a * n + b] for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1))
                                if 0 <= a < n and 0 <= b < n and D[a * n + b] is not None]
                        if len(vois) >= 2:
                            D2[i * n + j] = sum(vois) / len(vois)
            D = D2
    for k in range(n * n):
        if D[k] is not None:
            H[k] = D[k]
    defaut = min((h for h in H if h is not None), default=0.0)
    H = [defaut if h is None else h for h in H]
    return n, pas, bord, H


def ecrit_relief(chemin, n, pas, bord, H):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "wb") as f:
        f.write(struct.pack("<i2f", n, pas, bord))
        f.write(struct.pack(f"<{n * n}f", *H))
        f.write(bytes(n * n) * 2)          # pas de lave ni de route


class Sol:
    def __init__(self, n, pas, bord, H):
        self.n, self.pas, self.bord, self.H = n, pas, bord, H

    def __call__(self, x, y):
        n, pas, bord, H = self.n, self.pas, self.bord, self.H
        fx, fy = (x + bord) / pas, (y + bord) / pas
        i, j = min(n - 2, max(0, math.floor(fx))), min(n - 2, max(0, math.floor(fy)))
        tx, ty = min(1, max(0, fx - i)), min(1, max(0, fy - j))
        return (H[i * n + j] * (1 - tx) * (1 - ty) + H[(i + 1) * n + j] * tx * (1 - ty)
                + H[i * n + j + 1] * (1 - tx) * ty + H[(i + 1) * n + j + 1] * tx * ty)


# ---------------------------------------------------------------- catalogue et objets
def nom_court(chemin, pris):
    base = "".join(c if c.isalnum() else "_" for c in Path(chemin).stem.lower()).strip("_") or "modele"
    nom, i = base, 2
    while nom in pris and pris[nom] != chemin:
        nom, i = f"{base}_{i}", i + 1
    return nom


def categorie(mn, mx):
    t = max(mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2])
    return "batiment" if t >= 400 else "petit"


def coins(c, x, y, yaw):
    a = math.radians(yaw)
    co, si = math.cos(a), math.sin(a)
    pts = [(c["mn"][0], c["mn"][1]), (c["mx"][0], c["mn"][1]), (c["mx"][0], c["mx"][1]), (c["mn"][0], c["mx"][1]),
           ((c["mn"][0] + c["mx"][0]) / 2, (c["mn"][1] + c["mx"][1]) / 2)]
    return [(x + u * co - v * si, y + u * si + v * co) for u, v in pts]


def main(dossier):
    racine = Path(dossier).resolve()
    pj = json.loads((racine / "atelier.json").read_text(encoding="utf8"))
    r = lambda cle, defaut: (racine / pj.get(cle, defaut)).resolve()
    f_source, f_sortie = r("source", "carte.vmf"), r("vmf", "build/carte.vmf")
    f_ret, f_obj, f_rel = r("retouches", "atelier_retouches.json"), r("objets", "build/editeur_objets.json"), \
        r("relief", "build/editeur_relief.bin")
    contenus = [(racine / c).resolve() for c in pj.get("contenu", [])]
    R = json.loads(f_ret.read_text(encoding="utf8")) if f_ret.exists() else {}
    for cle, vide in (("objets", {}), ("ajouts", []), ("modeles", {})):
        R.setdefault(cle, vide)

    print(f"lecture de {f_source.name}…")
    with open(f_source, encoding="utf8", errors="replace") as h:
        from srctools.keyvalues import Keyvalues
        vmf = VMF.parse(Keyvalues.parse(h, f_source.name))
    n, pas, bord, H = relief(vmf)
    sol = Sol(n, pas, bord, H)
    mdl = Modeles(contenus)

    # catalogue : modèles importés dans l'éditeur + modèles présents dans la map
    catalogue, pris = {}, {}
    for k, m in R["modeles"].items():
        pris[k] = m["chemin"]
        catalogue[k] = dict(chemin=m["chemin"], mn=m["min"][:2], mx=m["max"][:2], haut=round(m["max"][2] - m["min"][2]),
                            mnz=m["min"][2], taille=[round(m["max"][i] - m["min"][i]) for i in range(3)],
                            cat=categorie(m["min"], m["max"]), importe=True)
    par_chemin = {c["chemin"].lower(): k for k, c in catalogue.items()}
    objets, introuvables = [], set()
    st = dict(deplaces=0, supprimes=0, ajoutes=0)

    def cle_modele(chemin):
        c = chemin.replace("\\", "/")
        if c.lower() in par_chemin:
            return par_chemin[c.lower()]
        b = mdl.boite(c)
        if b is None:
            introuvables.add(c)
            b = ((-16, -16, 0), (16, 16, 32))
        k = nom_court(c, pris)
        pris[k] = c
        mn, mx = b
        catalogue[k] = dict(chemin=c, mn=[round(mn[0]), round(mn[1])], mx=[round(mx[0]), round(mx[1])],
                            haut=round(mx[2] - mn[2]), mnz=round(mn[2]), taille=[round(mx[i] - mn[i]) for i in range(3)],
                            cat=categorie(mn, mx), importe=False)
        par_chemin[c.lower()] = k
        return k

    def sol_min(c, x, y, yaw):
        return min(sol(a, b) for a, b in coins(c, x, y, yaw))

    for ent in list(vmf.entities):
        if ent["classname"] not in PROPS or not ent["model"]:
            continue
        ident = "ent:" + str(ent.id)
        k = cle_modele(ent["model"])
        c = catalogue[k]
        ox, oy, oz = (float(v) for v in ent["origin"].split())
        pitch, yaw, roll = (float(v) for v in (ent["angles"] or "0 0 0").split())
        z_bas = oz + c["mnz"]
        x, y, nyaw, modifie = ox, oy, yaw, False
        rt = R["objets"].get(ident)
        if rt and rt.get("supprime"):
            vmf.remove_ent(ent)
            st["supprimes"] += 1
            continue
        if rt:
            decal = z_bas - sol_min(c, ox, oy, yaw)
            x, y, nyaw = float(rt.get("x", ox)), float(rt.get("y", oy)), float(rt.get("yaw", yaw))
            z_bas = sol_min(c, x, y, nyaw) + decal + float(rt.get("dz", 0))
            ent["origin"] = f"{x:.0f} {y:.0f} {z_bas - c['mnz']:.0f}"
            ent["angles"] = f"{pitch:g} {nyaw:.1f} {roll:g}"
            modifie = True
            st["deplaces"] += 1
        objets.append(dict(id=ident, k=k, x=round(x), y=round(y), yaw=round(nyaw, 1), z=round(z_bas),
                           orig=[round(ox), round(oy), round(yaw, 1)], region="map", cat=c["cat"], modifie=modifie,
                           coins=[[round(a), round(b)] for a, b in coins(c, x, y, nyaw)[:4]]))

    for a in R["ajouts"]:
        k = a["k"]
        if k not in catalogue:
            if k in R["modeles"]:
                cle_modele(R["modeles"][k]["chemin"])
            else:
                continue
        c = catalogue[k]
        x, y, yaw = float(a["x"]), float(a["y"]), float(a.get("yaw", 0))
        z_bas = sol_min(c, x, y, yaw) - 8 + float(a.get("dz", 0))
        if MC.est_morceau(c["chemin"]):                 # bâtiment en blocs emprunté (emprunt.py)
            f = MC.fichier(c["chemin"], racine)
            if f.exists():
                MC.pose(vmf, f, x, y, z_bas, yaw, f"em{st['ajoutes']}_")
                st["ajoutes"] += 1
            else:
                introuvables.add(c["chemin"])
            continue
        vmf.create_ent("prop_static", model=c["chemin"], origin=f"{x:.0f} {y:.0f} {z_bas - c['mnz']:.0f}",
                       angles=f"0 {yaw:.1f} 0", solid="6")
        st["ajoutes"] += 1

    sp = next(iter(vmf.by_class["info_player_start"]), None)
    spawn = [round(float(v)) for v in sp["origin"].split()[:2]] if sp else [0, 0]
    f_sortie.parent.mkdir(parents=True, exist_ok=True)
    with open(f_sortie, "w", encoding="utf8") as h:
        vmf.export(h)
    ecrit_relief(f_rel, n, pas, bord, H)
    f_obj.parent.mkdir(parents=True, exist_ok=True)
    f_obj.write_text(json.dumps(dict(bord=bord, objets=objets, dantooine=[], catalogue=catalogue, spawn=spawn),
                                ensure_ascii=False), encoding="utf8")
    print(f"{len(objets)} objets dans la map, {len(catalogue)} modèles ; retouches : {st['deplaces']} déplacés, "
          f"{st['supprimes']} supprimés, {st['ajoutes']} ajoutés")
    if introuvables:
        print(f"{len(introuvables)} modèles introuvables (contenu manquant ?) : " + ", ".join(sorted(introuvables)[:10]))
    print(f"écrit : {f_sortie.relative_to(racine) if racine in f_sortie.parents else f_sortie}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
