"""Crée une nouvelle map vide pour l'Atelier : un dossier avec atelier.json et un .vmf de départ (sol plat sous le ciel).

    python nouvelle_map.py <dossier parent> <nom> [taille] [sol]

La map est fermée (aucune fuite) : un sol, 4 murs et un plafond de ciel, un soleil et un point d'apparition.
Uniquement des textures livrées avec Gmod / HL2.
"""
import json, re, sys
from pathlib import Path
from srctools.vmf import VMF
from srctools import Vec

TAILLES = {"petite": 4096, "moyenne": 8192, "grande": 16384, "immense": 30720}
SOLS = {"herbe": "nature/blendgrassgravel001a", "terre": "nature/dirtfloor003a", "neige": "nature/snowfloor001a",
        "sable": "nature/sandfloor010a", "beton": "concrete/concretefloor001a", "grille": "dev/graygrid"}
HAUT = 4096          # hauteur du ciel au-dessus du sol


def nom_valide(nom):
    return bool(re.fullmatch(r"[a-z0-9_]{2,40}", nom))


def cree(parent, nom, taille="moyenne", sol="herbe"):
    """Renvoie le dossier créé. Erreur (ValueError) si le nom est invalide ou si le dossier existe déjà."""
    if not nom_valide(nom):
        raise ValueError("nom invalide : 2 à 40 caractères, minuscules, chiffres et _ seulement")
    dossier = Path(parent).resolve() / nom
    if dossier.exists():
        raise ValueError(f"le dossier {dossier} existe déjà")
    c = TAILLES.get(taille, 8192) // 2
    mat_sol = SOLS.get(sol, SOLS["herbe"])

    vmf = VMF()
    vmf.spawn["skyname"] = "sky_day01_01"

    def bloc(x0, y0, z0, x1, y1, z1, mat):
        b = vmf.make_prism(Vec(x0, y0, z0), Vec(x1, y1, z1), mat="tools/toolsskybox")
        if mat != "tools/toolsskybox":
            b.top.mat = mat
            for f in (b.north, b.south, b.east, b.west, b.bottom):
                f.mat = "tools/toolsnodraw"
        vmf.add_brush(b.solid)

    e = 16
    bloc(-c - e, -c - e, -64, c + e, c + e, 0, mat_sol)                       # sol (dessus à z = 0)
    bloc(-c - e, -c - e, HAUT, c + e, c + e, HAUT + e, "tools/toolsskybox")   # ciel
    bloc(-c - e, -c - e, 0, -c, c + e, HAUT, "tools/toolsskybox")             # 4 murs de ciel
    bloc(c, -c - e, 0, c + e, c + e, HAUT, "tools/toolsskybox")
    bloc(-c, -c - e, 0, c, -c, HAUT, "tools/toolsskybox")
    bloc(-c, c, 0, c, c + e, HAUT, "tools/toolsskybox")

    vmf.create_ent("light_environment", origin=f"0 0 {HAUT - 256}", angles="0 135 0", pitch="-55",
                   _light="255 244 222 400", _ambient="150 170 200 120", _lightHDR="-1 -1 -1 1", _ambientHDR="-1 -1 -1 1")
    vmf.create_ent("env_fog_controller", origin=f"0 0 {HAUT - 512}", fogenable="1", fogstart="3000", fogend="14000",
                   fogmaxdensity="0.6", fogcolor="190 205 220", farz="-1", angles="0 0 0")
    vmf.create_ent("shadow_control", origin=f"64 0 {HAUT - 256}", angles="90 0 0", color="90 90 100", distance="160")
    for i in range(8):                                   # 8 points d'apparition au centre
        vmf.create_ent("info_player_start", origin=f"{(i % 4) * 64 - 96} {(i // 4) * 64 - 32} 8", angles="0 90 0")

    dossier.mkdir(parents=True)
    with open(dossier / f"{nom}.vmf", "w", encoding="utf8") as h:
        vmf.export(h)
    projet = {
        "nom": nom, "description": f"Nouvelle map ({taille}, sol {sol})", "type": "vmf",
        "source": f"{nom}.vmf",
        "generer": ["{python}", "{atelier}/moteur_vmf.py", "."],
        "compiler": ["{python}", "{atelier}/compiler.py", "."],
        "vmf": f"build/{nom}.vmf", "retouches": "atelier_retouches.json", "objets": "build/editeur_objets.json",
        "relief": "build/editeur_relief.bin", "log_vbsp": f"build/{nom}.log", "travail": "build", "contenu": [],
    }
    (dossier / "atelier.json").write_text(json.dumps(projet, indent=1, ensure_ascii=False), encoding="utf8")
    return dossier


def projet_depuis_vmf(dossier, source):
    """atelier.json pour un dossier qui contient déjà une map .vmf (le .vmf d'origine ne sera jamais modifié)."""
    dossier = Path(dossier).resolve()
    src = (dossier / source).resolve()
    nom = re.sub(r"[^a-z0-9_]", "_", src.stem.lower())
    projet = {
        "nom": src.stem, "description": f"Map {src.name}", "type": "vmf",
        "source": str(src.relative_to(dossier)).replace("\\", "/"),
        "generer": ["{python}", "{atelier}/moteur_vmf.py", "."],
        "compiler": ["{python}", "{atelier}/compiler.py", "."],
        "vmf": f"atelier_build/{nom}.vmf", "retouches": "atelier_retouches.json",
        "objets": "atelier_build/editeur_objets.json", "relief": "atelier_build/editeur_relief.bin",
        "log_vbsp": f"atelier_build/{nom}.log", "travail": "atelier_build", "contenu": [],
    }
    (dossier / "atelier.json").write_text(json.dumps(projet, indent=1, ensure_ascii=False), encoding="utf8")


if __name__ == "__main__":
    print(cree(*sys.argv[1:]))
