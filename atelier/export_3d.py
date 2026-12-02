"""Export 3D pour l'éditeur (Blender + Plumber, en ligne de commande) : la map et les modèles comme en jeu.

blender -b -P tools/editeur/export_3d.py -- monde   <vmf> <sortie.glb>
blender -b -P tools/editeur/export_3d.py -- modeles <liste.json> <dossier>     liste = {nom: chemin_mdl}

monde   : brushes et terrain (déplacements) avec leurs textures, SANS les props (l'éditeur les place lui-même)
          et sans le ciel 3D.
modeles : un .glb par modèle, origine du modèle = origine Source (comme le prop_static en jeu).
          Un chemin « morceau:<fichier.vmf> » (bâtiment en blocs emprunté) est importé comme une petite map.
Textures réduites (512 max) et en JPEG pour que la page charge vite. Coordonnées : 1 unité Blender = 1 unité Hammer ;
l'export glTF passe en « Y vers le haut » : (x, y, z) Source -> (x, z, -y), comme la page.
"""
import json, os, re, sys, tempfile, time
import bpy, addon_utils

a = sys.argv[sys.argv.index("--") + 1:]
mode = a[0]
# dossiers de contenu (modèles, matériaux) et nom du module Plumber : donnés par l'éditeur (projet + réglages du PC)
CONTENUS = [c for c in os.environ.get("ATELIER_CONTENU", "").split(os.pathsep) if c]
PLUMBER = os.environ.get("ATELIER_PLUMBER") or "bl_ext.user_default.plumber"
TAILLE_MAX = 512

bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable(PLUMBER, default_set=True)
_pr = bpy.context.preferences.addons[PLUMBER].preferences
_g0 = _pr.games[0]
_g = _pr.games.add(); _g.name = "Atelier"         # préréglage en mémoire seulement (jamais sauvegardé)
for _c in CONTENUS:
    _sp = _g.search_paths.add(); _sp.path = _c
for _p in _g0.search_paths:
    _s = _g.search_paths.add(); _s.path = _p.path
    try:
        _s.kind = _p.kind
    except Exception:
        pass
GID = str(len(_pr.games) - 1)


def vide():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
        for x in list(coll):
            if x.users == 0:
                coll.remove(x)


def reduit_images():
    for im in bpy.data.images:
        try:
            w, h = im.size
        except Exception:
            continue
        if max(w, h) > TAILLE_MAX:
            f = TAILLE_MAX / max(w, h)
            im.scale(max(1, int(w * f)), max(1, int(h * f)))


def exporte(chemin):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    reduit_images()
    bpy.ops.export_scene.gltf(filepath=chemin, export_format="GLB", export_image_format="JPEG",
                              export_jpeg_quality=80, export_yup=True, export_apply=True,
                              export_animations=False, export_skins=False, export_morph=False,
                              export_cameras=False, export_lights=False,
                              export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6)


if mode == "monde":
    vmf, sortie = os.path.abspath(a[1]), os.path.abspath(a[2])
    t0 = time.time()
    txt = open(vmf, encoding="utf8").read()
    txt = re.sub(r'\n\teditor\n\t\{\n\t\t"color" "[^"]*"\n\t\}\n', '\n', txt)   # Plumber refuse ce bloc
    tmp = os.path.join(tempfile.gettempdir(), "atelier_editeur.vmf")
    open(tmp, "w", encoding="utf8").write(txt)
    bpy.ops.import_scene.plumber_vmf(filepath=tmp, game=GID, import_materials=True, simple_materials=True,
                                     import_props=False, import_lights=False, import_sky=False,
                                     import_sky_camera=False, import_overlays=False, import_unknown_entities=False,
                                     invisible_solids="SKIP", scale=1.0)
    retires = 0
    from mathutils import Vector
    for o in list(bpy.context.scene.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        zmin = min((o.matrix_world @ Vector(c)).z for c in o.bound_box)
        if zmin > 7000:                      # ciel 3D (maquette à l'échelle 1/16 au-dessus de la map)
            bpy.data.objects.remove(o, do_unlink=True)
            retires += 1
    print(f"MONDE {len(bpy.context.scene.objects)} objets ({retires} du ciel 3D retirés), import {time.time() - t0:.1f} s")
    exporte(sortie)
    print(f"MONDE exporté {os.path.getsize(sortie) / 1e6:.1f} Mo en {time.time() - t0:.1f} s")

elif mode == "modeles":
    liste = json.load(open(a[1], encoding="utf8"))
    dossier = os.path.abspath(a[2])
    ok, erreurs = 0, []
    for nom, chemin in liste.items():
        vide()
        try:
            if chemin.startswith("morceau:"):            # bâtiment en blocs emprunté (emprunt.py) : petit .vmf local
                txt = open(os.path.abspath(chemin[8:]), encoding="utf8").read()
                txt = re.sub(r'\n\teditor\n\t\{\n\t\t"color" "[^"]*"\n\t\}\n', '\n', txt)
                # arbres et plantes retirés de l'aperçu, comme en jeu (morceau.VEGETATION, pose sans_vegetation)
                txt = re.sub(r'(?m)^entity\r?\n\{\r?\n(?:(?!^\})[\s\S])*?"model" "[^"]*(?:tree|pine|fir0|foliage|plant'
                             r'|bush|fern|shrub|palm|grass|hedge|leaves|flower|vine)[^"]*"[\s\S]*?^\}\r?\n', '', txt,
                             flags=re.I)
                tmp = os.path.join(tempfile.gettempdir(), "atelier_morceau.vmf")
                open(tmp, "w", encoding="utf8").write(txt)
                bpy.ops.import_scene.plumber_vmf(filepath=tmp, game=GID, import_materials=True, simple_materials=True,
                                                 import_props=True, import_lights=False, import_sky=False,
                                                 import_sky_camera=False, import_overlays=False,
                                                 import_unknown_entities=False, invisible_solids="SKIP", scale=1.0)
            else:
                bpy.ops.import_scene.plumber_mdl(filepath=chemin, from_game_fs=True, game=GID, import_materials=True,
                                                 simple_materials=True, import_animations=False, scale=1.0)
            for o in list(bpy.context.scene.objects):
                if o.type not in ("MESH", "ARMATURE"):
                    bpy.data.objects.remove(o, do_unlink=True)
            if not any(o.type == "MESH" for o in bpy.context.scene.objects):
                raise RuntimeError("aucun maillage")
            exporte(os.path.join(dossier, nom + ".glb"))
            ok += 1
        except Exception as e:
            erreurs.append(nom)
            print(f"MODELE_ERREUR {nom} {chemin} : {e}")
    print(f"MODELES {ok} exportés, {len(erreurs)} en erreur : {', '.join(erreurs)}")

elif mode == "vignettes":
    # petites images (vue de 3/4, fond transparent) pour la liste « Props de mes maps installées »
    import math
    from mathutils import Vector
    liste = json.load(open(a[1], encoding="utf8"))
    dossier = os.path.abspath(a[2])
    os.makedirs(dossier, exist_ok=True)
    TAILLE = int(a[3]) if len(a) > 3 else 160
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x = sc.render.resolution_y = TAILLE
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "TEXTURE"
    sh.show_cavity = True
    sh.show_object_outline = False
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    ok, erreurs = 0, []
    for nom, chemin in liste.items():
        for o in list(bpy.data.objects):
            if o is not cam:
                bpy.data.objects.remove(o, do_unlink=True)
        for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
            for x in list(coll):
                if x.users == 0:
                    coll.remove(x)
        try:
            bpy.ops.import_scene.plumber_mdl(filepath=chemin, from_game_fs=True, game=GID, import_materials=True,
                                             simple_materials=True, import_animations=False, scale=1.0)
            maillages = [o for o in sc.objects if o.type == "MESH"]
            if not maillages:
                raise RuntimeError("aucun maillage")
            if cam.name not in sc.collection.objects:
                sc.collection.objects.link(cam)
            sc.camera = cam
            bpy.context.view_layer.update()
            pts = [o.matrix_world @ Vector(c) for o in maillages for c in o.bound_box]
            mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
            mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
            centre, rayon = (mn + mx) / 2, max((mx - mn).length / 2, 1)
            dim = mx - mn
            # objet plat (sol, grille, plafond) : vue plus plongeante pour le voir en entier
            plat = dim.z < 0.25 * max(dim.x, dim.y, 1)
            direction = Vector((1, -1.25, 2.6 if plat else 0.9)).normalized()   # vue de 3/4
            rot = (-direction).to_track_quat("-Z", "Y")
            cam.rotation_euler = rot.to_euler()
            cam.location = centre + direction * rayon * 4
            # cadrage serré : coins de la boîte projetés dans le repère de la caméra
            inv_rot = rot.inverted()
            coins = [inv_rot @ (Vector((x, y, z)) - centre) for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z)]
            larg = max(abs(c.x) for c in coins) * 2
            haut = max(abs(c.y) for c in coins) * 2
            cam.data.ortho_scale = max(larg, haut, 1) * 1.08
            cam.data.clip_start, cam.data.clip_end = 1, rayon * 10
            sc.render.filepath = os.path.join(dossier, nom + ".png")
            bpy.ops.render.render(write_still=True)
            ok += 1
            print(f"VIGNETTE {nom}", flush=True)
        except Exception as e:
            erreurs.append(nom)
            open(os.path.join(dossier, nom + ".rate"), "w").write(str(e)[:300])   # pour ne pas réessayer sans fin
            print(f"VIGNETTE_ERREUR {nom} {chemin} : {e}", flush=True)
    print(f"VIGNETTES {ok} faites, {len(erreurs)} en erreur")
