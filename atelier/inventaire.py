"""Inventaire des modèles (props) utilisés dans les maps installées sur ce PC : maps Workshop abonnées et garrysmod\\maps.

    python inventaire.py            (refait l'inventaire et affiche un résumé)

On lit seulement les en-têtes des fichiers : liste des fichiers des addons (.gma / ancien .bin compressé) et, dans chaque
map (.bsp), la liste de ses props. Rien n'est modifié dans Gmod ni dans le Workshop.
Pour utiliser un modèle, on recopie ses fichiers (modèle + textures) dans un dossier de travail de CE PC
(~/AtelierContenu), uniquement pour l'aperçu et la compilation : ces fichiers ne sont jamais embarqués dans la map.
La map aura donc besoin de l'addon Workshop d'origine (le serveur et les joueurs doivent l'avoir) : l'éditeur l'indique.

Résultat : inventaire.json (à côté de ce fichier, propre à ce PC, jamais partagé).
"""
import io, json, lzma, re, struct, sys, time
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import reglages as RG  # noqa: E402

F_INV = ICI / "inventaire.json"
CACHE = Path.home() / "AtelierContenu"
BATIMENT = 400        # plus grande dimension (unités) à partir de laquelle un modèle est classé « bâtiment / grand »


# ---------------------------------------------------------------- addons (.gma)
def _cstr(b, i):
    j = b.index(b"\0", i)
    return b[i:j].decode("utf8", "replace"), j + 1


def lit_gma(entete):
    """(titre, [(chemin, taille, position des données)]) depuis les premiers octets d'un .gma."""
    b = entete
    if b[:4] != b"GMAD":
        raise ValueError("pas un .gma")
    ver = b[4]
    i = 5 + 8 + 8
    if ver > 1:
        while True:
            s, i = _cstr(b, i)
            if not s:
                break
    titre, i = _cstr(b, i)
    _, i = _cstr(b, i)          # description
    _, i = _cstr(b, i)          # auteur
    i += 4
    fichiers = []
    while True:
        n = struct.unpack_from("<I", b, i)[0]; i += 4
        if n == 0:
            break
        nom, i = _cstr(b, i)
        taille = struct.unpack_from("<q", b, i)[0]; i += 12
        fichiers.append([nom.lower().replace("\\", "/"), taille])
    pos = i
    for f in fichiers:
        f.append(pos); pos += f[1]
    return titre, fichiers


def ouvre_addon(f):
    """Contenu binaire d'un addon : le fichier lui-même (.gma) ou décompressé (ancien .bin LZMA)."""
    if f.suffix.lower() == ".gma":
        return open(f, "rb")
    return io.BytesIO(lzma.decompress(f.read_bytes()))


def entete_gma(h):
    h.seek(0)
    b = h.read(1 << 20)
    while True:
        try:
            return lit_gma(b)
        except (ValueError, IndexError, struct.error) as e:
            if isinstance(e, ValueError) and str(e) == "pas un .gma":
                raise
            plus = h.read(len(b))
            if not plus:
                raise
            b += plus


# ---------------------------------------------------------------- maps (.bsp)
def props_bsp(lire):
    """Modèles d'une map : props statiques (lump de jeu « sprp ») + entités prop_* (lump d'entités).
    lire(position, taille) -> octets, position relative au début du .bsp."""
    t = lire(0, 8 + 64 * 16)
    if t[:4] != b"VBSP":
        return set()
    lump = lambda n: struct.unpack_from("<ii", t, 8 + n * 16)
    out = set()
    po, ta = lump(0)                                            # entités
    if 0 < ta < 64 << 20:
        txt = lire(po, ta)
        if txt[:4] != b"LZMA":
            out |= {m.lower() for m in re.findall(rb'"model"\s+"(models/[^"]+\.mdl)"', txt, re.I) for m in [m.decode("utf8", "replace")]}
    po, ta = lump(35)                                           # lumps de jeu
    if 0 < ta:
        g = lire(po, ta)
        n = struct.unpack_from("<i", g, 0)[0]
        for k in range(min(n, 64)):
            gid, fl, ver, gpo, gta = struct.unpack_from("<iHHii", g, 4 + k * 16)
            if gid == 0x73707270 and not fl & 1 and gta > 4:      # 'sprp', non compressé
                s = lire(gpo, min(gta, 4 + 128 * 4096))
                nd = struct.unpack_from("<i", s, 0)[0]
                for d in range(min(nd, 4096)):
                    nom = s[4 + d * 128: 4 + (d + 1) * 128].split(b"\0")[0].decode("utf8", "replace").lower()
                    if nom.endswith(".mdl"):
                        out.add(nom.replace("\\", "/"))
    return out


def taille_mdl(b):
    """[min, max] depuis l'en-tête d'un .mdl (au moins 152 octets)."""
    if len(b) < 152 or b[:4] != b"IDST":
        return None
    hmin, hmax = struct.unpack_from("<3f", b, 104), struct.unpack_from("<3f", b, 116)
    vmin, vmax = struct.unpack_from("<3f", b, 128), struct.unpack_from("<3f", b, 140)
    mn, mx = (vmin, vmax) if any(vmin) or any(vmax) else (hmin, hmax)
    return [[round(v, 1) for v in mn], [round(v, 1) for v in mx]]


# ---------------------------------------------------------------- jeu de base (VPK)
def systeme_jeu(gmod):
    from srctools.filesys import FileSystemChain, RawFileSystem, VPKFileSystem
    fs = FileSystemChain()
    g = Path(gmod)
    fs.add_sys(RawFileSystem(str(g / "garrysmod")))
    for v in list((g / "garrysmod").glob("*_dir.vpk")) + list((g / "sourceengine").glob("*_dir.vpk")):
        try:
            fs.add_sys(VPKFileSystem(str(v)))
        except Exception:
            pass
    return fs


def lit_fs(fs, chemin, n=None):
    try:
        f = fs[chemin]
    except (FileNotFoundError, KeyError):
        return None
    with f.open_bin() as h:
        return h.read(n) if n else h.read()


# ---------------------------------------------------------------- inventaire
def dossier_workshop(gmod):
    return Path(gmod).parent.parent / "workshop" / "content" / "4000"


def fait_inventaire(progres=print):
    gmod = RG.reglages()["gmod"]
    if not gmod:
        raise SystemExit("Garry's Mod introuvable")
    ancien = _lit_inv()
    deja = {a["fichier"]: a for a in ancien.get("addons", []) if "fichier" in a}
    addons, modeles = [], {}

    def note(m, **k):
        e = modeles.setdefault(m, {"addons": [], "maps": []})
        for cle, v in k.items():
            if v not in e[cle]:
                e[cle].append(v)

    ws = dossier_workshop(gmod)
    fichiers = sorted(list(ws.glob("*/*.gma")) + list(ws.glob("*/*.bin"))) if ws.exists() else []
    for n, f in enumerate(fichiers):
        cle, mt = str(f), f.stat().st_mtime
        a = deja.get(cle)
        if not a or a.get("mtime") != mt:
            progres(f"addon {n + 1}/{len(fichiers)} : {f.parent.name}")
            try:
                with ouvre_addon(f) as h:
                    titre, liste = entete_gma(h)
                    a = dict(fichier=cle, mtime=mt, id=f.parent.name, titre=titre, mdl={}, maps={}, mats=[])
                    for nom, ta, po in liste:
                        if nom.startswith("models/") and nom.endswith(".mdl"):
                            h.seek(po)
                            a["mdl"][nom] = taille_mdl(h.read(160))
                        elif nom.startswith("maps/") and nom.endswith(".bsp"):
                            def lire(p, t, base=po):
                                h.seek(base + p); return h.read(t)
                            a["maps"][Path(nom).stem] = sorted(props_bsp(lire))
            except Exception as e:
                a = dict(fichier=cle, mtime=mt, id=f.parent.name, titre=f.parent.name, mdl={}, maps={}, erreur=str(e))
        addons.append(a)

    # maps posées directement dans garrysmod\maps (hors addons)
    for b in sorted((Path(gmod) / "garrysmod" / "maps").glob("*.bsp")):
        with open(b, "rb") as h:
            def lire(p, t):
                h.seek(p); return h.read(t)
            try:
                for m in props_bsp(lire):
                    note(m, maps=b.stem)
            except Exception:
                pass

    fs = systeme_jeu(gmod)
    ou = {}                                   # modèle -> addons qui contiennent ses fichiers
    for a in addons:
        for m, t in a["mdl"].items():
            ou.setdefault(m, []).append(a["id"])
            note(m, addons=a["id"])
            if t:
                modeles[m]["taille"] = t
        for carte, props in a["maps"].items():
            for m in props:
                note(m, maps=carte)
    for m, e in modeles.items():
        if not e["addons"]:
            b = lit_fs(fs, m, 160)
            if b:
                e["jeu"] = True
                e["taille"] = taille_mdl(b)
    out = dict(date=time.time(), addons=addons, modeles=modeles)
    tmp = F_INV.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False), encoding="utf8")
    tmp.replace(F_INV)
    return out


def _lit_inv():
    try:
        return json.loads(F_INV.read_text(encoding="utf8"))
    except (OSError, ValueError):
        return {}


def charge():
    return _lit_inv() or None


# types de modèles (pour trier quand on ne sait pas quoi prendre) : d'après le nom puis la forme
TYPES = {"batiment": "🏠 Bâtiment", "tour": "🗼 Tour / pylône", "mur": "🧱 Mur / rempart / clôture",
         "sol": "⬛ Sol / plafond / plateforme / pont", "vaisseau": "🚀 Vaisseau / véhicule", "nature": "🌲 Rocher / arbre / nature",
         "porte": "🚪 Porte / sas", "objet": "📦 Objet / décor"}
_MOTS_TYPE = [
    ("objet", r"table|chair|desk|console|computer|terminal|crate|barrel|lamp|light|sign|screen|monitor|bed|locker|"
              r"shelf|cabinet|box|bench|sofa|couch|stool|cup|bottle|book|pipe|cable|wire|vent|fan|machine|engine|"
              r"generator|holo|bones|rib|skull"),
    ("vaisseau", r"ship|laat|venator|arc170|v-?wing|y-?wing|x-?wing|tie_|fighter|shuttle|gunship|lambda|cruiser|"
                 r"frigate|isd_|arquitens|providence|acclamator|munificent|hull|wing|cockpit|tank|speeder|walker|atte|at-?te|at-?at|at-?rt|vehicle|transport|starship|corvette|freighter"),
    ("nature", r"rock|rok_|cliff|stone|boulder|tree|oak|pine|palm|fern|bush|plant|foliage|mountain|mesa|cave|grass|log_|stump|ice_|crystal"),
    ("porte", r"door|gate|hatch|blastdoor|porte"),
    ("tour", r"tower|pylon|antenna|spire|mast|turret|silo|chimney|column|pillar"),
    ("mur", r"wall|fence|barrier|barricade|rampart|railing|rail_|sandbag|cover|hesco"),
    ("sol", r"floor|ceiling|roof|platform|bridge|ramp|stair|walkway|catwalk|landing|pad|road|tile|deck|dock|plate"),
    ("batiment", r"build|house|hut|bunker|base|outpost|shack|tent|hangar|barrack|cantina|shop|garage|warehouse|"
                 r"factory|temple|dome|station|structure|facade|room|apartment|complex|fort|compound|home|bldg|"
                 r"habitat|module|prefab|kiosk|stall|market|interior|exterior|tavern|hall"),
]


def type_modele(chemin, t):
    nom = chemin.lower().rsplit("/", 1)[-1]
    forme = _forme(t)
    for k, rx in _MOTS_TYPE:
        if re.search(rx, nom):
            # « bâtiment » d'après le nom, mais forme de mur, de sol ou de poteau : c'est un morceau, on garde la forme
            return forme if k == "batiment" and forme in ("mur", "sol", "tour") else k
    return forme


def _forme(t):
    if not t:
        return "objet"
    lx, ly, lz = (t[1][i] - t[0][i] for i in range(3))
    grand, petit = max(lx, ly), max(1, min(lx, ly))
    if lz > 2.2 * grand and lz >= 256:
        return "tour"
    if grand >= 384 and grand / petit >= 5 and lz >= 64:
        return "mur"
    if lz < 0.15 * grand and grand >= 256:
        return "sol"
    if grand >= 384 and lz >= 160:
        return "batiment"
    return "objet"


def recherche(inv, q="", grands=False, seulement_maps=True, limite=150, carte="", genre="", taille_min=None, debut=0):
    """Modèles dont le chemin, la map ou l'addon contient tous les mots de q.
    carte : seulement ceux de cette map ; genre : un type de TYPES ; taille_min : plus grande dimension minimale.
    Renvoie (total, page de résultats, nombre par type, nombre par map) — les compteurs ignorent leur propre filtre."""
    titres = {a["id"]: a["titre"] for a in inv["addons"]}
    mots = q.lower().split()
    if taille_min is None:
        taille_min = BATIMENT if grands else 0
    res, par_type, par_map = [], {}, {}
    for m, e in inv["modeles"].items():
        if seulement_maps and not e["maps"]:
            continue
        dispo = bool(e["addons"]) or e.get("jeu")
        if not dispo:
            continue                     # fichiers seulement à l'intérieur d'une map : pas utilisables
        t = e.get("taille")
        dim = max(t[1][i] - t[0][i] for i in range(3)) if t else 0
        if dim < taille_min:
            continue
        texte = " ".join([m] + e["maps"] + [titres.get(i, "") for i in e["addons"]]).lower()
        if not all(re.search(r"(?<![a-z])" + re.escape(w), texte) for w in mots):
            continue
        ty = type_modele(m, t)
        dans_carte = not carte or carte in e["maps"]
        if dans_carte:
            par_type[ty] = par_type.get(ty, 0) + 1
        if not genre or ty == genre:
            for c in e["maps"]:
                par_map[c] = par_map.get(c, 0) + 1
        if not dans_carte or (genre and ty != genre):
            continue
        maps = ([carte] if carte else []) + [c for c in e["maps"] if c != carte]
        res.append(dict(chemin=m, maps=maps[:6], nb_maps=len(e["maps"]), dim=round(dim), type=ty,
                        taille=[round(t[1][i] - t[0][i]) for i in range(3)] if t else None,
                        addons=[dict(id=i, titre=titres.get(i, i)) for i in e["addons"][:3]],
                        jeu=bool(e.get("jeu"))))
    res.sort(key=lambda r: (-r["dim"], r["chemin"]))
    return len(res), res[debut:debut + limite], par_type, par_map


# ---------------------------------------------------------------- copie locale d'un modèle (pour l'utiliser)
def _materiaux_mdl(b):
    """(dossiers $cdmaterials, noms de textures) depuis un .mdl complet."""
    nt, ti, nc, ci = struct.unpack_from("<iiii", b, 204)
    noms, dossiers = [], []
    for k in range(min(nt, 512)):
        base = ti + k * 64
        noms.append(_cstr(b, base + struct.unpack_from("<i", b, base)[0])[0].lower().replace("\\", "/"))
    for k in range(min(nc, 64)):
        o = struct.unpack_from("<i", b, ci + k * 4)[0]
        dossiers.append(_cstr(b, o)[0].lower().replace("\\", "/").strip("/"))
    return dossiers, noms


def _textures_vmt(txt):
    return {t.lower().replace("\\", "/").strip("/") for t in
            re.findall(r'"?\$(?:basetexture2?|bumpmap|normalmap|envmapmask|detail|selfillummask|phongexponenttexture|blendmodulatetexture|lightwarptexture)"?\s+"?([^"\s]+)', txt, re.I)}


def copie_jeu(chemin):
    """Modèle du jeu de base (VPK de Gmod) : copie locale pour l'aperçu (Gmod le fournit déjà à tout le monde)."""
    dest = CACHE / "jeu"
    fs = systeme_jeu(RG.reglages()["gmod"])

    def ecrit(n, b):
        f = dest / n
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b)
    base = chemin[:-4]
    mdl = lit_fs(fs, chemin)
    ecrit(chemin, mdl)
    for ext in (".vvd", ".phy", ".dx90.vtx", ".dx80.vtx", ".sw.vtx", ".vtx"):
        b = lit_fs(fs, base + ext)
        if b:
            ecrit(base + ext, b)
    dossiers, noms = _materiaux_mdl(mdl)
    for d in dossiers or [""]:
        for t in noms:
            v = f"materials/{d}/{t}.vmt".replace("//", "/")
            b = lit_fs(fs, v)
            if b:
                ecrit(v, b)
                for tex in _textures_vmt(b.decode("utf8", "replace")):
                    bt = lit_fs(fs, f"materials/{tex}.vtf")
                    if bt:
                        ecrit(f"materials/{tex}.vtf", bt)
    return dest


def copie_locale(inv, chemin):
    """Copie le modèle et ses textures depuis son addon vers ~/AtelierContenu/ws_<id>. Renvoie (dossier, addon) ;
    pour un modèle du jeu de base, (None, None) : Gmod le fournit déjà."""
    e = inv["modeles"].get(chemin)
    if not e:
        raise ValueError("modèle absent de l'inventaire")
    if not e["addons"]:
        if e.get("jeu"):
            return copie_jeu(chemin), None
        raise ValueError("ce modèle n'existe qu'à l'intérieur d'une map : il ne peut pas être réutilisé")
    a = next(x for x in inv["addons"] if x["id"] == e["addons"][0])
    dest = CACHE / f"ws_{a['id']}"
    base = chemin[:-4]
    with ouvre_addon(Path(a["fichier"])) as h:
        _, liste = entete_gma(h)
        idx = {n: (t, p) for n, t, p in liste}

        def lit(n):
            t, p = idx[n]; h.seek(p); return h.read(t)

        def ecrit(n):
            f = dest / n
            if not f.exists():
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(lit(n))
        for n in idx:                                        # .mdl, .vvd, .phy, .vtx…
            if n.startswith(base + ".") and n.count("/") == chemin.count("/"):
                ecrit(n)
        dossiers, noms = _materiaux_mdl(lit(chemin))
        vmts = set()
        for d in dossiers or [""]:
            for t in noms:
                vmts.add(f"materials/{d}/{t}.vmt".replace("//", "/"))
        vus = set()
        for v in vmts:
            if v in idx:
                ecrit(v)
                for tex in _textures_vmt(lit(v).decode("utf8", "replace")):
                    vtf = f"materials/{tex}.vtf"
                    if vtf in idx and vtf not in vus:
                        vus.add(vtf); ecrit(vtf)
    return dest, dict(id=a["id"], titre=a["titre"])


if __name__ == "__main__":
    t = time.time()
    inv = fait_inventaire()
    nm = sum(1 for e in inv["modeles"].values() if e["maps"])
    print(f"{len(inv['addons'])} addons, {sum(len(a['maps']) for a in inv['addons'])} maps Workshop, "
          f"{len(inv['modeles'])} modèles dont {nm} utilisés dans des maps — {time.time() - t:.0f} s")
    n, r = recherche(inv, grands=True)[:2]
    print(n, "grands modèles réutilisables dans des maps ; exemples :")
    for x in r[:12]:
        print(" ", x["dim"], x["chemin"], x["maps"][:2], [a["titre"] for a in x["addons"]])
