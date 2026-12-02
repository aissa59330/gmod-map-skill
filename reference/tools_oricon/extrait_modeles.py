"""Extrait des modèles précis (et toutes leurs textures) des packs Workshop Cosmos vers C:\\Maps\\content\\oricon.

python -P tools/extrait_modeles.py <liste.txt>     (un chemin models/....mdl par ligne, # = commentaire)

- Ne lit que les .gma déjà installés (abonnements Workshop de l'utilisateur), n'écrit que dans le dossier de contenu
  monté pour la compilation (jamais redistribué).
- Pour chaque modèle : .mdl/.vvd/.vtx/.phy, puis les .vmt trouvés via $cdmaterials + noms de textures du .mdl,
  puis les .vtf cités par ces .vmt. Écrit build/catalogue_modeles.json (boîte englobante, collisions, textures manquantes).
"""
import sys, os, re, json, struct, glob
sys.path.insert(0, r"C:\Users\aissa\.claude\skills\gmod-map\reference\tools")
from gma_tool import read_table

WS = r"C:\Program Files (x86)\Steam\steamapps\workshop\content\4000"
OUT = r"C:\Maps\content\oricon"
# packs hors Cosmos autorisés (requis en plus côté joueurs) : ids Workshop, via ORICON_AUTRES="id1,id2"
AUTRES = set(filter(None, os.environ.get("ORICON_AUTRES", "").split(",")))
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def index_packs():
    idx = {}
    for g in glob.glob(os.path.join(WS, "*", "*.gma")):
        with open(g, "rb") as f:
            title, entries = read_table(f)
            if "cosmos" not in title.lower() and os.path.basename(os.path.dirname(g)) not in AUTRES:
                continue
            off = f.tell()
            for n, size in entries:
                idx.setdefault(n.lower().replace("\\", "/"), (g, off, size))
                off += size
    return idx


def lire(idx, n):
    g, off, size = idx[n]
    with open(g, "rb") as f:
        f.seek(off)
        return f.read(size)


def ecrire(n, data):
    dst = os.path.normpath(os.path.join(OUT, n))
    if not dst.startswith(os.path.normpath(OUT) + os.sep):
        raise ValueError("chemin hors dossier : " + n)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not os.path.exists(dst) or os.path.getsize(dst) != len(data):
        with open(dst, "wb") as o:
            o.write(data)


def cstr(b, o):
    return b[o:b.index(b"\0", o)].decode("latin-1")


def infos_mdl(b):
    """textures, dossiers $cdmaterials, boîte englobante (en-tête MDL v44-49)."""
    nt, ot, nc, oc = struct.unpack_from("<4i", b, 204)
    tex = [cstr(b, ot + i * 64 + struct.unpack_from("<i", b, ot + i * 64)[0]) for i in range(nt)]
    cds = [cstr(b, struct.unpack_from("<i", b, oc + i * 4)[0]) for i in range(nc)]
    hmin, hmax = struct.unpack_from("<3f", b, 104), struct.unpack_from("<3f", b, 116)
    vmin, vmax = struct.unpack_from("<3f", b, 128), struct.unpack_from("<3f", b, 140)
    mn, mx = (vmin, vmax) if any(vmin) or any(vmax) else (hmin, hmax)
    return tex, cds, [round(v, 1) for v in mn], [round(v, 1) for v in mx]


RX_TEX = re.compile(r'"?\$(basetexture2?|bumpmap|bumpmap2|normalmap|envmapmask|detail|blendmodulatetexture|'
                    r'selfillummask|phongexponenttexture|lightwarptexture|iris|ambientoccltexture|basetexturetransform_)"?\s+"?([^"\r\n]+?)"?\s*$',
                    re.I | re.M)
RX_INC = re.compile(r'"?include"?\s+"?([^"\r\n]+?)"?\s*$', re.I | re.M)


def materiau(idx, nom, manquants, vus):
    n = ("materials/" + nom.strip("/\\").replace("\\", "/") + ".vmt").lower()
    n = re.sub(r"/+", "/", n)
    if n in vus:
        return True
    vus.add(n)
    if n not in idx:
        if os.path.exists(os.path.join(OUT, n)):
            return True
        return False
    txt = lire(idx, n)
    ecrire(n, txt)
    t = txt.decode("latin-1")
    for _, v in RX_TEX.findall(t):
        v = v.strip().replace("\\", "/")
        if v.lower().startswith("env_cubemap") or not v:
            continue
        p = ("materials/" + v.lower().removesuffix(".vtf") + ".vtf")
        if p in idx:
            ecrire(p, lire(idx, p))
        elif not os.path.exists(os.path.join(OUT, p)):
            manquants.add(p)
    for inc in RX_INC.findall(t):
        p = inc.strip().lower().replace("\\", "/")
        materiau(idx, p.removeprefix("materials/").removesuffix(".vmt"), manquants, vus)
    return True


def main():
    liste = [l.split("#")[0].strip().lower() for l in open(sys.argv[1], encoding="utf8")]
    liste = [l for l in liste if l]
    idx = index_packs()
    cat_p = os.path.join(ICI, "build", "catalogue_modeles.json")
    cat = json.load(open(cat_p, encoding="utf8")) if os.path.exists(cat_p) else {}
    for m in liste:
        if m not in idx:
            print("ABSENT des packs :", m)
            continue
        base = m[:-4]
        for ext in (".mdl", ".vvd", ".dx90.vtx", ".dx80.vtx", ".sw.vtx", ".vtx", ".phy"):
            if base + ext in idx:
                ecrire(base + ext, lire(idx, base + ext))
        b = lire(idx, m)
        tex, cds, mn, mx = infos_mdl(b)
        manq, vus, tex_ko = set(), set(), []
        for t in tex:
            ok = any(materiau(idx, (cd + t), manq, vus) for cd in cds) or materiau(idx, t, manq, vus)
            if not ok:
                tex_ko.append(t)
        cat[m] = dict(min=mn, max=mx, phy=(base + ".phy") in idx, textures_absentes=tex_ko, vtf_absents=sorted(manq),
                      pack=os.path.basename(os.path.dirname(idx[m][0])))
        etat = "OK" if not tex_ko and not manq else f"MANQUE {tex_ko} {sorted(manq)[:3]}"
        print(f"{m}  {[round(b_ - a) for a, b_ in zip(mn, mx)]}  phy={cat[m]['phy']}  {etat}")
    os.makedirs(os.path.dirname(cat_p), exist_ok=True)
    json.dump(cat, open(cat_p, "w", encoding="utf8"), indent=1)


if __name__ == "__main__":
    main()
