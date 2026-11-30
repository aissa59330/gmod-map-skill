"""Mesurer une map de référence (VMF décompilé ou BSP compilé) pour le dossier de conception.

  python -P ref_stats.py <map.vmf|map.bsp> [--models N] [--json sortie.json]

Sort les chiffres qui comptent pour comparer et dimensionner : emprise, brushes / déplacements / func_detail,
props (et modèles distincts les plus utilisés), lumières, info_node, portes, areaportals, outils de visibilité
(func_viscluster, func_occluder, hint / skip, faces nodraw), brouillard / farz, ciel.
En BSP : nombre de visleafs, props statiques, pakfile, et le commentaire du worldspawn (protections type
« Do not decompile » : si présent, NE PAS décompiler ni réutiliser — voir reference/analyse_refs.md).
`-P` (pas `-I`) : `-I` retire les site-packages utilisateur et donc srctools. Lancer depuis un dossier à soi,
jamais depuis le dossier du fichier téléchargé.
"""
import sys, json, collections, argparse
from srctools import VMF, Vec
from srctools.keyvalues import Keyvalues

VIS_TOOLS = ("tools/toolshint", "tools/toolsskip", "tools/toolsnodraw", "tools/toolsareaportal",
             "tools/toolsblocklight", "tools/toolsoccluder")
DOORS = ("func_door", "func_door_rotating", "prop_door_rotating", "func_movelinear")
LIGHTS = ("light", "light_spot", "light_dynamic", "light_environment")


def from_vmf(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        vmf = VMF.parse(Keyvalues.parse(f))
    mins, maxs = Vec(1e9, 1e9, 1e9), Vec(-1e9, -1e9, -1e9)
    mats, tools = collections.Counter(), collections.Counter()
    disp = 0
    all_solids = list(vmf.brushes) + [s for e in vmf.entities for s in e.solids]
    for b in all_solids:
        for s in b.sides:
            m = s.mat.lower(); mats[m] += 1
            if m in VIS_TOOLS: tools[m.split("/")[1]] += 1
            if s.is_disp: disp += 1
    for b in vmf.brushes:
        for s in b.sides:
            for p in s.planes:
                mins.min(p); maxs.max(p)
    cls = collections.Counter(e["classname"] for e in vmf.entities)
    models = collections.Counter(e["model"].lower() for e in vmf.entities
                                 if e["model"].lower().endswith(".mdl"))
    fog = [{k: e[k] for k in ("fogstart", "fogend", "fogmaxdensity", "farz", "fogcolor")}
           for e in vmf.by_class["env_fog_controller"]]
    return {
        "source": "vmf", "emprise": [round(v) for v in (maxs - mins)],
        "brushes_world": len(vmf.brushes), "faces_deplacement": disp,
        "func_detail": cls["func_detail"], "prop_static": cls["prop_static"],
        "prop_dynamic": cls["prop_dynamic"], "prop_physics": cls["prop_physics"] + cls["prop_physics_multiplayer"],
        "modeles_distincts": len(models), "top_modeles": models.most_common(),
        "lumieres": {k: cls[k] for k in LIGHTS}, "info_node": cls["info_node"],
        "portes": sum(cls[k] for k in DOORS), "areaportals": cls["func_areaportal"] + cls["func_areaportalwindow"],
        "func_viscluster": cls["func_viscluster"], "func_occluder": cls["func_occluder"],
        "faces_outils": dict(tools), "brouillard": fog, "ciel": vmf.spawn["skyname"],
        "top_materiaux": mats.most_common(40), "entites": cls.most_common(40),
    }


def from_bsp(path):
    from srctools.bsp import BSP
    b = BSP(path)
    cls = collections.Counter(e["classname"] for e in b.ents.entities)
    models = collections.Counter(p.model.lower() for p in b.props)
    fog = [{k: e[k] for k in ("fogstart", "fogend", "fogmaxdensity", "farz")}
           for e in b.ents.by_class["env_fog_controller"]]
    comment = b.ents.spawn["comment"]
    return {
        "source": "bsp", "commentaire_worldspawn": comment,
        "protection_suspectee": any(w in comment.lower() for w in ("decompil", "protect", "do not")),
        "visleafs": len(b.visleafs), "brushes": len(b.brushes), "textures": len(b.textures),
        "prop_static": len(b.props), "modeles_distincts": len(models), "top_modeles": models.most_common(),
        "lumieres": {k: cls[k] for k in LIGHTS}, "portes": sum(cls[k] for k in DOORS),
        "areaportals": cls["func_areaportal"] + cls["func_areaportalwindow"],
        "brouillard": fog, "ciel": b.ents.spawn["skyname"], "fichiers_pakfile": len(b.pakfile.namelist()),
        "entites": cls.most_common(40),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("map"); ap.add_argument("--models", type=int, default=25); ap.add_argument("--json")
    a = ap.parse_args()
    r = from_bsp(a.map) if a.map.lower().endswith(".bsp") else from_vmf(a.map)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(r, f, indent=1, ensure_ascii=False)
    for k, v in r.items():
        if k == "top_modeles":
            print(f"{k}:"); [print(f"  {n:5d} {m}") for m, n in v[:a.models]]
        elif k in ("top_materiaux", "entites"):
            print(f"{k}:"); [print(f"  {n:5d} {m}") for m, n in v[:20]]
        else:
            print(f"{k}: {v}")


if __name__ == "__main__":
    main()
