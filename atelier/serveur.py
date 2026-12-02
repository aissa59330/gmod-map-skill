"""Atelier de map Gmod : serveur local (Python standard + srctools).

    lancer.bat   (ou : python serveur.py [--port 8765])   puis ouvrir http://localhost:8765

Au démarrage, la page demande quelle map modifier. Une map = un dossier avec un fichier atelier.json
(voir projet_exemple.json) : il dit où sont les retouches, comment générer et compiler, où est le contenu.
Les modifications sont écrites dans le fichier de retouches du projet (le code du générateur n'est pas touché)
et chaque action est notée dans <travail>/editeur_journal.txt (Claude la lit pour suivre les modifications).
Les chemins des logiciels (Blender, Gmod, Claude) sont détectés tout seuls : voir reglages.py.
"""
import hashlib, json, os, re, shutil, struct, subprocess, sys, threading, time
import reglages as RG
import inventaire as INV
import emprunt as EMP
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ICI = Path(__file__).resolve().parent
PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8765
EXPORT_3D = ICI / "export_3d.py"

# ---------------------------------------------------------------- projet ouvert (tout est relatif à son dossier)
PROJET = None          # contenu de atelier.json + "dossier"
RACINE = ICI           # dossier du projet ouvert
RETOUCHES = EXPORT = RELIEF_BIN = JOURNAL = LOG_GEN = LOG_COMP = LOG_VBSP = DOSSIER_3D = MONDE = None
CONTENUS = []
BLENDER = None


def ouvre_projet(dossier):
    """Charge atelier.json et place tous les chemins de l'éditeur sur ce projet."""
    global PROJET, RACINE, RETOUCHES, EXPORT, RELIEF_BIN, JOURNAL, LOG_GEN, LOG_COMP, LOG_VBSP, DOSSIER_3D, MONDE
    global CONTENUS, BLENDER, _modeles
    racine = Path(dossier).resolve()
    pj = json.loads((racine / "atelier.json").read_text(encoding="utf8"))
    pj["dossier"] = str(racine)
    c = lambda cle, defaut: (racine / pj.get(cle, defaut)).resolve()
    travail = c("travail", "build")
    travail.mkdir(parents=True, exist_ok=True)
    RACINE, PROJET = racine, pj
    RETOUCHES = c("retouches", "atelier_retouches.json")
    EXPORT = c("objets", "build/editeur_objets.json")
    RELIEF_BIN = c("relief", "build/editeur_relief.bin")
    LOG_VBSP = c("log_vbsp", "logs/compile.log")
    JOURNAL, LOG_GEN, LOG_COMP = travail / "editeur_journal.txt", travail / "log_gen.txt", travail / "log_editeur_compile.txt"
    DOSSIER_3D = travail / "editeur"
    MONDE = DOSSIER_3D / "monde.glb"
    CONTENUS = [(racine / x).resolve() for x in pj.get("contenu", [])]
    BLENDER = RG.reglages()["blender"] or None
    _modeles = None
    for t in taches:
        if taches[t] is not None and taches[t]["etat"] != "en cours":
            taches[t] = None
    console.update(session=None)
    console["ev"].clear()
    RG.ajoute_projet(str(racine))


def env_outils():
    """Variables pour Blender (export_3d.py) et les scripts : contenu du projet, module Plumber, dossier de Gmod."""
    env = dict(os.environ, PYTHONIOENCODING="utf8", ATELIER_CONTENU=os.pathsep.join(str(c) for c in CONTENUS))
    if BLENDER:
        env["ATELIER_PLUMBER"] = RG.module_plumber(BLENDER)
    r = RG.reglages()
    if r["gmod"]:
        env["ATELIER_GMOD"] = r["gmod"]
    return env


def commande_projet(cle):
    """Commande du projet (generer / compiler) avec {python} remplacé par le Python de l'éditeur."""
    c = PROJET.get(cle)
    if not c:
        return None
    return [sys.executable if x == "{python}" else x.replace("{atelier}", str(ICI)) for x in c]


def limites():
    """Jauges des limites Source lues dans le dernier log de compilation (vbsp)."""
    out = {}
    if LOG_VBSP.exists():
        import re
        for l in LOG_VBSP.read_text(encoding="utf8", errors="replace").splitlines():
            m = re.match(r"\s*(planes|brushes|brushsides|entities|models|texinfos|leaves|dispinfos|vertexes|faces)\s+(\d+)/(\d+)", l)
            if m:
                out[m.group(1)] = [int(m.group(2)), int(m.group(3))]
        out["_date"] = LOG_VBSP.stat().st_mtime
    return out

verrou = threading.Lock()
taches = {"generer": None, "compiler": None, "modeles": None}
_modeles = None


def journal(texte):
    with open(JOURNAL, "a", encoding="utf8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + texte + "\n")


def versions():
    """Dates de modification : l'éditeur recharge quand le générateur ou Claude change quelque chose."""
    v = {c: (f.stat().st_mtime if f.exists() else 0)
         for c, f in (("export", EXPORT), ("relief", RELIEF_BIN), ("retouches", RETOUCHES), ("monde", MONDE))}
    # modèles 3D (.glb) : un nouveau fichier peut arriver sans tâche « modeles » (aperçu déjà fait, recopié tout de suite)
    d = DOSSIER_3D / "modeles"
    try:
        dates = [e.stat().st_mtime for e in os.scandir(d) if e.name.endswith(".glb")] if d.exists() else []
    except OSError:
        dates = []
    v["modeles3d"] = f"{len(dates)}:{max(dates, default=0)}"
    return v


def lit_retouches():
    if RETOUCHES.exists():
        r = json.loads(RETOUCHES.read_text(encoding="utf8"))
    else:
        r = {"objets": {}, "ajouts": [], "modeles": {}, "dantooine": {}}
    # textures fixes par modèle emprunté (textures_emprunts.json, jamais réécrit par l'éditeur)
    f = RETOUCHES.with_name("textures_emprunts.json")
    if f.exists():
        try:
            fixes = json.loads(f.read_text(encoding="utf8"))
        except Exception:
            fixes = {}
        for a in r.get("ajouts", []):
            t = fixes.get(a.get("k"))
            if t:
                a["textures"] = {**t.get("textures", {}), **(a.get("textures") or {})}
                if t.get("teinte"):
                    a.setdefault("teinte", t["teinte"])
                if t.get("props_retires"):
                    a["props_retires"] = t["props_retires"]
    return r


def ecrit_retouches(d):
    tmp = RETOUCHES.with_suffix(".tmp")
    tmp.write_text(json.dumps(retire_fixes(json.loads(json.dumps(d))), indent=1, ensure_ascii=False), encoding="utf8")
    os.replace(tmp, RETOUCHES)
    return retient_version()


# ---- retouches modifiées à deux (la page et le Claude de l'éditeur) : fusion au lieu d'écraser
# La page renvoie TOUT retouches.json à chaque geste. Si Claude a écrit le fichier entre-temps, l'ancienne copie
# de la page effaçait son travail. On garde ce que la page a reçu (par version = date du fichier) et on fusionne :
# ce que seule la page a changé + ce que seul Claude a changé ; si les deux ont changé la même valeur, la page gagne.
_instantanes = {}
_ABSENT = object()


def version_retouches():
    return RETOUCHES.stat().st_mtime if RETOUCHES.exists() else 0


def retient_version():
    """Lit retouches.json, le garde comme base d'une future fusion, renvoie (version, retouches)."""
    v = version_retouches()
    r = lit_retouches()
    _instantanes[v] = json.loads(json.dumps(r))
    while len(_instantanes) > 30:
        del _instantanes[next(iter(_instantanes))]
    return v, r


def fusion3(base, mien, autre):
    if mien == autre:
        return mien
    if mien == base:
        return autre
    if autre == base:
        return mien
    if isinstance(mien, dict) and isinstance(autre, dict):
        b = base if isinstance(base, dict) else {}
        out = {}
        for k in list(autre) + [k for k in mien if k not in autre]:
            v = fusion3(b.get(k, _ABSENT), mien.get(k, _ABSENT), autre.get(k, _ABSENT))
            if v is not _ABSENT:
                out[k] = v
        return out
    avec_id = lambda l: isinstance(l, list) and all(isinstance(e, dict) and "id" in e for e in l)
    if avec_id(mien) and avec_id(autre):
        par = lambda l: {e["id"]: e for e in l} if avec_id(l) else {}
        return list(fusion3(par(base), par(mien), par(autre)).values())
    return mien


def retire_fixes(r):
    """Ne recopie pas dans retouches.json les textures venues de textures_emprunts.json (sinon elles le masqueraient)."""
    f = RETOUCHES.with_name("textures_emprunts.json")
    try:
        fixes = json.loads(f.read_text(encoding="utf8")) if f.exists() else {}
    except Exception:
        return r
    for a in r.get("ajouts", []):
        t = fixes.get(a.get("k"))
        if not t:
            continue
        tx = {o: n for o, n in (a.get("textures") or {}).items() if t.get("textures", {}).get(o) != n}
        if tx:
            a["textures"] = tx
        else:
            a.pop("textures", None)
        if t.get("teinte") and a.get("teinte") == t["teinte"]:
            a.pop("teinte", None)
        a.pop("props_retires", None)
    return r


def liste_modeles():
    """{chemin « models/... .mdl » : dossier de contenu} pour tous les dossiers de contenu du projet."""
    global _modeles
    if _modeles is None:
        m = {}
        for cont in CONTENUS:
            base = cont / "models"
            if base.exists():
                for f in base.rglob("*.mdl"):
                    m.setdefault(str(f.relative_to(cont)).replace("\\", "/"), cont)
        _modeles = dict(sorted(m.items()))
    return _modeles


# ---------------------------------------------------------------- modèles des maps installées (inventaire.py)
inv_etat = {"etat": "", "msg": ""}


def lance_inventaire():
    if inv_etat["etat"] == "en cours":
        return
    inv_etat.update(etat="en cours", msg="début")

    def fil():
        try:
            INV.fait_inventaire(progres=lambda m: inv_etat.update(msg=m))
            inv_etat.update(etat="prêt", msg="")
        except BaseException as e:
            inv_etat.update(etat="erreur", msg=str(e))
    threading.Thread(target=fil, daemon=True).start()


def monte(dossier, garder):
    """Ajoute un dossier de contenu (copie locale d'un addon) au projet : pour l'aperçu seulement, ou pour de bon
    (écrit dans atelier.json, pour que la génération et la compilation le trouvent)."""
    global _modeles
    dossier = Path(dossier).resolve()
    if dossier not in CONTENUS:
        CONTENUS.append(dossier)
    _modeles = None
    if garder:
        f = RACINE / "atelier.json"
        pj = json.loads(f.read_text(encoding="utf8"))
        liste = pj.setdefault("contenu", [])
        if all((RACINE / c).resolve() != dossier for c in liste):
            liste.append(str(dossier).replace("\\", "/"))
            f.write_text(json.dumps(pj, indent=1, ensure_ascii=False), encoding="utf8")
            PROJET["contenu"] = liste


# ---------------------------------------------------------------- vignettes (petites images des modèles des maps installées)
VIGNETTES = INV.CACHE / "vignettes"          # communes à tous les projets
vig_etat = {"en_cours": False, "fait": 0, "total": 0, "faits": [], "msg": ""}
verrou_vig = threading.Lock()


def nom_vig(chemin):
    return hashlib.sha1(chemin.lower().encode("utf8")).hexdigest()[:16]


def a_vignette(chemin):
    n = nom_vig(chemin)
    return (VIGNETTES / (n + ".png")).exists() or (VIGNETTES / (n + ".rate")).exists()


def fait_vignettes(chemins):
    """Fil : copie locale des modèles puis rendu dans plusieurs Blender EN MÊME TEMPS (un par cœur libre).
    Blender n'utilise qu'un cœur pour ces petites images : 6 Blender en parallèle = ~6 fois plus vite."""
    from concurrent.futures import ThreadPoolExecutor
    inv = INV.charge()
    verrou_n = threading.Lock()
    try:
        VIGNETTES.mkdir(parents=True, exist_ok=True)
        vig_etat.update(fait=0, total=len(chemins), faits=[], msg="copie des modèles…")
        a_faire, dossiers = {}, set()
        for c in chemins:
            try:
                d, _ = INV.copie_locale(inv, c)
                if d:
                    dossiers.add(str(d))
                a_faire[nom_vig(c)] = c
            except Exception as e:
                (VIGNETTES / (nom_vig(c) + ".rate")).write_text(str(e)[:300], encoding="utf8")
                vig_etat["fait"] += 1
        if not a_faire:
            return
        env = env_outils()
        env["ATELIER_CONTENU"] = os.pathsep.join(sorted(dossiers) + [str(c) for c in CONTENUS])
        n_blender = max(1, min(6, (os.cpu_count() or 4) // 2, len(a_faire) // 8 or 1))
        # paquets de 40 max : un Blender qui plante ne perd pas tout, et la charge reste équilibrée
        noms = list(a_faire)
        taille = max(1, min(40, -(-len(noms) // n_blender)))
        paquets = [{n: a_faire[n] for n in noms[i:i + taille]} for i in range(0, len(noms), taille)]
        vig_etat["msg"] = f"images ({n_blender} Blender en même temps)…"

        def un_paquet(k):
            liste = VIGNETTES / f"liste_{k}.json"
            liste.write_text(json.dumps(paquets[k]), encoding="utf8")
            p = subprocess.Popen([str(BLENDER), "-b", "-P", str(EXPORT_3D), "--", "vignettes", str(liste), str(VIGNETTES), "128"],
                                 cwd=RACINE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                                 text=True, encoding="utf8", errors="replace")
            lignes = []
            for ligne in p.stdout:
                lignes.append(ligne)
                if ligne.startswith(("VIGNETTE ", "VIGNETTE_ERREUR ")):
                    with verrou_n:
                        vig_etat["fait"] += 1
                        if ligne.startswith("VIGNETTE "):
                            vig_etat["faits"].append(ligne.split()[1])
            p.wait()
            liste.unlink(missing_ok=True)
            return "".join(lignes[-40:])

        with ThreadPoolExecutor(n_blender) as pool:
            fins = list(pool.map(un_paquet, range(len(paquets))))
        (VIGNETTES / "log.txt").write_text("\n----\n".join(fins), encoding="utf8")
        vig_etat["msg"] = ""
    except Exception as e:
        vig_etat["msg"] = f"erreur : {e}"
    finally:
        vig_etat["en_cours"] = False


def prepare_installe(chemin, garder):
    """Copie locale d'un modèle d'une map installée puis montage. Renvoie l'addon Workshop d'origine (ou None)."""
    inv = INV.charge()
    if not inv:
        raise ValueError("inventaire pas encore prêt")
    dossier, addon = INV.copie_locale(inv, chemin)
    monte(dossier, garder)
    return addon


# ---------------------------------------------------------------- bâtiments en blocs d'autres maps (emprunt.py)
verrou_emprunt = threading.Lock()
emprunt_etat = {"msg": ""}


def ecrit_pack_emprunts(modeles):
    """<travail>/pack_emprunts.txt : fichiers des morceaux empruntés à embarquer dans la map (bspzip -addlist)."""
    f = Path(PROJET["dossier"]) / PROJET.get("travail", "build") / "pack_emprunts.txt"
    lignes = EMP.liste_pack(modeles, RACINE)
    if lignes:
        f.write_text("\n".join(lignes) + "\n", encoding="utf8")
    elif f.exists():
        f.unlink()


def decoupe_emprunt(d):
    inv = INV.charge()
    if not inv:
        raise ValueError("inventaire pas encore prêt")
    m = EMP.trouve_map(inv, d.get("map", ""))
    with verrou_emprunt:
        f, info = EMP.decoupe(m, d["r"], d["z"], CONTENUS, progres=lambda x: emprunt_etat.update(msg=x))
    monte(info["contenu"], False)
    return m, f, info


def lit_mdl(chemin):
    """Boîte et drapeaux depuis l'en-tête MDL (studiohdr_t)."""
    f = liste_modeles()[chemin] / chemin
    with open(f, "rb") as h:
        d = h.read(160)
    if d[:4] != b"IDST":
        raise ValueError("ce n'est pas un modèle Source")
    hmin, hmax = struct.unpack_from("<3f", d, 104), struct.unpack_from("<3f", d, 116)
    vmin, vmax = struct.unpack_from("<3f", d, 128), struct.unpack_from("<3f", d, 140)
    flags = struct.unpack_from("<i", d, 152)[0]
    mn, mx = (vmin, vmax) if any(vmin) or any(vmax) else (hmin, hmax)
    return dict(chemin=chemin, min=[round(v, 1) for v in mn], max=[round(v, 1) for v in mx],
                phy=f.with_suffix(".phy").exists(), statique=bool(flags & 0x10))




def etat_taches():
    out = {}
    for nom in taches:
        t = taches[nom]
        out[nom] = "prêt" if t is None else t["etat"]
    return out


def lance(nom, commandes, log):
    """Lance des commandes l'une après l'autre (dans un fil) ; s'arrête à la première erreur."""
    t = taches.get(nom)
    if t is not None and t["etat"] == "en cours":
        return False
    etat = {"etat": "en cours"}
    taches[nom] = etat

    def fil():
        env = env_outils()
        with open(log, "w", encoding="utf8") as f:
            for c in commandes:
                f.write("> " + " ".join(str(x) for x in c[1:4]) + "\n"); f.flush()
                if subprocess.run(c, cwd=RACINE, stdout=f, stderr=subprocess.STDOUT, env=env).returncode:
                    etat["etat"] = "erreur"
                    return
        etat["etat"] = "prêt"
    threading.Thread(target=fil, daemon=True).start()
    return True


def cmd_monde():
    if not BLENDER or not PROJET.get("vmf"):
        return None
    return [str(BLENDER), "-b", "-P", str(EXPORT_3D), "--", "monde", str(RACINE / PROJET["vmf"]), str(MONDE)]


def cle_variante(k, textures):
    """Nom du modèle 3D d'un bâtiment emprunté retexturé (même calcul que varianteCle() dans index.html)."""
    s = k + "|" + ";".join(f"{a}={b}" for a, b in sorted((str(a).lower(), str(b).lower()) for a, b in textures.items()))
    h = 0x811C9DC5
    for o in s.encode("utf8"):
        h = ((h ^ o) * 0x01000193) & 0xFFFFFFFF
    return f"{k}__t{h:08x}"


def variantes_textures(r):
    """{nom du modèle 3D: "morceau:<vmf retexturé>"} pour les bâtiments posés dont les textures ont été changées."""
    out = {}
    for a in r.get("ajouts", []):
        t, m = a.get("textures"), r.get("modeles", {}).get(a.get("k"), {})
        if not t or not str(m.get("chemin", "")).startswith("morceau:"):
            continue
        cle = cle_variante(a["k"], t)
        f = DOSSIER_3D / "variantes" / (cle + ".vmf")
        src = (RACINE / m["chemin"][8:]).resolve()
        if not src.exists():
            continue
        t2 = {str(x).lower(): y for x, y in t.items()}
        txt = re.sub(r'("material" ")([^"]*)(")', lambda g: g[1] + t2.get(g[2].lower(), g[2]) + g[3],
                     src.read_text(encoding="utf8", errors="replace"))
        retires = a.get("props_retires")
        if retires:                                   # objets d'origine enlevés (textures_emprunts.json)
            rx = re.compile("|".join(retires), re.I)
            txt = re.sub(r'(?m)^entity\r?\n\{\r?\n(?:(?!^\})[\s\S])*?^\}\r?\n',
                         lambda g: "" if (mo := re.search(r'"model" "([^"]*)"', g[0])) and '"classname" "prop_' in g[0]
                         and rx.search(mo[1]) else g[0], txt)
        if not f.exists() or f.read_text(encoding="utf8", errors="replace") != txt:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(txt, encoding="utf8")
            (DOSSIER_3D / "modeles" / (cle + ".glb")).unlink(missing_ok=True)   # aperçu 3D à refaire
        out[cle] = "morceau:" + str(f)
    return out


def cmd_modeles(manquants_seulement=True):
    """Exporte en .glb les modèles du catalogue (et importés) qui n'ont pas encore de fichier 3D."""
    liste = {}
    if EXPORT.exists():
        liste.update({k: c["chemin"] for k, c in json.loads(EXPORT.read_text(encoding="utf8"))["catalogue"].items()})
    r = lit_retouches()
    liste.update({k: m["chemin"] for k, m in r.get("modeles", {}).items()})
    liste.update(variantes_textures(r))
    if manquants_seulement:
        liste = {k: c for k, c in liste.items() if not (DOSSIER_3D / "modeles" / (k + ".glb")).exists()}
    if not liste or not BLENDER:
        return None
    DOSSIER_3D.mkdir(parents=True, exist_ok=True)
    f = DOSSIER_3D / "liste_modeles.json"
    f.write_text(json.dumps(liste), encoding="utf8")
    return [str(BLENDER), "-b", "-P", str(EXPORT_3D), "--", "modeles", str(f), str(DOSSIER_3D / "modeles")]


verrou_apercu = threading.Lock()


def nom_apercu(chemin):
    return hashlib.sha1(chemin.lower().encode("utf8")).hexdigest()[:16]


def apercu(chemin):
    """Exporte UN modèle en .glb (Blender, ≈10 s la première fois, ensuite en cache). None si échec."""
    dossier = DOSSIER_3D / "apercus"
    f = dossier / (nom_apercu(chemin) + ".glb")
    if f.exists():
        return f
    if not BLENDER:
        return None
    with verrou_apercu:                    # un seul Blender d'aperçu à la fois
        if f.exists():
            return f
        dossier.mkdir(parents=True, exist_ok=True)
        liste = dossier / "liste.json"
        liste.write_text(json.dumps({f.stem: chemin}), encoding="utf8")
        with open(dossier / "log.txt", "w", encoding="utf8") as log:
            subprocess.run([str(BLENDER), "-b", "-P", str(EXPORT_3D), "--", "modeles", str(liste), str(dossier)],
                           cwd=RACINE, stdout=log, stderr=subprocess.STDOUT, env=env_outils())
    return f if f.exists() else None


# ---------------------------------------------------------------- console Claude (Claude Code en ligne de commande)
CONSIGNES = """Tu réponds dans la console de l'Atelier (éditeur 3D de maps Gmod), projet ouvert : « {nom} ».
Réponds TOUJOURS en français simple et court : l'utilisateur ne comprend pas forcément l'anglais.
- Les retouches à la main sont dans {retouches} (coordonnées MONDE, unités Hammer) :
  objets {{id: {{x, y, yaw, dz}} | {{supprime: true}}}} ; ajouts [{{id, k, x, y, yaw, dz}}] ;
  modeles {{nom: {{chemin, min, max, phy, statique}}}}. Catalogue et objets posés : {objets}.
- L'éditeur relit ce fichier tout seul quand tu l'écris (la vue se met à jour en ~3 s). Pour que la MAP change vraiment,
  l'utilisateur clique « ⚙ Générer » dans l'éditeur (tu ne lances pas la génération toi-même).
- Ne touche à rien dans le dossier de Garry's Mod, n'installe rien, ne fais aucun commit.
- Dis en une phrase ce que tu as changé (quel fichier, quels objets)."""


def consignes():
    def rel(f):
        try:
            return str(f.relative_to(RACINE)).replace("\\", "/")
        except ValueError:
            return str(f)
    t = CONSIGNES.format(nom=PROJET.get("nom", "?"), retouches=rel(RETOUCHES), objets=rel(EXPORT))
    return t + ("\n- Particularités de ce projet : " + PROJET["consignes"] if PROJET.get("consignes") else "")

console = {"session": None, "en_cours": False, "ev": [], "proc": None}
verrou_console = threading.Lock()


def trouve_claude():
    return RG.reglages()["claude"] or None


def ev_console(type_, texte):
    with verrou_console:
        console["ev"].append({"n": len(console["ev"]), "type": type_, "texte": texte, "t": time.time()})


def resume_outil(nom, entree):
    for cle in ("file_path", "path", "pattern", "command"):
        if cle in entree:
            v = str(entree[cle]).replace(str(RACINE) + os.sep, "").replace(str(RACINE).replace(os.sep, "/") + "/", "")
            return f"{nom} {v[:120]}"
    return nom


def lance_console(message):
    exe = trouve_claude()
    if not exe:
        ev_console("erreur", "Claude Code est introuvable sur ce PC.")
        return
    cmd = [exe, "-p", "--output-format", "stream-json", "--verbose", "--permission-mode", "acceptEdits",
           "--allowedTools", "Read", "Edit", "Write", "Glob", "Grep",
           "--append-system-prompt", consignes()]
    if console["session"]:
        cmd += ["--resume", console["session"]]
    console["en_cours"] = True

    def fil():
        try:
            p = subprocess.Popen(cmd, cwd=RACINE, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            console["proc"] = p
            p.stdin.write(message.encode("utf8")); p.stdin.close()
            for ligne in p.stdout:
                try:
                    d = json.loads(ligne.decode("utf8", errors="replace"))
                except ValueError:
                    continue
                if d.get("session_id"):
                    console["session"] = d["session_id"]
                if d.get("type") == "assistant" and d["message"].get("model") != "<synthetic>":
                    for b in d["message"].get("content", []):
                        if b.get("type") == "text" and b["text"].strip():
                            ev_console("texte", b["text"].strip())
                        elif b.get("type") == "tool_use":
                            ev_console("outil", resume_outil(b["name"], b.get("input", {})))
                elif d.get("type") == "result":
                    r = d.get("result") or ""
                    if d.get("is_error"):
                        if "logged in" in r.lower() or "login" in r.lower():
                            ev_console("connexion", r)
                        else:
                            ev_console("erreur", r or "erreur")
            p.wait()
        except Exception as e:
            ev_console("erreur", str(e))
        finally:
            console["en_cours"] = False
            console["proc"] = None
            ev_console("fin", "")
    threading.Thread(target=fil, daemon=True).start()


def queue(fichier, n=12):
    if not fichier.exists():
        return ""
    return "\n".join(fichier.read_text(encoding="utf8", errors="replace").splitlines()[-n:])


class Gestion(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _envoie(self, code, corps, type_="application/json; charset=utf-8"):
        if isinstance(corps, (dict, list)):
            corps = json.dumps(corps, ensure_ascii=False).encode("utf8")
        elif isinstance(corps, str):
            corps = corps.encode("utf8")
        self.send_response(code)
        self.send_header("Content-Type", type_)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def _json(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n).decode("utf8")) if n else {}

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            return self._envoie(200, (ICI / "index.html").read_bytes(), "text/html; charset=utf-8")
        if u.path == "/api/accueil":
            liste, dernier = RG.projets()
            actuel = dict(nom=PROJET.get("nom"), dossier=PROJET["dossier"]) if PROJET else None
            return self._envoie(200, dict(projets=liste, dernier=dernier, actuel=actuel, reglages=RG.reglages(),
                                          defaut_parent=str(Path.home() / "Documents" / "Maps Atelier")))
        if u.path == "/api/verif":
            return self._envoie(200, RG.verif())
        if PROJET is None:
            return self._envoie(409, {"erreur": "aucune map ouverte", "accueil": True})
        if u.path == "/relief.bin":
            if not RELIEF_BIN.exists():
                return self._envoie(404, {"erreur": "relief absent : régénère la map"})
            return self._envoie(200, RELIEF_BIN.read_bytes(), "application/octet-stream")
        if u.path.startswith("/3d/"):
            f = (DOSSIER_3D / u.path[4:]).resolve()
            if DOSSIER_3D.resolve() not in f.parents or not f.exists() or f.suffix != ".glb":
                return self._envoie(404, {"erreur": "fichier 3D absent"})
            return self._envoie(200, f.read_bytes(), "model/gltf-binary")
        if u.path == "/api/modeles3d":
            d = DOSSIER_3D / "modeles"
            return self._envoie(200, {p.stem: p.stat().st_mtime for p in d.glob("*.glb")} if d.exists() else {})
        if u.path == "/api/limites":
            return self._envoie(200, limites())
        if u.path == "/api/etat":
            objets = json.loads(EXPORT.read_text(encoding="utf8")) if EXPORT.exists() else None
            vr, rr = retient_version()
            return self._envoie(200, dict(export=objets, retouches=rr, retouches_version=vr, taches=etat_taches(),
                                          export_date=EXPORT.stat().st_mtime if EXPORT.exists() else 0))
        if u.path == "/api/taches":
            return self._envoie(200, dict(taches=etat_taches(), log_gen=queue(LOG_GEN), log_comp=queue(LOG_COMP),
                                          log_modeles=queue(DOSSIER_3D / "log_modeles.txt", 4),
                                          versions=versions()))
        if u.path == "/api/console":
            n = int(parse_qs(u.query).get("depuis", ["0"])[0])
            with verrou_console:
                ev = console["ev"][n:]
            return self._envoie(200, dict(ev=ev, en_cours=console["en_cours"], session=console["session"],
                                          claude=trouve_claude()))
        if u.path == "/api/inventaire":
            p = parse_qs(u.query)
            inv = INV.charge()
            if inv is None and inv_etat["etat"] != "erreur":
                lance_inventaire()
            if inv is None:
                return self._envoie(200, dict(pret=False, etat=inv_etat["etat"], msg=inv_etat["msg"]))
            g = lambda k, v="": p.get(k, [v])[0]
            total, tout, par_type, par_map = INV.recherche(inv, g("q"), carte=g("carte"), genre=g("type"),
                                                           taille_min=int(g("taille", "400") or 0), limite=10 ** 6)
            res = tout[int(g("debut", "0")):int(g("debut", "0")) + 100]
            for m in res:
                n = nom_vig(m["chemin"])
                m["vn"], m["vig"] = n, (VIGNETTES / (n + ".png")).exists()
            sans_vig = sum(1 for m in tout if not a_vignette(m["chemin"])) if BLENDER else 0
            return self._envoie(200, dict(pret=True, etat=inv_etat["etat"], msg=inv_etat["msg"], total=total, modeles=res,
                                          debut=int(g("debut", "0")), par_type=par_type, par_map=par_map, types=INV.TYPES,
                                          sans_vig=sans_vig, vig_en_cours=vig_etat["en_cours"],
                                          date=inv.get("date", 0), nb_maps=sum(len(a["maps"]) for a in inv["addons"])))
        if u.path.startswith("/vignette/"):
            n = u.path[10:].removesuffix(".png")
            f = VIGNETTES / (n + ".png")
            if not n.isalnum() or not f.exists():
                return self._envoie(404, {"erreur": "pas d'image"})
            return self._envoie(200, f.read_bytes(), "image/png")
        if u.path == "/api/vignettes/etat":
            return self._envoie(200, vig_etat)
        if u.path == "/api/emprunt/maps":
            inv = INV.charge()
            if inv is None:
                return self._envoie(200, {"pret": False})
            return self._envoie(200, {"pret": True, "maps": EMP.maps_disponibles(inv)})
        if u.path == "/api/emprunt/etat":
            return self._envoie(200, emprunt_etat)
        if u.path == "/api/modeles":
            q = parse_qs(u.query).get("q", [""])[0].lower().split()
            res = [m for m in liste_modeles() if all(t in m.lower() for t in q)]
            return self._envoie(200, dict(total=len(res), modeles=res[:150]))
        return self._envoie(404, {"erreur": "inconnu"})

    def do_POST(self):
        global PROJET
        u = urlparse(self.path)
        try:
            d = self._json()
        except Exception as e:
            return self._envoie(400, {"erreur": f"JSON illisible : {e}"})
        if u.path == "/api/choisir_dossier":
            return self._envoie(200, {"dossier": RG.choisit_dossier(d.get("titre"))})
        if u.path in ("/api/projet/ouvrir", "/api/projet/ajouter", "/api/projet/depuis_vmf", "/api/projet/nouveau"):
            if any(t and t["etat"] == "en cours" for t in taches.values()):
                return self._envoie(200, {"ok": False, "erreur": "une génération ou compilation est en cours"})
            import nouvelle_map as NM
            if u.path.endswith("nouveau"):
                try:
                    dossier = str(NM.cree(d.get("parent", ""), (d.get("nom") or "").strip().lower(),
                                          d.get("taille", "moyenne"), d.get("sol", "herbe")))
                except (ValueError, OSError) as e:
                    return self._envoie(200, {"ok": False, "erreur": str(e)})
            elif u.path.endswith("depuis_vmf"):
                dossier = d.get("dossier", "")
                try:
                    NM.projet_depuis_vmf(dossier, d.get("source", ""))
                except (ValueError, OSError) as e:
                    return self._envoie(200, {"ok": False, "erreur": str(e)})
            else:
                dossier = d.get("dossier") or (RG.choisit_dossier() if u.path.endswith("ajouter") else "")
            if not dossier:
                return self._envoie(200, {"ok": False, "erreur": "aucun dossier choisi"})
            if not (Path(dossier) / "atelier.json").exists():
                vmfs = sorted({str(f.relative_to(dossier)).replace("\\", "/")
                               for motif in ("*.vmf", "*/*.vmf", "*/*/*.vmf") for f in Path(dossier).glob(motif)
                               if "atelier_build" not in f.parts and "build" not in f.parts[-2:-1]})
                if not vmfs:
                    return self._envoie(200, {"ok": False, "erreur": "ce dossier ne contient ni atelier.json ni map .vmf"})
                return self._envoie(200, {"ok": False, "choix_vmf": vmfs[:40], "dossier": str(Path(dossier).resolve())})
            try:
                ouvre_projet(dossier)
            except Exception as e:
                return self._envoie(200, {"ok": False, "erreur": f"atelier.json illisible : {e}"})
            if PROJET.get("type") == "vmf" and not EXPORT.exists():   # 1re ouverture : lecture de la map (quelques secondes)
                p = subprocess.run(commande_projet("generer"), cwd=RACINE, capture_output=True, text=True,
                                   encoding="utf8", errors="replace", env=env_outils(), timeout=600)
                LOG_GEN.write_text(p.stdout + p.stderr, encoding="utf8")
                if p.returncode != 0:
                    return self._envoie(200, {"ok": False, "erreur": "lecture de la map impossible : "
                                              + (p.stderr or p.stdout).strip().splitlines()[-1][:300]})
                fond = [c for c in (cmd_monde(), cmd_modeles()) if c]
                if fond:
                    lance("generer", fond, LOG_GEN)
            return self._envoie(200, {"ok": True, "nom": PROJET.get("nom")})
        if u.path == "/api/projet/retirer":
            RG.retire_projet(d.get("dossier", ""))
            return self._envoie(200, {"ok": True})
        if u.path == "/api/projet/fermer":
            if any(t and t["etat"] == "en cours" for t in taches.values()):
                return self._envoie(200, {"ok": False, "erreur": "une génération ou compilation est en cours"})
            PROJET = None
            return self._envoie(200, {"ok": True})
        if u.path == "/api/reglages":
            if d.get("cle") not in ("blender", "gmod", "claude"):
                return self._envoie(400, {"erreur": "réglage inconnu"})
            RG.enregistre_reglage(d["cle"], (d.get("valeur") or "").strip())
            return self._envoie(200, {"ok": True, "reglages": RG.reglages()})
        if PROJET is None:
            return self._envoie(409, {"erreur": "aucune map ouverte", "accueil": True})
        if u.path == "/api/retouches":
            with verrou:
                r = d["retouches"]
                for cle, vide in (("objets", {}), ("ajouts", []), ("modeles", {}), ("dantooine", {})):
                    r.setdefault(cle, vide)
                fusionne = False
                if version_retouches() != d.get("base"):      # le fichier a changé depuis que la page l'a lu (Claude)
                    base = _instantanes.get(d.get("base"), _ABSENT)
                    r = fusion3(base, r, lit_retouches())
                    fusionne = True
                v, r = ecrit_retouches(r)
                if d.get("action"):
                    journal(d["action"])
            rep = {"ok": True, "version": v}
            if fusionne:
                rep["retouches"] = r                        # la page reprend la version fusionnée
            return self._envoie(200, rep)
        if u.path == "/api/vignettes":
            inv = INV.charge()
            if not inv or not BLENDER:
                return self._envoie(200, {"ok": False, "erreur": "inventaire pas prêt ou Blender absent"})
            if not d.get("carte"):                       # images faites map par map (celle choisie dans le sélecteur)
                return self._envoie(200, {"ok": False, "erreur": "choisis une map"})
            _, tout, _, _ = INV.recherche(inv, d.get("q", ""), carte=d.get("carte", ""), genre=d.get("type", ""),
                                          taille_min=int(d.get("taille") or 0), limite=10 ** 6)
            chemins = [m["chemin"] for m in tout if not a_vignette(m["chemin"])]
            with verrou_vig:
                if vig_etat["en_cours"]:
                    return self._envoie(200, {"ok": False, "erreur": "des images sont déjà en préparation"})
                if not chemins:
                    return self._envoie(200, {"ok": True, "total": 0})
                vig_etat.update(en_cours=True, fait=0, total=len(chemins), faits=[], msg="")
                threading.Thread(target=fait_vignettes, args=(chemins,), daemon=True).start()
            return self._envoie(200, {"ok": True, "total": len(chemins)})
        if u.path == "/api/emprunt/plan":
            try:
                inv = INV.charge()
                if not inv:
                    raise ValueError("inventaire pas encore prêt")
                m = EMP.trouve_map(inv, d.get("map", ""))
                with verrou_emprunt:
                    p = EMP.fait_plan(m, progres=lambda x: emprunt_etat.update(msg=x))
                emprunt_etat.update(msg="")
                return self._envoie(200, {"ok": True, "plan": p})
            except Exception as e:
                emprunt_etat.update(msg="")
                return self._envoie(200, {"ok": False, "erreur": str(e)})
        if u.path == "/api/emprunt/apercu":
            try:
                m, f, info = decoupe_emprunt(d)
            except Exception as e:
                emprunt_etat.update(msg="")
                return self._envoie(200, {"ok": False, "erreur": str(e)})
            emprunt_etat.update(msg="aperçu 3D (Blender)…")
            g = apercu("morceau:" + str(f).replace("\\", "/"))
            emprunt_etat.update(msg="")
            if g is None:
                return self._envoie(200, {"ok": False, "erreur": "Blender n'a pas pu afficher ce morceau", "info": info})
            return self._envoie(200, {"ok": True, "url": f"/3d/apercus/{g.name}?v={int(g.stat().st_mtime)}", "info": info})
        if u.path == "/api/emprunt/importer":
            nom = d.get("nom", "").strip()
            if not nom or not nom.replace("_", "").isalnum():
                return self._envoie(400, {"erreur": "nom court invalide (lettres, chiffres, _)"})
            try:
                m, f, info = decoupe_emprunt(d)
            except Exception as e:
                return self._envoie(400, {"erreur": str(e)})
            dest = RACINE / "emprunts" / f"{nom}.vmf"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dest)
            monte(info["contenu"], True)
            mod = dict(chemin=f"morceau:emprunts/{nom}.vmf", min=info["min"], max=info["max"], phy=True, statique=True,
                       emprunt=dict(map=m["nom"], addon=m["addon"], rect=info["rect"], z=info["z"],
                                    embarques=info["embarques"], contenu=info["contenu"]))
            if m["addon"]:
                mod["addon"] = m["addon"]
            with verrou:
                r = lit_retouches()
                r.setdefault("modeles", {})[nom] = mod
                ecrit_retouches(r)
                ecrit_pack_emprunts(r["modeles"])
                journal(f"import du bâtiment en blocs {nom} = {m['nom']} rectangle {info['rect']} hauteur {info['z']}")
                v = versions()["retouches"]
            ap = DOSSIER_3D / "apercus" / (nom_apercu("morceau:" + str(f).replace("\\", "/")) + ".glb")
            if ap.exists():
                (DOSSIER_3D / "modeles").mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ap, DOSSIER_3D / "modeles" / (nom + ".glb"))
            c = cmd_modeles()
            if c:
                lance("modeles", [c], DOSSIER_3D / "log_modeles.txt")
            return self._envoie(200, {"ok": True, "modele": mod, "info": info, "retouches": r, "version": v})
        if u.path == "/api/modeles3d/manquants":       # ex. textures d'un bâtiment changées par Claude
            c = cmd_modeles()
            ok = bool(c) and lance("modeles", [c], DOSSIER_3D / "log_modeles.txt")
            return self._envoie(200, {"ok": True, "lance": bool(ok)})
        if u.path == "/api/inventaire/refaire":
            lance_inventaire()
            return self._envoie(200, {"ok": True})
        if u.path == "/api/importer":
            chemin, nom = d.get("chemin", ""), d.get("nom", "").strip()
            if not nom or not nom.replace("_", "").isalnum():
                return self._envoie(400, {"erreur": "nom court invalide (lettres, chiffres, _)"})
            addon = None
            if d.get("installe"):
                try:
                    addon = prepare_installe(chemin, True)
                except Exception as e:
                    return self._envoie(400, {"erreur": str(e)})
            if chemin not in liste_modeles():
                return self._envoie(400, {"erreur": "modèle absent des dossiers de contenu du projet"})
            try:
                info = lit_mdl(chemin)
            except Exception as e:
                return self._envoie(400, {"erreur": str(e)})
            if addon:
                info["addon"] = addon                # addon Workshop dont la map aura besoin
            with verrou:
                r = lit_retouches()
                r.setdefault("modeles", {})[nom] = info
                ecrit_retouches(r)
                journal(f"import du modèle {nom} = {chemin}")
                v = versions()["retouches"]
            ap = DOSSIER_3D / "apercus" / (nom_apercu(chemin) + ".glb")
            if ap.exists():                      # l'aperçu déjà fait sert directement de modèle 3D
                (DOSSIER_3D / "modeles").mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ap, DOSSIER_3D / "modeles" / (nom + ".glb"))
            m = cmd_modeles()
            if m:
                lance("modeles", [m], DOSSIER_3D / "log_modeles.txt")
            return self._envoie(200, {"ok": True, "modele": info, "retouches": r, "version": v})
        if u.path == "/api/apercu":
            chemin = d.get("chemin", "")
            if d.get("installe"):
                try:
                    prepare_installe(chemin, False)
                except Exception as e:
                    return self._envoie(200, {"ok": False, "erreur": str(e)})
            if chemin not in liste_modeles():
                return self._envoie(400, {"erreur": "modèle absent du contenu monté"})
            try:
                info = lit_mdl(chemin)
            except Exception as e:
                info = {"erreur": str(e)}
            f = apercu(chemin)
            if f is None:
                return self._envoie(200, {"ok": False, "erreur": "Blender n'a pas pu ouvrir ce modèle", "modele": info})
            return self._envoie(200, {"ok": True, "url": f"/3d/apercus/{f.name}?v={int(f.stat().st_mtime)}",
                                      "modele": info})
        if u.path == "/api/console":
            msg = (d.get("message") or "").strip()
            if not msg:
                return self._envoie(400, {"erreur": "message vide"})
            if console["en_cours"]:
                return self._envoie(200, {"ok": False, "erreur": "Claude travaille encore"})
            ev_console("moi", msg)
            journal("console : " + " ".join(msg[:200].split()))
            contexte = d.get("contexte")
            lance_console(msg + (f"\n\n(Contexte de l'éditeur : {contexte})" if contexte else ""))
            return self._envoie(200, {"ok": True})
        if u.path == "/api/console/stop":
            p = console["proc"]
            if p:
                p.kill()
                ev_console("erreur", "arrêté")
            return self._envoie(200, {"ok": True})
        if u.path == "/api/console/nouveau":
            if console["en_cours"]:
                return self._envoie(200, {"ok": False})
            console["session"] = None
            with verrou_console:
                console["ev"].clear()
            return self._envoie(200, {"ok": True})
        if u.path == "/api/generer":
            cmds = [c for c in (commande_projet("generer"), cmd_monde(), cmd_modeles()) if c]
            if not cmds:
                return self._envoie(200, {"ok": False, "erreur": "rien à générer pour ce projet"})
            ok = lance("generer", cmds, LOG_GEN)
            if ok:
                journal("régénération demandée")
            return self._envoie(200, {"ok": ok})
        if u.path == "/api/compiler":
            if etat_taches()["generer"] == "en cours":
                return self._envoie(200, {"ok": False, "erreur": "génération en cours"})
            c = commande_projet("compiler")
            if not c:
                return self._envoie(200, {"ok": False, "erreur": "ce projet n'a pas de commande de compilation"})
            ok = lance("compiler", [c], LOG_COMP)
            if ok:
                journal("compilation de test demandée")
            return self._envoie(200, {"ok": ok})
        return self._envoie(404, {"erreur": "inconnu"})


if __name__ == "__main__":
    print(f"Atelier : http://localhost:{PORT}   (laisse cette fenêtre ouverte ; ferme-la pour arrêter l'Atelier)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Gestion).serve_forever()
