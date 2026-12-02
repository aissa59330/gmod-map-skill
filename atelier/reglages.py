"""Réglages de CE PC (chemins des logiciels) et liste des projets de map connus.

reglages.json (à côté de ce fichier, propre à chaque PC, jamais partagé) :
    {"blender": "...", "gmod": "...", "claude": "..."}   un chemin vide ou absent = détection automatique
projets.json (idem) : {"projets": ["C:/.../ma_map", ...], "dernier": "..."}

Un projet = un dossier qui contient atelier.json (voir projet_exemple.json).
"""
import json, os, shutil, sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
F_REGLAGES = ICI / "reglages.json"
F_PROJETS = ICI / "projets.json"


def _lit(f, defaut):
    try:
        return json.loads(f.read_text(encoding="utf8"))
    except (OSError, ValueError):
        return defaut


def _ecrit(f, d):
    f.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf8")


# ---------------------------------------------------------------- détection automatique
def _version(p):
    """Tri « naturel » des dossiers de version (Blender 4.10 > 4.9)."""
    import re
    return [int(x) for x in re.findall(r"\d+", str(p))]


def detecte_blender():
    w = shutil.which("blender")
    if w:
        return w
    cands = []
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
        if base:
            cands += Path(base, "Blender Foundation").glob("*/blender.exe")
    cands += Path(os.environ.get("ProgramFiles", r"C:\Program Files"), "Steam", "steamapps", "common", "Blender").glob("blender.exe")
    return str(max(cands, key=_version)) if cands else ""


def _dossiers_steam():
    racines = []
    try:
        import winreg
        for cle, val in ((r"Software\Valve\Steam", "SteamPath"),):
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cle) as k:
                racines.append(Path(winreg.QueryValueEx(k, val)[0]))
    except OSError:
        pass
    racines.append(Path(r"C:\Program Files (x86)\Steam"))
    libs = []
    for r in racines:
        libs.append(r)
        vdf = r / "steamapps" / "libraryfolders.vdf"
        if vdf.exists():
            import re
            libs += [Path(m.replace("\\\\", "\\")) for m in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf8", errors="replace"))]
    vus, out = set(), []
    for l in libs:
        k = str(l).lower()
        if k not in vus:
            vus.add(k); out.append(l)
    return out


def detecte_gmod():
    for lib in _dossiers_steam():
        g = lib / "steamapps" / "common" / "GarrysMod"
        if (g / "garrysmod").is_dir():
            return str(g)
    return ""


def detecte_claude():
    w = shutil.which("claude")
    if w:
        return w
    for p in (Path.home() / ".local" / "bin" / "claude.exe", Path(os.environ.get("APPDATA", ""), "npm", "claude.cmd")):
        if p.exists():
            return str(p)
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Claude-Data"           # Claude livré avec l'application de bureau
    cands = list(base.glob("claude_*/claude-code/*/*/claude.exe"))
    return str(max(cands, key=lambda p: p.stat().st_mtime)) if cands else ""


_plumber = {}


def plumber_installe(blender):
    """On demande à Blender lui-même (le dossier AppData vu par Python peut être différent). Résultat gardé en mémoire."""
    if not blender:
        return False
    if blender not in _plumber:
        import subprocess
        code = ("import bpy;n=[k for k in bpy.context.preferences.addons.keys() if k.endswith('plumber')];"
                "print('PLUMBER', n[0] if n and hasattr(bpy.ops.import_scene, 'plumber_vmf') else '')")
        try:
            p = subprocess.run([blender, "-b", "--python-expr", code], capture_output=True, text=True,
                               encoding="utf8", errors="replace", timeout=90)
            ligne = next((l for l in p.stdout.splitlines() if l.startswith("PLUMBER")), "")
            nom = ligne[len("PLUMBER"):].strip()
            _plumber[blender] = bool(nom)
            _plumber[blender + "#module"] = nom
        except (OSError, subprocess.TimeoutExpired):
            _plumber[blender] = False
    return _plumber[blender]


def module_plumber(blender):
    """Nom du module Plumber dans Blender (ex. bl_ext.user_default.plumber), pour l'activer dans export_3d.py."""
    plumber_installe(blender)
    return _plumber.get(blender + "#module", "")


# ---------------------------------------------------------------- réglages
def reglages():
    """Chemins des logiciels : ceux écrits dans reglages.json, sinon détectés."""
    r = _lit(F_REGLAGES, {})
    out = {"python": sys.executable}
    for cle, det in (("blender", detecte_blender), ("gmod", detecte_gmod), ("claude", detecte_claude)):
        v = (r.get(cle) or "").strip()
        out[cle] = v if v and Path(v).exists() else det()
        out[cle + "_auto"] = not (v and Path(v).exists())
    return out


def enregistre_reglage(cle, valeur):
    r = _lit(F_REGLAGES, {})
    r[cle] = valeur
    _ecrit(F_REGLAGES, r)


def verif():
    """Ce qui est installé ou non, avec une aide en français pour chaque manque."""
    r = reglages()
    v = sys.version_info
    out = [dict(id="python", nom="Python 3.10 ou plus", ok=v >= (3, 10), detail=f"{v.major}.{v.minor}.{v.micro}",
                obligatoire=True, aide="Installe Python depuis python.org (coche « Add Python to PATH »).")]
    try:
        import srctools
        st = dict(ok=True, detail=getattr(srctools, "__version__", "présent"))
    except ImportError:
        st = dict(ok=False, detail="absent")
    out.append(dict(id="srctools", nom="srctools (lecture des maps Source)", obligatoire=True,
                    aide="Dans PowerShell : python -m pip install srctools", **st))
    out.append(dict(id="gmod", nom="Garry's Mod", ok=bool(r["gmod"]), detail=r["gmod"] or "introuvable", obligatoire=True,
                    aide="Installe Garry's Mod avec Steam, ou indique son dossier dans les réglages."))
    out.append(dict(id="blender", nom="Blender (vue « comme en jeu »)", ok=bool(r["blender"]), detail=r["blender"] or "introuvable",
                    obligatoire=False, aide="Facultatif : sans Blender, la map s'affiche en blocs de couleur. "
                                            "Installe-le depuis blender.org (version 4.2 ou plus)."))
    pl = plumber_installe(r["blender"])
    out.append(dict(id="plumber", nom="Plumber (extension Blender)", ok=pl,
                    detail="présent" if pl else ("absent" if r["blender"] else "Blender absent"), obligatoire=False,
                    aide="Facultatif : dans Blender, Édition > Préférences > Get Extensions, cherche « Plumber » et installe-le."))
    out.append(dict(id="claude", nom="Claude Code (console 🤖)", ok=bool(r["claude"]), detail=r["claude"] or "introuvable",
                    obligatoire=False, aide="Facultatif : installe l'application Claude ou Claude Code, puis connecte-toi."))
    return out


# ---------------------------------------------------------------- projets
def projets():
    d = _lit(F_PROJETS, {"projets": [], "dernier": ""})
    out = []
    for dossier in d.get("projets", []):
        f = Path(dossier) / "atelier.json"
        info = _lit(f, None)
        out.append(dict(dossier=dossier, ok=info is not None, nom=(info or {}).get("nom", Path(dossier).name),
                        description=(info or {}).get("description", ""), type=(info or {}).get("type", "?")))
    return out, d.get("dernier", "")


def ajoute_projet(dossier):
    dossier = str(Path(dossier).resolve())
    if not (Path(dossier) / "atelier.json").exists():
        return False
    d = _lit(F_PROJETS, {"projets": [], "dernier": ""})
    if dossier not in d["projets"]:
        d["projets"].append(dossier)
    d["dernier"] = dossier
    _ecrit(F_PROJETS, d)
    return True


def retire_projet(dossier):
    d = _lit(F_PROJETS, {"projets": [], "dernier": ""})
    cle = os.path.normcase(str(Path(dossier).resolve())) if dossier else ""
    d["projets"] = [p for p in d["projets"] if os.path.normcase(p) != cle]
    if d.get("dernier") and os.path.normcase(d["dernier"]) == cle:
        d["dernier"] = ""
    _ecrit(F_PROJETS, d)


def choisit_dossier(titre=None):
    """Fenêtre Windows « choisir un dossier » (dans un Python à part : tkinter n'aime pas les fils)."""
    import subprocess
    titre = titre or "Dossier de la map (avec atelier.json ou un fichier .vmf)"
    code = ("import sys, tkinter as t, tkinter.filedialog as f; r=t.Tk(); r.withdraw(); r.attributes('-topmost', True); "
            "print(f.askdirectory(title=sys.argv[1]) or '')")
    p = subprocess.run([sys.executable, "-c", code, titre], capture_output=True, text=True, encoding="utf8")
    return p.stdout.strip()
