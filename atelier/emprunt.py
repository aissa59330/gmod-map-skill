"""Emprunt de bâtiments EN BLOCS (brushes) à une autre map installée : décompilation BSPSource, plan de dessus,
bâtiments repérés automatiquement, découpe d'un rectangle en « morceau » réutilisable (voir morceau.py).

    python emprunt.py <map>                    décompile et affiche les bâtiments trouvés (test)

Respect des créateurs : chaque morceau garde la map et l'addon d'origine (crédit). Les fichiers qui ne viennent que
de cette map (textures, modèles embarqués dans son .bsp ou son addon) sont copiés dans ~/AtelierContenu/emprunts/<map>/contenu
et listés pour être embarqués dans la map compilée : l'utilisateur doit avoir l'accord du créateur.
"""
import hashlib, io, json, os, re, shutil, struct, subprocess, sys, time, zipfile
from pathlib import Path
from srctools import Keyvalues, Vec
from srctools.vmf import VMF

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import reglages as RG  # noqa: E402
import inventaire as INV  # noqa: E402

DOSSIER = INV.CACHE / "emprunts"
VERSION_PLAN = 4
OUTILS_EXCLUS = r"tools/?(toolsskybox|toolsskip|toolshint|toolsblock_los|toolsblocklight|toolsoccluder|toolstrigger|" \
                r"toolsareaportal|toolsfog|toolsblack|toolsskyfog|toolsskybox2d|toolsinvisibleladder)"
GARDE_BRUSH = {"func_detail", "func_door", "func_door_rotating", "func_button", "func_movelinear", "func_rotating",
               "func_brush", "func_ladder", "func_breakable", "func_illusionary", "func_wall", "func_wall_toggle",
               "func_lod", "func_rot_button", "func_tracktrain", "func_water_analog"}
GARDE_POINT = {"prop_static", "prop_dynamic", "prop_dynamic_override", "prop_physics", "prop_physics_multiplayer",
               "light", "light_spot", "point_spotlight", "env_sprite", "move_rope", "keyframe_rope", "env_smokestack",
               "env_steam", "info_lighting", "logic_relay", "logic_timer", "ambient_generic", "env_spark"}
GEANT = 4096            # brush plus grand : sol / coque / ciel de la map d'origine, jamais un bâtiment
JAVA_CHERCHE = [Path(r"C:\Maps\bspsrc"), Path(r"C:\Maps\tools_dl\bspsrc"), Path.home() / "Downloads" / "bspsrc-windows",
                Path.home() / "bspsrc"]


# ---------------------------------------------------------------- maps disponibles
def maps_disponibles(inv):
    """Toutes les maps installées : abonnements Workshop (dans leurs addons) + garrysmod\\maps."""
    out, vus = [], set()
    for a in inv["addons"]:
        for nom in a.get("maps", {}):
            if nom.lower() in vus:
                continue
            vus.add(nom.lower())
            out.append(dict(nom=nom, addon=dict(id=a["id"], titre=a["titre"]), fichier=a["fichier"]))
    gmod = RG.reglages()["gmod"]
    if gmod:
        for b in sorted((Path(gmod) / "garrysmod" / "maps").glob("*.bsp")):
            if b.stem.lower() not in vus:
                vus.add(b.stem.lower())
                out.append(dict(nom=b.stem, addon=None, fichier=str(b)))
    for m in out:
        m["pret"] = (DOSSIER / m["nom"] / "plan.json").exists()
    return sorted(out, key=lambda m: m["nom"].lower())


def trouve_map(inv, nom):
    for m in maps_disponibles(inv):
        if m["nom"] == nom:
            return m
    raise ValueError(f"map « {nom} » introuvable dans tes maps installées")


def bspsource():
    r = RG.reglages().get("bspsrc")
    for d in ([Path(r)] if r else []) + JAVA_CHERCHE:
        if (d / "bin" / "java.exe").exists():
            return d / "bin" / "java.exe"
    raise ValueError("BSPSource introuvable (il sert à lire les blocs d'une map compilée). Il était dans C:\\Maps\\bspsrc.")


def copie_bsp(m, dest):
    """Le .bsp de la map, copié dans le dossier de travail (jamais modifié à sa place d'origine)."""
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    f = Path(m["fichier"])
    if f.suffix.lower() == ".bsp":
        shutil.copyfile(f, dest)
        return dest
    with INV.ouvre_addon(f) as h:
        _, liste = INV.entete_gma(h)
        for n, t, p in liste:
            if n.startswith("maps/") and n.endswith(".bsp") and Path(n).stem.lower() == m["nom"].lower():
                h.seek(p)
                tmp = dest.with_suffix(".tmp")
                with open(tmp, "wb") as o:
                    reste = t
                    while reste:
                        b = h.read(min(reste, 1 << 24))
                        o.write(b)
                        reste -= len(b)
                tmp.replace(dest)
                return dest
    raise ValueError("le .bsp n'a pas été trouvé dans l'addon")


def decompile(m, progres=print):
    d = DOSSIER / m["nom"]
    vmf = d / f"{m['nom']}_d.vmf"
    if vmf.exists():
        return vmf
    progres("copie de la map…")
    bsp = copie_bsp(m, d / f"{m['nom']}.bsp")
    progres("décompilation (BSPSource, quelques secondes à 1 min)…")
    java = bspsource()
    p = subprocess.run([str(java), "-m", "info.ata4.bspsrc.app/info.ata4.bspsrc.app.src.BspSourceLauncher",
                        "-o", str(vmf), str(bsp)], cwd=d, capture_output=True, text=True, errors="replace")
    if not vmf.exists():
        raise ValueError("BSPSource n'a pas pu lire cette map : " + (p.stdout + p.stderr)[-300:])
    return vmf


def lit_vmf(f):
    with open(f, encoding="utf8", errors="replace") as h:
        return VMF.parse(Keyvalues.parse(h, Path(f).name))


def outil_seul(b):
    return all(re.match(OUTILS_EXCLUS, f.mat.lower()) for f in b.sides)


def est_disp(b):
    return any(f.is_disp for f in b.sides)


# ---------------------------------------------------------------- plan + bâtiments repérés
def _briques(src):
    """[(brush, classe d'entité ou 'world')] sans la coque ni les outils."""
    out = [(b, "world") for b in src.brushes]
    for e in src.entities:
        if e.solids and e["classname"] in GARDE_BRUSH:
            out += [(b, e["classname"]) for b in e.solids]
    return out


def groupes(boites, ecart=8):
    """Bâtiments = paquets de brushes qui se touchent (union-find sur les boîtes, grille de 512)."""
    n = len(boites)
    pere = list(range(n))

    def racine(i):
        while pere[i] != i:
            pere[i] = pere[pere[i]]
            i = pere[i]
        return i
    G = 512
    cases = {}
    for i, (a, b) in enumerate(boites):
        for gx in range(int(a[0] // G), int(b[0] // G) + 1):
            for gy in range(int(a[1] // G), int(b[1] // G) + 1):
                cases.setdefault((gx, gy), []).append(i)
    for liste in cases.values():
        for x in range(len(liste)):
            i = liste[x]
            a1, b1 = boites[i]
            for y in range(x + 1, len(liste)):
                j = liste[y]
                a2, b2 = boites[j]
                if (a1[0] - ecart <= b2[0] and a2[0] - ecart <= b1[0] and a1[1] - ecart <= b2[1] and a2[1] - ecart <= b1[1]
                        and a1[2] - ecart <= b2[2] and a2[2] - ecart <= b1[2]):
                    ri, rj = racine(i), racine(j)
                    if ri != rj:
                        pere[ri] = rj
    g = {}
    for i in range(n):
        g.setdefault(racine(i), []).append(i)
    return list(g.values())


def fait_plan(m, progres=print):
    """plan.json : boîtes des brushes (vue de dessus) + bâtiments repérés. Mis en cache."""
    d = DOSSIER / m["nom"]
    f = d / "plan.json"
    if f.exists():
        p = json.loads(f.read_text(encoding="utf8"))
        if p.get("version") == VERSION_PLAN:
            return p
    vmf = decompile(m, progres)
    progres("lecture des blocs…")
    src = lit_vmf(vmf)
    boites, sols = [], []
    for b, cls in _briques(src):
        if outil_seul(b):
            continue
        a, c = b.get_bbox()
        t = c - a
        if est_disp(b) or max(t.x, t.y) > GEANT:
            sols.append([round(a.x), round(a.y), round(c.x), round(c.y), round(c.z)])
            continue
        boites.append(((a.x, a.y, a.z), (c.x, c.y, c.z)))
    progres(f"recherche des bâtiments parmi {len(boites)} blocs…")
    # niveaux : beaucoup de maps RP empilent plusieurs zones (base, ville, ciel…) à des hauteurs très différentes.
    # Vues de dessus elles se superposent : on les sépare (trou de 768 unités ou plus entre deux tranches de hauteur).
    niv = []
    for z0, z1 in sorted((a[2], c[2]) for a, c in boites):
        if niv and z0 <= niv[-1][1] + 768:
            niv[-1][1] = max(niv[-1][1], z1)
            niv[-1][2] += 1
        else:
            niv.append([z0, z1, 1])
    niv = [n for n in niv if n[2] >= 20] or [[min(a[2] for a, _ in boites), max(c[2] for _, c in boites), len(boites)]] if boites else []
    bats = []
    for k, (z0, z1, _) in enumerate(niv):
        # dans un niveau : les grandes dalles plates (sols, rues, toits communs) ne relient pas deux bâtiments
        murs = [(a, c) for a, c in boites if a[2] >= z0 - 1 and c[2] <= z1 + 1
                and not (c[2] - a[2] <= 48 and max(c[0] - a[0], c[1] - a[1]) >= 768)]
        for g in groupes(murs, ecart=2):
            if len(g) < 8:
                continue
            a = [min(murs[i][0][j] for i in g) for j in range(3)]
            b = [max(murs[i][1][j] for i in g) for j in range(3)]
            lx, ly, lz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            if min(lx, ly) < 192 or lz < 128 or max(lx, ly) > 4096:
                continue
            bats.append(dict(r=[round(a[0]), round(a[1]), round(b[0]), round(b[1])], z=[round(a[2]), round(b[2])],
                             blocs=len(g), taille=[round(lx), round(ly), round(lz)], niveau=k))
    bats.sort(key=lambda x: (x["niveau"], -x["blocs"]))
    for i, x in enumerate(bats):
        x["id"] = i + 1
    niveaux = []
    for k, (z0, z1, n) in enumerate(niv):
        dans = [(a, c) for a, c in boites if a[2] >= z0 - 1 and c[2] <= z1 + 1]
        niveaux.append(dict(z=[round(z0), round(z1)], blocs=n, batiments=sum(1 for x in bats if x["niveau"] == k),
                            bord=[round(min(a[0] for a, _ in dans)), round(min(a[1] for a, _ in dans)),
                                  round(max(c[0] for _, c in dans)), round(max(c[1] for _, c in dans))]))
    if boites:
        bord = [min(x[0][0] for x in boites), min(x[0][1] for x in boites), max(x[1][0] for x in boites),
                max(x[1][1] for x in boites)]
    else:
        bord = [-1024, -1024, 1024, 1024]
    p = dict(version=VERSION_PLAN, map=m["nom"], addon=m["addon"], bord=[round(v) for v in bord],
             blocs=[[round(a[0]), round(a[1]), round(b[0]), round(b[1]), round(a[2]), round(b[2])] for a, b in boites],
             sols=sols, batiments=bats[:400], niveaux=niveaux, date=time.time())
    f.write_text(json.dumps(p), encoding="utf8")
    return p


# ---------------------------------------------------------------- fichiers nécessaires (textures, modèles)
RX_TEX = re.compile(r'"?\$(basetexture2?|bumpmap2?|normalmap|envmapmask|detail|blendmodulatetexture|selfillummask|'
                    r'phongexponenttexture|lightwarptexture|texture2|basetexturetransform_)"?\s+"?([^"\r\n]+?)"?\s*$', re.I | re.M)
RX_INC = re.compile(r'"?include"?\s+"?([^"\r\n]+?)"?\s*$', re.I | re.M)


_INDEX_ADDONS = None


def index_addons():
    """Fichier (materials/…, models/…) -> addon Workshop installé qui le contient. Mis en cache sur le disque
    (seuls les addons ajoutés ou mis à jour sont relus)."""
    global _INDEX_ADDONS
    if _INDEX_ADDONS is not None:
        return _INDEX_ADDONS
    inv = INV.charge() or {}
    f = DOSSIER / "index_addons.json"
    try:
        ancien = json.loads(f.read_text(encoding="utf8"))
    except (OSError, ValueError):
        ancien = {}
    out = {}
    for a in inv.get("addons", []):
        cle = a["fichier"]
        e = ancien.get(cle)
        if not e or e.get("mtime") != a.get("mtime"):
            try:
                with INV.ouvre_addon(Path(cle)) as h:
                    _, liste = INV.entete_gma(h)
                noms = [n for n, _, _ in liste if n.startswith(("materials/", "models/"))]
            except Exception:
                noms = []
            e = dict(mtime=a.get("mtime"), id=a["id"], titre=a.get("titre", ""), noms=noms)
        out[cle] = e
    DOSSIER.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(out), encoding="utf8")
    idx = {}
    for cle, e in out.items():
        for n in e["noms"]:
            idx.setdefault(n, cle)
    _INDEX_ADDONS = (idx, out)
    return _INDEX_ADDONS


class Sources:
    """D'où vient un fichier : jeu de base / contenu déjà monté (rien à faire), sinon le .bsp (pak) ou l'addon de la map
    (copié dans le dossier de contenu de l'emprunt, à embarquer)."""

    def __init__(self, m, bsp, montes, dest):
        self.fs = INV.systeme_jeu(RG.reglages()["gmod"])
        self.montes = [Path(c) for c in montes]
        self.dest = dest
        dest.mkdir(parents=True, exist_ok=True)
        with open(bsp, "rb") as f:
            h = f.read(1036)
            off, ln = struct.unpack_from("<ii", h, 8 + 40 * 16)
            f.seek(off)
            self.pak = zipfile.ZipFile(io.BytesIO(f.read(ln))) if ln else None
        self.pak_idx = {n.lower().replace("\\", "/"): n for n in self.pak.namelist()} if self.pak else {}
        self.addon, self.addon_idx = None, {}
        if m["addon"] and not m["fichier"].lower().endswith(".bsp"):
            self.addon = INV.ouvre_addon(Path(m["fichier"]))
            _, liste = INV.entete_gma(self.addon)
            self.addon_idx = {n: (t, p) for n, t, p in liste if not n.startswith("maps/")}
        self.embarques, self.absents = set(), set()
        self.autres = {}                 # autres addons installés ouverts : fichier -> (poignée, index)
        self.dependances = {}            # id -> titre des addons Workshop d'où viennent des fichiers

    def fermer(self):
        if self.addon:
            self.addon.close()
        for h, _ in self.autres.values():
            h.close()

    def _autre_addon(self, n):
        """Textures / modèles venant d'un AUTRE addon que la map (pack de contenu dont elle dépend)."""
        idx, infos = index_addons()
        cle = idx.get(n)
        if not cle:
            return None
        if cle not in self.autres:
            h = INV.ouvre_addon(Path(cle))
            _, liste = INV.entete_gma(h)
            self.autres[cle] = (h, {x: (t, p) for x, t, p in liste})
        h, li = self.autres[cle]
        if n not in li:
            return None
        t, p = li[n]
        h.seek(p)
        self.dependances[infos[cle]["id"]] = infos[cle]["titre"]
        return h.read(t)

    def lire(self, n):
        n = re.sub(r"/+", "/", n.lower().replace("\\", "/"))
        for c in self.montes:
            if (c / n).exists():
                return (c / n).read_bytes()
        b = INV.lit_fs(self.fs, n)
        if b is not None:
            return b
        data = None
        if n in self.pak_idx:
            data = self.pak.read(self.pak_idx[n])
        elif n in self.addon_idx:
            t, p = self.addon_idx[n]
            self.addon.seek(p)
            data = self.addon.read(t)
        else:
            data = self._autre_addon(n)
        if data is None:
            return None
        f = self.dest / n
        if not f.exists() or f.stat().st_size != len(data):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(data)
        self.embarques.add(n)
        return data

    def materiau(self, nom, vus):
        n = re.sub(r"/+", "/", ("materials/" + nom.strip("/\\").replace("\\", "/")).lower())
        if not n.endswith(".vmt"):
            n += ".vmt"
        if n in vus:
            return vus[n]
        data = self.lire(n)
        vus[n] = data is not None
        if data is None:
            return False
        t = data.decode("latin-1")
        for _, v in RX_TEX.findall(t):
            v = v.strip().replace("\\", "/").lower()
            if not v or v.startswith(("env_cubemap", "_rt")):
                continue
            p = "materials/" + v.removesuffix(".vtf") + ".vtf"
            if self.lire(p) is None:
                self.absents.add(p)
        for inc in RX_INC.findall(t):
            self.materiau(inc.strip().lower().removeprefix("materials/").removesuffix(".vmt"), vus)
        return True

    def modele(self, m, vus_mat):
        m = m.lower().replace("\\", "/")
        data = self.lire(m)
        if data is None:
            return False
        base = m[:-4]
        for ext in (".vvd", ".dx90.vtx", ".dx80.vtx", ".sw.vtx", ".vtx", ".phy"):
            self.lire(base + ext)
        cs = lambda o: data[o:data.index(b"\0", o)].decode("latin-1")
        nt, ot, nc, oc = struct.unpack_from("<4i", data, 204)
        tex = [cs(ot + i * 64 + struct.unpack_from("<i", data, ot + i * 64)[0]) for i in range(nt)]
        cds = [cs(struct.unpack_from("<i", data, oc + i * 4)[0]) for i in range(nc)]
        for t in tex:
            if not any(self.materiau(cd + t, vus_mat) for cd in cds) and not self.materiau(t, vus_mat):
                self.absents.add(f"{m} -> {t}")
        return True


# ---------------------------------------------------------------- découpe
def cle_morceau(nom_map, r, z):
    return hashlib.sha1(f"{nom_map}|{r}|{z}|v3".encode()).hexdigest()[:12]   # v2 : marges toit / cadres de porte


def decoupe(m, r, z, montes, progres=print):
    """Découpe le rectangle r = (x0, y0, x1, y1), tranche z = (z0, z1) de la map m en morceau.
    Renvoie (fichier .vmf du morceau, infos). Mis en cache (même map + même rectangle = même morceau)."""
    r = [float(v) for v in r]
    r = [min(r[0], r[2]), min(r[1], r[3]), max(r[0], r[2]), max(r[1], r[3])]
    z = sorted(float(v) for v in z)
    d = DOSSIER / m["nom"]
    cle = cle_morceau(m["nom"], [round(v) for v in r], [round(v) for v in z])
    f, fi = d / "morceaux" / f"{cle}.vmf", d / "morceaux" / f"{cle}.json"
    if f.exists() and fi.exists():
        return f, json.loads(fi.read_text(encoding="utf8"))
    vmf = decompile(m, progres)
    progres("découpe du bâtiment…")
    src = lit_vmf(vmf)
    S = Sources(m, d / f"{m['nom']}.bsp", montes, d / "contenu")
    vus_mat, vus_mdl, inconnus = {}, {}, set()

    def dedans(c, marge=0):
        # marge : un toit posé SUR les murs, un sol SOUS eux, un cadre de porte collé à la façade ont leur centre
        # juste hors du rectangle / de la tranche choisis : on les garde quand même
        return (r[0] - marge <= c.x <= r[2] + marge and r[1] - marge <= c.y <= r[3] + marge
                and z[0] - marge <= c.z <= z[1] + marge)

    def garde(b):
        if outil_seul(b) or est_disp(b):
            return False
        a, c = b.get_bbox()
        t = c - a
        if max(t.x, t.y, t.z) > GEANT or t.x > (r[2] - r[0]) + 512 or t.y > (r[3] - r[1]) + 512:
            return False
        return dedans((a + c) / 2, 48)

    gardes = [b for b in src.brushes if garde(b)]
    ents = []
    for e in src.entities:
        c = e["classname"]
        if e.solids:
            if c in GARDE_BRUSH:
                sol = [b for b in e.solids if garde(b)]
                if sol and len(sol) == len(e.solids) or (c == "func_detail" and sol):
                    ents.append((e, sol))
        elif c in GARDE_POINT and e["origin"] and dedans(Vec.from_str(e["origin"]), 64):
            ents.append((e, []))
    if not gardes and not any(s for _, s in ents):
        raise ValueError("aucun bloc dans ce rectangle (essaie un rectangle plus grand ou une autre hauteur)")
    mn, mx = Vec(1e9, 1e9, 1e9), Vec(-1e9, -1e9, -1e9)
    for b in gardes + [b for _, s in ents for b in s]:
        a, c = b.get_bbox()
        mn.min(a)
        mx.max(c)
    o = Vec(round((mn.x + mx.x) / 2), round((mn.y + mx.y) / 2), round(mn.z))
    dst = VMF()
    dst.spawn["skyname"] = "sky_day01_01"           # exigé par Plumber (aperçu 3D)

    def copie(b):
        b2 = b.copy(vmf_file=dst)
        b2.localise(-o)
        for s in b2.sides:
            mat = s.mat.lower()
            if not mat.startswith("tools/") and not S.materiau(mat, vus_mat):
                inconnus.add(mat)
                s.mat = "dev/dev_measuregeneric01b"
        return b2

    for b in gardes:
        dst.add_brush(copie(b))
    for e, sol in ents:
        c = e["classname"]
        mdl = e["model"]
        if mdl.lower().endswith(".mdl"):
            if mdl.lower() not in vus_mdl:
                vus_mdl[mdl.lower()] = S.modele(mdl, vus_mat)
            if not vus_mdl[mdl.lower()]:
                continue                                       # modèle introuvable : retiré (sinon ERROR géant)
        e2 = dst.create_ent(c)
        e2.update(dict(e.items()))
        e2.outputs = [x.copy() for x in e.outputs]
        if e["origin"]:
            e2["origin"] = (Vec.from_str(e["origin"]) - o).join(" ")
        for b in sol:
            e2.solids.append(copie(b))
        if c in ("move_rope", "keyframe_rope") and e["ropematerial"]:
            S.materiau(e["ropematerial"], vus_mat)
        if c == "env_sprite" and e["model"].lower().endswith(".vmt"):
            S.materiau(e["model"][:-4], vus_mat)
    S.fermer()
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "w", encoding="utf8") as h:
        dst.export(h)
    taille = mx - mn
    info = dict(map=m["nom"], addon=m["addon"], rect=[round(v) for v in r], z=[round(v) for v in z],
                origine=[round(v) for v in o], min=[round(mn.x - o.x), round(mn.y - o.y), 0],
                max=[round(mx.x - o.x), round(mx.y - o.y), round(mx.z - o.z)],
                taille=[round(taille.x), round(taille.y), round(taille.z)],
                blocs=len(gardes) + sum(len(s) for _, s in ents), entites=len(ents),
                embarques=sorted(S.embarques), contenu=str(d / "contenu"),
                materiaux_absents=sorted(inconnus), textures_absentes=sorted(S.absents)[:50],
                modeles_retires=sorted(k for k, v in vus_mdl.items() if not v),
                addons_utilises=[dict(id=k, titre=v) for k, v in sorted(S.dependances.items())])
    fi.write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf8")
    return f, info


def liste_pack(modeles, racine):
    """Lignes bspzip -addlist (chemin dans la map, fichier sur le disque) de tous les morceaux importés du projet."""
    lignes, vus = [], set()
    for k, d in modeles.items():
        e = d.get("emprunt")
        if not e:
            continue
        for n in e.get("embarques", []):
            disque = Path(e["contenu"]) / n
            if n not in vus and disque.exists():
                vus.add(n)
                lignes += [n, str(disque)]
    return lignes


if __name__ == "__main__":
    inv = INV.charge()
    m = trouve_map(inv, sys.argv[1])
    t = time.time()
    p = fait_plan(m)
    print(f"{len(p['blocs'])} blocs, {len(p['batiments'])} bâtiments repérés en {time.time() - t:.1f} s")
    for b in p["batiments"][:15]:
        print(" ", b)
