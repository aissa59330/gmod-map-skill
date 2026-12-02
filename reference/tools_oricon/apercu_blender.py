"""Aperçu réaliste d'Oricon dans Blender (Plumber importe le VMF, matériaux reconstitués à partir des textures du pack).

blender -b -P tools/apercu_blender.py -- maps_src/oricon_test.vmf <dossier_textures_png> <dossier_sortie> [vues,...]
Les prop_static sont importés avec leurs matériaux (contenu monté C:/Maps/content/oricon + jeux du préréglage Plumber).
Le ciel 3D est replacé à l'échelle 16 autour de la map pour voir l'horizon.
"""
import math, os, re, sys, tempfile
import bpy, addon_utils
from mathutils import Matrix, Vector

_a = sys.argv[sys.argv.index("--") + 1:]
vmf, tex, out = [os.path.abspath(a) for a in _a[:3]]
FILTRE = _a[3].split(",") if len(_a) > 3 else None
os.makedirs(out, exist_ok=True)
S = 0.01
CAM = Vector((0, 0, 7624)) * S

bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable("bl_ext.user_default.plumber", default_set=True)
_pr = bpy.context.preferences.addons["bl_ext.user_default.plumber"].preferences
_g0 = _pr.games[0]
_g = _pr.games.add(); _g.name = "Oricon"          # préréglage en mémoire seulement (jamais sauvegardé)
_sp = _g.search_paths.add(); _sp.path = r"C:\Maps\content\oricon"
for _p in _g0.search_paths:
    _s = _g.search_paths.add(); _s.path = _p.path
    try:
        _s.kind = _p.kind
    except Exception:
        pass
GID = str(len(_pr.games) - 1)
txt = open(vmf, encoding="utf8").read()
txt = re.sub(r'\n\teditor\n\t\{\n\t\t"color" "[^"]*"\n\t\}\n', '\n', txt)
tmp = os.path.join(tempfile.gettempdir(), "oricon_apercu.vmf")
open(tmp, "w", encoding="utf8").write(txt)
bpy.ops.import_scene.plumber_vmf(filepath=tmp, game=GID, import_materials=True, import_props=True, import_lights=False,
                                 import_sky=False, import_sky_camera=False, import_overlays=False,
                                 invisible_solids="SKIP", scale=S)
objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]

# ciel 3D -> taille réelle
M = Matrix.Translation(Vector((0, 0, 0))) @ Matrix.Scale(16, 4) @ Matrix.Translation(-CAM)
for o in objs:
    zmin = min((o.matrix_world @ Vector(c)).z for c in o.bound_box)
    if zmin > 72:
        o.matrix_world = M @ o.matrix_world
        o.location.z -= 1.0          # sous le vrai relief là où les deux se recouvrent
        # en jeu le ciel 3D n'est dessiné que derrière la map : on retire les dalles qui recouvrent la zone jouable
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        if max(abs(min(v.x for v in bb)), abs(max(v.x for v in bb))) < 170 and \
           max(abs(min(v.y for v in bb)), abs(max(v.y for v in bb))) < 170:
            o.hide_render = True
        elif min(max(abs(v.x), abs(v.y)) for v in bb) < 160 and \
             (max(v.x for v in bb) > -160 and min(v.x for v in bb) < 160 and max(v.y for v in bb) > -160 and min(v.y for v in bb) < 160):
            o.hide_render = True


def image(nom):
    return bpy.data.images.load(os.path.join(tex, nom + ".png"))


def materiau_sol():
    m = bpy.data.materials.new("sol")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = N["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.95
    geo = N.new("ShaderNodeNewGeometry")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / 7.68,) * 3
    L.new(geo.outputs["Position"], mp.inputs["Vector"])

    def tx(nom):
        t = N.new("ShaderNodeTexImage")
        t.image = image(nom)
        t.projection = "BOX"
        t.projection_blend = 0.3
        L.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t
    terre, roche, paroi = tx("rp_anaxes_darkdirt_2"), tx("rp_anaxes_darkpurp_rock1"), tx("rp_anaxes_rockface1")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Normal"], sep.inputs["Vector"])
    pente = N.new("ShaderNodeMath"); pente.operation = "SUBTRACT"; pente.inputs[0].default_value = 1
    L.new(sep.outputs["Z"], pente.inputs[1])
    bruit = N.new("ShaderNodeTexNoise"); bruit.inputs["Scale"].default_value = 0.08
    L.new(geo.outputs["Position"], bruit.inputs["Vector"])
    f1 = N.new("ShaderNodeMath"); f1.operation = "MULTIPLY_ADD"
    L.new(pente.outputs[0], f1.inputs[0]); f1.inputs[1].default_value = 2.5
    b2 = N.new("ShaderNodeMath"); b2.operation = "MULTIPLY_ADD"
    L.new(bruit.outputs["Fac"], b2.inputs[0]); b2.inputs[1].default_value = 1.2; b2.inputs[2].default_value = -0.75
    L.new(b2.outputs[0], f1.inputs[2])
    c1 = N.new("ShaderNodeClamp"); L.new(f1.outputs[0], c1.inputs[0])
    mix1 = N.new("ShaderNodeMix"); mix1.data_type = "RGBA"
    L.new(c1.outputs[0], mix1.inputs["Factor"])
    L.new(terre.outputs["Color"], mix1.inputs["A"]); L.new(roche.outputs["Color"], mix1.inputs["B"])
    rmp = N.new("ShaderNodeMapRange")
    rmp.inputs["From Min"].default_value, rmp.inputs["From Max"].default_value = 0.32, 0.5
    L.new(pente.outputs[0], rmp.inputs["Value"])
    mix2 = N.new("ShaderNodeMix"); mix2.data_type = "RGBA"
    L.new(rmp.outputs[0], mix2.inputs["Factor"])
    L.new(mix1.outputs["Result"], mix2.inputs["A"]); L.new(paroi.outputs["Color"], mix2.inputs["B"])
    L.new(mix2.outputs["Result"], bsdf.inputs["Base Color"])
    return m


def materiau_lave():
    m = bpy.data.materials.new("lave")
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    bsdf = N["Principled BSDF"]
    geo = N.new("ShaderNodeNewGeometry")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / 10.24,) * 3
    L.new(geo.outputs["Position"], mp.inputs["Vector"])
    t = N.new("ShaderNodeTexImage"); t.image = image("lava_ground"); t.projection = "BOX"
    L.new(mp.outputs["Vector"], t.inputs["Vector"])
    L.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    L.new(t.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 2.5
    return m


SOL, LAVE = materiau_sol(), materiau_lave()
def est_brush(o):
    return any(m and ("rp_anaxes" in m.name.lower() or "lava" in m.name.lower() or "tools" in m.name.lower())
               for m in o.data.materials)


for o in objs:
    if not est_brush(o):
        continue                       # prop : garde ses matériaux d'origine
    lave = any(m and "lava" in m.name for m in o.data.materials)
    o.data.materials.clear()
    o.data.materials.append(LAVE if lave else SOL)
    for p in o.data.polygons:
        p.material_index = 0

# soleil (pitch -25, yaw 135 comme light_environment) + ambiance
yaw, pitch = math.radians(135), math.radians(25)
d = Vector((math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), -math.sin(pitch)))
sun = bpy.data.objects.new("soleil", bpy.data.lights.new("soleil", "SUN"))
sun.data.energy, sun.data.color, sun.data.angle = 4.0, (1.0, 0.77, 0.59), math.radians(2)
sun.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
bpy.context.scene.collection.objects.link(sun)
w = bpy.data.worlds.new("monde"); bpy.context.scene.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.36, 0.30, 0.34, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6

sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
try:
    sc.eevee.taa_render_samples = 16
except Exception:
    pass
sc.view_settings.view_transform = "AgX"

# brume légère : volume dans un grand cube autour de la map
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
cube = bpy.context.active_object
cube.scale = (1400, 1400, 300)
vm = bpy.data.materials.new("brume"); vm.use_nodes = True
vn = vm.node_tree.nodes
vn.remove(vn["Principled BSDF"])
vol = vn.new("ShaderNodeVolumePrincipled")
vol.inputs["Density"].default_value = 0.0018
vol.inputs["Color"].default_value = (0.55, 0.42, 0.40, 1)
vm.node_tree.links.new(vol.outputs[0], vn["Material Output"].inputs["Volume"])
cube.data.materials.append(vm)
sc.eevee.volumetric_end = 2000
sc.eevee.volumetric_tile_size = "8"

VUES = {  # nom : (position, cible) en unités Hammer
    "01_vue_generale": ((-17000, -21000, 9000), (0, 0, 0)),
    "02_atterrissage_A": ((-12600, -13400, 700), (0, 0, 1500)),
    "03_cratere": ((-3200, 400, 2650), (1500, 0, 1050)),
    "04_fracture": ((-5600, 4800, 400), (-9800, 9800, -1300)),
    "05_mer_temple": ((9600, -400, 500), (5000, -9000, -200)),
    "06_coulee": ((1200, -800, 2300), (5600, -7000, 0)),
    "07_mines": ((-2700, -7600, 4200), (-2700, -12300, -200)),
    "08_forteresse": ((-2000, 1300, 3000), (300, 0, 1150)),
    "09_croiseur": ((-1500, 9800, 900), (0, 14000, 300)),
    # vues rapprochées des petits détails (monde = (x_plan, -y_plan))
    "17_cour_B": ((-11800, -1100, 299), (-12300, 700, 34)),
    "18_depot_A": ((-12000, -9600, 775), (-13300, -10900, 545)),
    "19_depot_mines": ((-2600, -10200, -129), (-4000, -11000, -359)),
    "20_debris_croiseur": ((300, 12000, 300), (2000, 13250, 194)),
    "21_temple_D": ((10300, -700, 1300), (11400, -1600, 0)),
    "22_faille_C": ((-10400, 7900, 900), (-9200, 8400, -300)),
    "23_route_lampes": ((2531, 6954, 270), (0, 7400, 61)),
    "24_grotte_dehors": ((-3700, 9200, 700), (-5800, 10400, 300)),
    "25_grotte_dedans": ((-5650, 10050, 260), (-6900, 10450, 380)),
    "26_bourg_so": ((-6400, -4400, 1100), (-9200, -6300, 100)),
    "27_hameau_no": ((-8400, 2400, 1000), (-11000, 4200, 100)),
    "28_poste_minier": ((3800, 8200, 1000), (1400, 10200, 100)),
    "29_hangars_est": ((10200, 3600, 1000), (7600, 5300, 100)),
    "30_temple_sith": ((-7300, 2600, 1500), (-10400, 5000, 700)),
    "31_hameau_grotte": ((-2500, 6000, 900), (-5000, 7900, 100)),
    "32_temple_proche": ((-8600, 3700, 400), (-10400, 5000, 500)),
    "10_temple": ((8200, -3200, 900), (11400, -1600, 300)),
    "11_raffinerie": ((4800, -9200, 800), (7400, -11800, 300)),
    "12_avant_poste": ((-8400, 1800, 900), (-12100, -300, 200)),
    "13_obsidienne": ((8000, 7600, 900), (11500, 11500, 300)),
    "14_atterrissage": ((-7600, -9600, 900), (-11000, -12200, 100)),
    "15_extraction": ((10400, -10400, 900), (13400, -13000, 100)),
    "16_fracture": ((-6800, 6400, 900), (-9200, 9200, -300)),
}
if FILTRE:
    VUES = {k: v for k, v in VUES.items() if k in FILTRE}
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens, cam.data.clip_end = 24, 3000
sc.collection.objects.link(cam)
sc.camera = cam
# vue de dessus orthographique (sans brume)
cube.hide_render = True
cam.data.type, cam.data.ortho_scale = "ORTHO", 330
cam.location, cam.rotation_euler = (0, 0, 200), (0, 0, 0)
sc.render.resolution_x = sc.render.resolution_y = 1400
sc.render.filepath = os.path.join(out, "00_dessus.png")
if not FILTRE or "00_dessus" in FILTRE:
    bpy.ops.render.render(write_still=True)
print("RENDU 00_dessus")
cube.hide_render = False
cam.data.type = "PERSP"
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
for nom, (pos, cible) in VUES.items():
    p, c = Vector(pos) * S, Vector(cible) * S
    cam.location = p
    cam.rotation_euler = (c - p).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(out, nom + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDU", nom)
