"""Inventorier les packs Workshop (.gma) déjà installés, sans rien télécharger.

  python -P gma_tool.py scan    <dossier>  <mot> [mot...]   # quels addons contiennent ces mots (chemins)
  python -P gma_tool.py list    <fichier.gma> <regex> [--ext .mdl]   # chemins d'un addon qui matchent
  python -P gma_tool.py extract <fichier.gma> <dossier_sortie> <regex>  # extraire ces fichiers + résumé par dossier

Dossiers utiles : <Steam>\\steamapps\\workshop\\content\\4000 (abonnements) et garrysmod\\addons.
But : trouver les props/textures d'un thème DANS les packs que le serveur impose déjà (zéro pack en plus),
et noter leurs vrais chemins (jamais de mémoire). L'extraction refuse les chemins qui sortent du dossier de sortie.
Pour l'extraction complète d'un pack destiné à la compilation : extract_workshop.py.
"""
import sys, os, re, struct, collections


def rstr(f):
    b = bytearray()
    while True:
        c = f.read(1)
        if not c or c == b"\0":
            return bytes(b)
        b += c


def read_table(f):
    """Retourne (titre, [(chemin, taille)]) ; le curseur est laissé au début des données."""
    if f.read(4) != b"GMAD":
        raise ValueError("pas un .gma")
    ver = f.read(1)[0]; f.read(16)  # steamid + horodatage
    if ver > 1:
        while rstr(f):
            pass
    title = rstr(f).decode("utf-8", "replace"); rstr(f); rstr(f); f.read(4)
    entries = []
    while struct.unpack("<I", f.read(4))[0] != 0:
        n = rstr(f).decode("utf-8", "replace"); size = struct.unpack("<q", f.read(8))[0]; f.read(4)
        entries.append((n, size))
    return title, entries


def scan(root, words):
    words = [w.lower() for w in words]
    for dp, _, fn in os.walk(root):
        for n in fn:
            if not n.endswith(".gma"):
                continue
            p = os.path.join(dp, n)
            try:
                with open(p, "rb") as f:
                    title, entries = read_table(f)
            except Exception as e:
                print("ERR", p, e); continue
            hits = collections.Counter(w for name, _ in entries for w in words if w in name.lower())
            if hits:
                print(f"{os.path.relpath(p, root)} | {title} | {len(entries)} fichiers | "
                      f"{dict(hits)} | {os.path.getsize(p) // 1048576} Mo")


def list_(gma, rx, ext):
    with open(gma, "rb") as f:
        title, entries = read_table(f)
    print("#", title)
    for n, size in entries:
        if (not ext or n.lower().endswith(ext)) and rx.search(n):
            print(n)


def extract(gma, out, rx):
    out = os.path.normpath(os.path.abspath(out))
    summ, sizes = collections.Counter(), collections.Counter()
    with open(gma, "rb") as f:
        title, entries = read_table(f)
        print("#", title)
        off = f.tell()
        for n, size in entries:
            parts = n.lower().split("/")
            key = "/".join(parts[:2]) if parts[0] in ("models", "materials", "sound") else parts[0]
            summ[key] += 1; sizes[key] += size
            if rx.search(n):
                dst = os.path.normpath(os.path.join(out, n))
                if dst.startswith(out + os.sep):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    f.seek(off)
                    with open(dst, "wb") as o:
                        rem = size
                        while rem:
                            chunk = f.read(min(rem, 1 << 20)); o.write(chunk); rem -= len(chunk)
                else:
                    print("IGNORÉ (chemin hors dossier)", n)
            off += size
    print(len(entries), "fichiers dans le pack ; plus gros dossiers :")
    for k, v in sizes.most_common(25):
        print(f"  {v // 1048576:5d} Mo {summ[k]:5d} f  {k}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == "scan":
        scan(a[1], a[2:])
    elif len(a) >= 3 and a[0] == "list":
        ext = a[a.index("--ext") + 1].lower() if "--ext" in a else ""
        list_(a[1], re.compile(a[2], re.I), ext)
    elif len(a) == 4 and a[0] == "extract":
        extract(a[1], a[2], re.compile(a[3], re.I))
    else:
        print(__doc__); sys.exit(1)
