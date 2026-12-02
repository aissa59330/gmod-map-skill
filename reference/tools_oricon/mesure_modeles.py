"""Mesure la boîte englobante RÉELLE (sommets du LOD0) de chaque modèle du catalogue via Plumber.
L'en-tête MDL (hull/view bbox) est parfois faux (ex. muni-debris) : on écrit « reel_min/reel_max » dans
build/catalogue_modeles.json, utilisés en priorité par le générateur.

blender -b -P tools/mesure_modeles.py
"""
import bpy, addon_utils, json, os
from mathutils import Vector
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAT = os.path.join(ICI, "build", "catalogue_modeles.json")
bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable("bl_ext.user_default.plumber", default_set=True)
pr = bpy.context.preferences.addons["bl_ext.user_default.plumber"].preferences
g0 = pr.games[0]
g = pr.games.add(); g.name = "Oricon"
sp = g.search_paths.add(); sp.path = r"C:\Maps\content\oricon"
for p in g0.search_paths:
    s = g.search_paths.add(); s.path = p.path
    try:
        s.kind = p.kind
    except Exception:
        pass
GID = str(len(pr.games) - 1)
cat = json.load(open(CAT, encoding="utf8"))
for m in cat:
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for mb in list(bpy.data.meshes):
        bpy.data.meshes.remove(mb)
    try:
        bpy.ops.import_scene.plumber_mdl(filepath=m, from_game_fs=True, game=GID, import_materials=False,
                                         scale=1.0, import_animations=False)
    except Exception as e:
        print("ECHEC", m, e)
        continue
    pts = [o.matrix_world @ v.co for o in bpy.context.scene.objects if o.type == "MESH" for v in o.data.vertices]
    if not pts:
        print("VIDE", m)
        continue
    mn = [round(min(p[k] for p in pts), 1) for k in range(3)]
    mx = [round(max(p[k] for p in pts), 1) for k in range(3)]
    cat[m]["reel_min"], cat[m]["reel_max"] = mn, mx
    print("MESURE", m, mn, mx, "entete", cat[m]["min"], cat[m]["max"])
json.dump(cat, open(CAT, "w", encoding="utf8"), indent=1)
