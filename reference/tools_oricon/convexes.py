"""Compte les pièces convexes de la collision (.phy) d'un modèle : 1-2 = bloc plein (on ne rentre pas dedans),
beaucoup = collision concave (murs séparés : bâtiment praticable).   python -P tools/convexes.py <liste.txt>"""
import struct, os, sys
B = r"C:\Maps\content\oricon"


def convexes(chemin):
    b = open(chemin, "rb").read()
    hsize, _, nsol, _ = struct.unpack_from("<iiii", b)
    off, total = hsize, 0
    for _ in range(nsol):
        taille = struct.unpack_from("<i", b, off)[0]
        debut = off + 4
        if b[debut:debut + 4] != b"VPHY":
            return None
        cs = debut + 28                      # IVP_Compact_Surface
        racine = cs + struct.unpack_from("<i", b, cs + 32)[0]
        p, pts = cs + 48, None
        while p < racine:
            cpo, _, _, nt, _ = struct.unpack_from("<iiIhh", b, p)   # IVP_Compact_Ledge puis nt triangles de 16
            pts = p + cpo if pts is None else pts                   # les sommets suivent toutes les pièces
            if p >= pts or nt <= 0:
                break
            total += 1
            p += 16 + nt * 16
        off = debut + taille
    return total


if __name__ == "__main__":
    for m in open(sys.argv[1]).read().split():
        p = os.path.join(B, m[:-4] + ".phy")
        print(m.split("/")[-1], convexes(p) if os.path.exists(p) else "pas de phy")
