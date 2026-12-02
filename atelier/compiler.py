"""Compilation de test d'une map de l'Atelier avec les outils livrés avec Gmod (vbsp -> vvis -fast -> vrad -fast).

    python compiler.py <dossier du projet> [--final]

Le .bsp est copié dans garrysmod\\maps\\ (rien d'autre n'est modifié dans Gmod). Par sécurité, une map qui existe déjà
dans garrysmod\\maps et qui n'a pas été faite par l'Atelier n'est jamais écrasée.
Les dossiers de contenu du projet (clé « contenu ») sont montés via un profil de compilation dans le dossier de travail.
"""
import json, os, shutil, subprocess, sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import reglages as RG  # noqa: E402


def outil(gmod, nom):
    for d in ("bin", "bin/win64"):
        f = Path(gmod) / d / f"{nom}.exe"
        if f.exists():
            return str(f)
    raise SystemExit(f"{nom}.exe introuvable dans le dossier de Garry's Mod")


def lance(etape, cmd):
    print(f"--- {etape}", flush=True)
    p = subprocess.run(cmd, stdout=sys.stdout, stderr=subprocess.STDOUT)
    if p.returncode != 0:
        raise SystemExit(f"{etape} a échoué (code {p.returncode}) : lis les lignes au-dessus")


def main(dossier, final=False):
    racine = Path(dossier).resolve()
    pj = json.loads((racine / "atelier.json").read_text(encoding="utf8"))
    gmod = RG.reglages()["gmod"]
    if not gmod:
        raise SystemExit("Garry's Mod introuvable : indique son dossier dans « Vérifier mon installation »")
    jeu = Path(gmod) / "garrysmod"
    vmf = (racine / pj["vmf"]).resolve()
    if not vmf.exists():
        raise SystemExit("la map n'a pas encore été générée : clique « Générer » d'abord")
    travail = (racine / pj.get("travail", "build")).resolve()
    nom = vmf.stem

    # profil de compilation : gameinfo de Gmod + contenu du projet (Gmod lui-même n'est pas modifié)
    prof = travail / "compile_game"
    (prof / "cfg").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(jeu / "gameinfo.txt", prof / "gameinfo.txt")
    lignes = [f'\t"garrysmod"\t"{jeu}"'] + [f'\t"contenu{i}"\t"{(racine / c).resolve()}"'
                                             for i, c in enumerate(pj.get("contenu", []))]
    (prof / "cfg" / "mount.cfg").write_text('"mountcfg"\n{\n' + "\n".join(lignes) + "\n}\n", encoding="utf8")

    src = vmf.with_suffix("")
    src.with_suffix(".lin").unlink(missing_ok=True)
    lance("vbsp (géométrie)", [outil(gmod, "vbsp"), "-game", str(prof), str(vmf)])
    if not src.with_suffix(".bsp").exists():
        raise SystemExit("vbsp n'a pas produit de .bsp")
    if src.with_suffix(".lin").exists():
        raise SystemExit("FUITE (leak) : la map n'est pas fermée, de l'air touche le vide. Rien n'est copié dans Gmod.")
    lance("vvis (visibilité)", [outil(gmod, "vvis")] + ([] if final else ["-fast"]) + ["-game", str(prof), str(src)])
    lance("vrad (lumière)", [outil(gmod, "vrad")] + (["-final"] if final else ["-fast"]) + ["-game", str(prof), str(src)])
    pack = travail / "pack_emprunts.txt"          # bâtiments en blocs empruntés : textures / modèles à embarquer
    if pack.exists():
        b = str(src.with_suffix(".bsp"))
        lance("bspzip (contenu emprunté)", [outil(gmod, "bspzip"), "-game", str(prof), "-addlist", b, str(pack), b])

    cible = jeu / "maps" / f"{nom}.bsp"
    marque = travail / "atelier_maps_copiees.txt"
    nos = set(marque.read_text(encoding="utf8").split()) if marque.exists() else set()
    if cible.exists() and nom not in nos:
        raise SystemExit(f"garrysmod\\maps\\{nom}.bsp existe déjà et ne vient pas de l'Atelier : pas écrasé. "
                         f"Renomme le .vmf de ta map pour compiler sous un autre nom. (Le .bsp est dans {src.with_suffix('.bsp')})")
    shutil.copyfile(src.with_suffix(".bsp"), cible)
    nos.add(nom)
    marque.write_text("\n".join(sorted(nos)), encoding="utf8")
    print(f"--- terminé : garrysmod\\maps\\{nom}.bsp ({cible.stat().st_size // 1024} Ko). Dans Gmod : console, map {nom}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else ".", "--final" in sys.argv)
