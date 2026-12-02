"""Pose d'un « morceau » (bâtiment en blocs emprunté à une autre map, voir emprunt.py) dans une map en cours de génération.

Un morceau est un petit .vmf en repère local : origine = centre du bâtiment, au ras de son point le plus bas.
Utilisé par moteur_vmf.py (maps de l'Atelier) et par le générateur d'Oricon (generator/oricon/retouches.py).
Dans retouches.json, un morceau importé a pour chemin « morceau:<fichier .vmf relatif au projet> ».
"""
import re
from pathlib import Path
from srctools import Angle, Keyvalues, Vec
from srctools.vmf import VMF

PREFIXE_CHEMIN = "morceau:"
CLES_NOM = ("targetname", "parentname", "target", "filtername", "damagefilter", "lightingorigin", "LightingOrigin",
            "lightingorigin", "glow", "master")
_cache = {}
# arbres et plantes (props des maps d'origine) : retirés quand on pose avec sans_vegetation=True
VEGETATION = re.compile(r"tree|pine|fir0|foliage|plant|bush|fern|shrub|palm|grass|hedge|leaves|flower|vine", re.I)


def est_morceau(chemin):
    return str(chemin).startswith(PREFIXE_CHEMIN)


def fichier(chemin, racine):
    return (Path(racine) / chemin[len(PREFIXE_CHEMIN):]).resolve()


def lit(f):
    f = Path(f)
    cle = (str(f), f.stat().st_mtime)
    if cle not in _cache:
        with open(f, encoding="utf8", errors="replace") as h:
            _cache[cle] = VMF.parse(Keyvalues.parse(h, f.name))
    return _cache[cle]


def _retexture(b, textures):
    if textures:
        for face in b.sides:
            neuf = textures.get(face.mat.lower())
            if neuf:
                face.mat = neuf


def pose(vmf, f, x, y, z_bas, yaw, prefixe, textures=None, teinte=None, sans_vegetation=False, props_retires=None):
    """Copie le morceau `f` dans `vmf`, tourné de `yaw` et posé en (x, y, z_bas). Les brushes du monde deviennent
    un func_detail ; tous les noms d'entités reçoivent `prefixe` (deux copies du même bâtiment restent séparées).
    `textures` : {ancienne texture: nouvelle} pour accorder le bâtiment à la map ; `teinte` : "r g b" des lumières.
    Renvoie (func_detail, [entités créées])."""
    src = lit(f)
    textures = {k.lower(): v for k, v in (textures or {}).items()}
    retire = re.compile("|".join(props_retires), re.I) if props_retires else None
    pos, ang = Vec(x, y, z_bas), Angle(0, yaw, 0)
    det = vmf.create_ent("func_detail")
    for b in src.brushes:
        b2 = b.copy(vmf_file=vmf)
        b2.localise(pos, ang)
        _retexture(b2, textures)
        det.solids.append(b2)

    def nom(v):
        return v if not v or v.startswith("!") else prefixe + v

    ents = []
    for e in src.entities:
        if sans_vegetation and e["classname"].startswith("prop_") and VEGETATION.search(e["model"] or ""):
            continue
        if retire and e["classname"].startswith("prop_") and retire.search(e["model"] or ""):
            continue                                   # objet d'origine enlevé (props_retires)
        e2 = vmf.create_ent(e["classname"])
        for k, v in e.items():
            e2[k] = nom(v) if k in CLES_NOM else v
        if e["origin"]:
            e2["origin"] = (Vec.from_str(e["origin"]) @ ang + pos).join(" ")
        for cle in ("angles", "movedir"):
            if e[cle]:
                e2[cle] = (Angle.from_str(e[cle]) @ ang).join(" ")
        if teinte:
            for cle in ("_light", "rendercolor"):
                if e2[cle]:
                    reste = e2[cle].split()[3:]           # garde la luminosité d'origine
                    e2[cle] = " ".join(teinte.split()[:3] + (reste if cle == "_light" else []))
        for b in e.solids:
            b2 = b.copy(vmf_file=vmf)
            b2.localise(pos, ang)
            _retexture(b2, textures)
            e2.solids.append(b2)
        for o in e.outputs:
            o2 = o.copy()
            o2.target = nom(o.target)
            e2.add_out(o2)
        if e2["classname"].startswith(("prop_", "func_")):
            e2["gmod_allowphysgun"] = 0
            e2["gmod_allowtools"] = "aucun"
        ents.append(e2)
    if not det.solids:
        det.remove()
        det = None
    return det, ents
