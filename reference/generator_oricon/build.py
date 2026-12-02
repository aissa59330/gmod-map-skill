"""Génère maps_src/oricon_test.vmf (nouveau moteur Oricon, écrit de zéro).

python -P generator/build.py
"""
import json, sys, time
from pathlib import Path
import numpy as np
from srctools.vmf import VMF

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "generator"))
from oricon import plan as P, relief, geo, ciel, batiments  # noqa: E402

NOM = "oricon_test"
BROUILLARD = dict(couleur="132 108 100", debut=3200, fin=16000, densite=0.5, farz=18000)
SOLEIL = dict(pitch=-32, yaw=135, couleur="255 204 160 650", ambiance="128 112 160 170")   # yaw à caler en jeu sur « hav »


def grille():
    xs = -P.BORD + relief.PAS * np.arange(2 * P.BORD // relief.PAS + 1)
    return np.meshgrid(xs, xs, indexing="ij")


def ambiance(vmf):
    s, b = SOLEIL, BROUILLARD
    vmf.spawn["skyname"] = "hav"
    vmf.spawn["maxpropscreenwidth"] = -1
    vmf.create_ent("light_environment", origin="0 0 6800", angles=f"{s['pitch']} {s['yaw']} 0", pitch=s["pitch"],
                   _light=s["couleur"], _ambient=s["ambiance"], _lightHDR="-1 -1 -1 1", _ambientHDR="-1 -1 -1 1",
                   SunSpreadAngle=4)
    vmf.create_ent("shadow_control", origin="0 0 6750", angles=f"{-s['pitch']} {s['yaw']} 0", color="96 84 104",
                   distance=160, disableallshadows=0, enableshadowsfromlocallights=0)
    vmf.create_ent("env_sun", origin="0 0 6700", angles=f"0 {s['yaw']} 0", pitch=-s["pitch"], use_angles=1,
                   rendercolor="255 190 140", overlaycolor="255 150 90", size=18, overlaysize=-1,
                   material="sprites/light_glow02_add_noz", overlaymaterial="sprites/light_glow02_add_noz",
                   HDRColorScale=1)
    vmf.create_ent("env_fog_controller", origin="0 0 6600", targetname="or_brouillard", fogenable=1, fogblend=0,
                   fogcolor=b["couleur"], fogcolor2=b["couleur"], fogdir="1 0 0", fogstart=b["debut"],
                   fogend=b["fin"], fogmaxdensity=b["densite"], farz=b["farz"], spawnflags=1, use_angles=0)
    ciel.camera(vmf, b)


def spawns(vmf, X, Y, H):
    """100 info_player_start sur le plateau d'atterrissage (10 x 10, espacés de 80)."""
    cx, cy = P.monde(*P.SPAWN_A)
    n = 0
    for a in range(10):
        for b in range(10):
            x, y = cx + (a - 4.5) * 80, cy + (b - 4.5) * 80
            i, j = int(round((x + P.BORD) / relief.PAS)), int(round((y + P.BORD) / relief.PAS))
            z = H[i - 1:i + 2, j - 1:j + 2].max() + 16
            vmf.create_ent("info_player_start", origin=f"{x:.0f} {y:.0f} {z:.0f}", angles="0 -45 0")
            n += 1
    return n


def apercu(X, Y, H, lave, route, chemin):
    from PIL import Image
    gx, gy = np.gradient(H, relief.PAS)
    ombre = np.clip(0.55 + 0.45 * (-gx * 0.6 + gy * 0.6) / np.sqrt(1 + gx ** 2 + gy ** 2), 0, 1)
    alt = np.clip((H + 1500) / 6000, 0, 1)
    rgb = np.stack([60 + 120 * alt, 50 + 90 * alt, 70 + 100 * alt], -1) * ombre[..., None]
    rgb = np.where(route[..., None] > 0.5, rgb * 0.6 + np.array([150, 120, 80]) * 0.4, rgb)
    rgb = np.where(np.isnan(lave)[..., None], rgb, np.array([255, 110, 30]))
    img = np.transpose(rgb, (1, 0, 2))[::-1]          # x vers la droite, nord en haut
    Image.fromarray(img.clip(0, 255).astype(np.uint8)).save(chemin)


def main():
    t0 = time.time()
    X, Y = grille()
    R = relief.hauteurs(X, Y)
    H, lave, route = R["h"], R["lave"], R["route"]
    assert H.max() < P.PLAFOND - 600, f"relief trop haut : {H.max():.0f}"
    assert H.min() > P.BASE_Z + 200, f"relief trop bas : {H.min():.0f}"

    vmf = VMF()
    vmf.map_ver = int(time.time()) // 60 % 1000000
    geo.coque(vmf)
    mats, a_sol, a_fal = geo.peinture(H, lave, route, X, Y)
    nb_dalles = geo.terrain(vmf, H, mats, a_sol, a_fal)
    geo.nappes(vmf, R["nappes"])
    nb_lum = geo.lumieres_lave(vmf, X, Y, lave)
    nb_blocs = geo.blocs_sous_relief(vmf, H)
    st_ciel = ciel.ciel(vmf, H)
    ambiance(vmf)
    nb_sp = spawns(vmf, X, Y, H)
    st_bat = batiments.place(vmf, H, lave, route, R["nappes"])

    (RACINE / "maps_src").mkdir(exist_ok=True)
    (RACINE / "build").mkdir(exist_ok=True)
    with open(RACINE / "maps_src" / f"{NOM}.vmf", "w", encoding="utf8") as f:
        vmf.export(f)
    apercu(X, Y, H, lave, route, RACINE / "build" / f"{NOM}_relief.png")
    stats = dict(h_min=float(H.min()), h_max=float(H.max()), sommets_lave=int((~np.isnan(lave)).sum()),
                 nappes=len(R["nappes"]), dalles=nb_dalles, falaises=sum(m == geo.MAT_FALAISE for m in mats.values()),
                 lumieres_lave=nb_lum, blocs_vis=nb_blocs, ciel=st_ciel, spawns=nb_sp, batiments=st_bat, map_ver=vmf.map_ver,
                 secondes=round(time.time() - t0, 1))
    (RACINE / "build" / f"{NOM}_stats.json").write_text(json.dumps(stats, indent=1), encoding="utf8")
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
