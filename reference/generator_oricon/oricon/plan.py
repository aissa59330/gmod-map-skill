"""Tracé de la planète Oricon, repris du plan validé (docs/oricon_plans.html).

Coordonnées « plan » : x vers l'est, y vers le SUD (comme le dessin SVG). Monde Source : (x, -y).
Tout ce qui touche le bord est prolongé au-delà de ±16 384 (LOIN) pour éviter les effets de bord.
"""
from .outils import bezier

BORD = 15872                 # bord du terrain (31 744 = 32 dalles de 992)
JOUABLE = 15440              # clip joueur
PLAFOND = 7168               # ciel jouable
BASE_Z = -2048               # dessous des dalles de terrain
LOIN = 20000


def monde(px, py):
    return px, -py


# ------------------------------------------------------------------ altitudes (u)
Z_PLAINE = 0
Z_PLATEAU = 512              # A atterrissage, champs d'obsidienne
Z_CRATERE = 1100             # fond du cratère, forteresse
Z_BORD_CRATERE = 2400        # crête du volcan
Z_RAMPE_HAUT = 1250          # brèche des rampes dans la crête

# niveaux de lave (surface)
LAVE_DOUVE = 1000            # douve autour de la forteresse
LAVE_MER = -256
LAVE_FAILLE = -1460
LAVE_MINE = -448

# ------------------------------------------------------------------ régions
CALDEIRA = dict(c=(0, 0), r_cone=6000, r_bord=2800, r_fond=2350, douve=(1925, 2225), r_fort=1900)
RAMPES = [(-1, 0), (0, -1), (0, 1)]          # ouest, nord, sud (directions plan)
ROUTE_R = 7400                               # route circulaire

ATTERRISSAGE = (-15400, 8800, -8200, 15600)  # A, plateau +512
AVANT_POSTE = (-15600, -2200, -8600, 2200)   # B, plaine aplanie (resserré pour laisser la crête 1)
MINES = (-5000, 9600, -400, 15400)           # E, fosse d'exploitation
MINE_BASSIN = dict(c=(-2700, 12500), rx=760, ry=1600, pont=220, ilot=380)
EXTRACTION = (11400, 11000, 15200, 15200)    # H

OBSIDIENNE = [(7200, -LOIN), (LOIN, -LOIN), (LOIN, -8000), (9600, -7200), (7000, -10400)]

# Grande Fracture : contour, canyon secondaire, rivière de lave
FAILLE = [(-LOIN, -17000), (-11600, -12400), (-7600, -8400), (-4600, -5600), (-3800, -4400),
          (-5600, -3800), (-9200, -6400), (-13200, -9600), (-LOIN, -12200)]
FAILLE_NORD = [(-10200, -10600), (-8800, -LOIN), (-5600, -LOIN), (-8200, -9600)]
RIVIERE = [(-LOIN, -14200), (-11800, -10800), (-7800, -6900), (-4600, -4900)]
Z_FOND_FAILLE = -1400
Z_FOND_CANYON = -900

# crêtes de secteur (la 2e est décalée vers l'ouest pour ne pas couper les mines)
CRETES = [((-6800, 2000), (-17000, 3800)), ((-3600, 6800), (-7600, 17000)),
          ((4000, -6000), (6600, -17000)), ((-2000, -6800), (-2900, -12800))]

# croiseur écrasé : sillon d'impact (centre, demi-longueur, demi-largeur, angle SVG)
SILLON = dict(c=(2000, -14350), L=3600, l=850, angle=-14)


def mer(loin=LOIN):
    """Contour de la mer de lave (est / sud-est)."""
    p = [(loin, -6400)]
    p += bezier((16384, -6400), (11000, -6000), (8600, -2600), (8400, 1600))
    p += bezier((8400, 1600), (8200, 5600), (7400, 7600), (3800, 8400))[1:]
    p += bezier((3800, 8400), (1200, 9000), (400, 12000), (200, 16384))[1:]
    p += [(200, loin), (loin, loin)]
    return p


ILES = [  # (forme, paramètres, altitude, rugosité)
    ("ellipse", (11400, 1600, 2600, 2800), 192, 60),      # D temple
    ("ellipse", (13400, 8200, 1900, 1500), 160, 520),     # îlot rocheux
    ("ellipse", (7400, 11800, 2400, 1900), 112, 50),      # E' raffinerie
    ("rect", EXTRACTION, 128, 30),                         # H extraction
]
CHAUSSEES = [((6600, -200), (9600, 1200)), ((11600, 4000), (12600, 7200)), ((-200, 10900), (5400, 11400)),
             ((9400, 11800), (11600, 12600)), ((14000, 9400), (14000, 11200)), ((13200, -7600), (12000, -600))]

# coulée : de la douve du cratère jusqu'à la mer, en terrasses
COULEE = [(1500, 1500)] + bezier((3200, 3400), (5000, 5000), (5200, 6200), (6400, 8400))
COULEE_TERRASSES = 8
COULEE_LARGEUR = 200          # demi-largeur du chenal

SCEAUX = {"B": (-12100, 300), "C": (-9200, -8400), "D": (11400, 1600), "E": (-2700, 12500)}
SPAWN_A = (-11800, 12200)
