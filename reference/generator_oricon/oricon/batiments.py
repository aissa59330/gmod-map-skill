"""Bâtiments et décor du plan (prop_static posés sur le relief), région par région.

Règles (analyse Daro) : l'architecture vient de modèles, pas de boîtes ; pas de grille régulière (angles et
écarts variés) ; roches violettes Anaxes accordées aux textures du sol ; rien sur la lave ni sur les routes.
Chaque modèle est vérifié dans build/catalogue_modeles.json (rempli par tools/extrait_modeles.py) et sur disque.
Coordonnées données en « plan » (y vers le sud) comme docs/oricon_plans.html, converties en monde ici.
"""
import json, math, os, random, struct
from pathlib import Path
import numpy as np
from . import plan as P
from .relief import PAS
from . import geo

CONTENU = r"C:\Maps\content\oricon"
CATALOGUE = Path(__file__).resolve().parents[2] / "build" / "catalogue_modeles.json"

M = dict(  # nom court -> chemin (tous extraits et vérifiés)
    falaise1="models/rp_anaxes/anaxescliff01.mdl", falaise2="models/rp_anaxes/anaxescliff02.mdl",
    falaise3="models/rp_anaxes/anaxescliff03.mdl", roche1="models/rp_anaxes/anaxesrock01.mdl",
    roche2="models/rp_anaxes/anaxesrock02.mdl", roche3="models/rp_anaxes/anaxesrock03.mdl",
    cristal_a="models/props_abandoned/crystals/crystal_default/crystal_cluster_wall_huge_a.mdl",
    cristal_b="models/props_abandoned/crystals/crystal_default/crystal_cluster_wall_huge_b.mdl",
    ruine1="models/rakata/structures/rkp_arch_ruins_playscape_1.mdl",
    ruine2="models/rakata/structures/rkp_arch_ruins_playscape_2.mdl",
    trone="models/starwars/syphadias/props/sw_tor/bioware_ea/props/imperial/imp_sith_ruins_statue_chair.mdl",
    statue="models/starwars/syphadias/props/sw_tor/bioware_ea/props/ruins/ruins_large_statue.mdl",
    gardien="models/starwars/syphadias/props/sw_tor/bioware_ea/props/sith/sith_tomb_statue_01.mdl",
    obelisque="models/niksacokica/sith/sith_academy_main_obelisk.mdl",
    statue_brisee="models/niksacokica/ruins/ruins_jedi_statue_destroyed.mdl",
    deflecteur="models/props/starwars/tech/imperial_deflector.mdl",
    radome="models/shystudios/rb/rb_raydome.mdl",
    bastion="models/shystudios/rb/cornertower/rb_cornertower.mdl",
    tour_canon="models/shystudios/rb/cornertower/rb_blastertower.mdl",
    poutre="models/shystudios/rb/pipes/rb_pipetruss.mdl",
    reacteur="models/shystudios/rb/reactor/rb_reactor_core_lower.mdl",
    cage="models/shystudios/rb/reactor/reactor_cage.mdl",
    mirador="models/starwars/syphadias/props/sw_tor/bioware_ea/props/imperial/imp_guardhouse.mdl",
    chenille="models/starwars/syphadias/props/sw_tor/bioware_ea/props/imperial/imp_camper.mdl",
    cuve="models/starwars/syphadias/props/sw_tor/bioware_ea/props/neutral/neu_chem_tank.mdl",
    poste="models/starwars/syphadias/props/sw_tor/bioware_ea/props/neutral/neu_bunker_denova.mdl",
    abri="models/starwars/syphadias/props/sw_tor/bioware_ea/props/neutral/neu_bunker.mdl",
    tour_indus="models/starwars/syphadias/props/sw_tor/bioware_ea/props/neutral/neu_industrial_tower.mdl",
    tente="models/starwars/syphadias/props/sw_tor/bioware_ea/props/neutral/neu_tent_large.mdl",
    raffinerie="models/props/starwars/tech/refinery.mdl",
    turbolaser="models/props/starwars/weapons/imperial_turbolaser.mdl",
    piste="models/elitelukas/imp/landeplattform_v2.mdl",
    tourelle="models/elitelukas/imp/turret_ds.mdl",
    canon="models/niksacokica/imperial/imp_turret_manned.mdl",
    foreuse="models/niksacokica/construction/construction_mining_drill_01.mdl",
    grue="models/niksacokica/items/construction_crane.mdl",
    echafaud="models/jayarr/ond_scaff_platform.mdl",
    epave="models/salty/muni-debris.mdl",
    debris="models/niksacokica/debris/debris_ship_medium_e.mdl",
    atte="models/props/starwars/vehicles/atte_crash.mdl",
    # petits détails (dépôts, couverts, balises, débris)
    caisse1="models/elitelukas/imp/crate_tor_v1.mdl", caisse2="models/elitelukas/imp/crate_tor_v2.mdl",
    caisse3="models/elitelukas/imp/crate_tor_v3.mdl", caisse4="models/elitelukas/imp/crate_tor_v4.mdl",
    baril1="models/kingpommes/starwars/misc/imp_barrel_01.mdl", baril2="models/kingpommes/starwars/misc/imp_barrel_02.mdl",
    barricade="models/elitelukas/imp/barricade.mdl",
    barricade_rep="models/niksacokica/republic/rep_barricade_metal.mdl",
    barriere="models/reizer_props/srsp/sci_fi/reinforced_barrier_01/reinforced_barrier_01.mdl",
    balise="models/lordtrilobite/starwars/props/imp_landingbeacon.mdl",
    groupe="models/lt_c/sci_fi/generator_portable.mdl", bidon="models/lt_c/sci_fi/dm_container.mdl",
    antenne="models/niksacokica/neu/neu_antenna.mdl",
    reservoir="models/lordtrilobite/starwars/props/fueltank_scarif1_static.mdl",
    droide_hk="models/niksacokica/debris/debris_droid_parts_hk51_whole.mdl",
    droide_astro="models/niksacokica/debris/debris_droid_parts_astromech_body.mdl",
    terminal="models/niksacokica/tech/tech_holo_terminal_imp.mdl",
    # ruines, sanctuaires, champs de bataille
    gravats1="models/niksacokica/ruins/ruins_rubble_01.mdl", gravats2="models/niksacokica/ruins/ruins_rubble_02.mdl",
    gravats_bas1="models/niksacokica/ruins/ruins_rubble_01_a.mdl", gravats_bas2="models/niksacokica/ruins/ruins_rubble_02_a.mdl",
    statue_tete="models/niksacokica/ruins/ruins_jedi_statue_parts_head.mdl",
    statue_torse="models/niksacokica/ruins/ruins_jedi_statue_parts_torso.mdl",
    statue_bras="models/niksacokica/ruins/ruins_jedi_statue_parts_arm_01.mdl",
    autel="models/niksacokica/ruins/ruins_dark_altar.mdl",
    tombe1="models/niksacokica/sith/sith_gravestones_01.mdl", tombe2="models/niksacokica/sith/sith_gravestones_02.mdl",
    tombe3="models/niksacokica/sith/sith_gravestones_03.mdl", lampe_tombe="models/niksacokica/sith/sith_tombs_lamp02.mdl",
    os="models/niksacokica/bones/bone_pile_01.mdl", crane_krayt="models/niksacokica/bones/bone_skull_krayt.mdl",
    brasero="models/niksacokica/furniture/furn_stronghold_darklordsith_deco_floor_light.mdl",
    banniere="models/niksacokica/imperial/imp_banner_stand.mdl",
    banniere_tombee="models/niksacokica/imperial/imp_banner_damaged_fallen.mdl",
    ferraille1="models/niksacokica/imperial/imp_junk_01.mdl", ferraille2="models/niksacokica/imperial/imp_junk_02.mdl",
    ferraille3="models/niksacokica/imperial/imp_junk_03.mdl", caisse_imp="models/niksacokica/imperial/imp_crate_02_x08.mdl",
    caisse_cassee="models/niksacokica/imperial/imp_crate_broken.mdl",
    generateur_hs="models/niksacokica/imperial/imp_generator_plate_large_destroyed.mdl",
    moteur="models/niksacokica/debris/debris_generic_engine_01_env.mdl",
    plaque="models/niksacokica/construction/construction_metal_plank_large.mdl",
    benne="models/niksacokica/construction/construction_dumpster_droid.mdl",
    mortier="models/niksacokica/imperial/imp_mortar_manned.mdl",
    lampadaire="models/niksacokica/tech/tech_exterior_lightpost.mdl",
    # villages et bâtiments praticables (collision concave vérifiée : tools/convexes.py)
    maison_a="models/rakata/structures/mak_arch_house_a.mdl", maison_b="models/rakata/structures/mak_arch_house_b.mdl",
    immeuble="models/rakata/structures/mak_arch_blockbuildings_d.mdl", maison_dome="models/falloutuniverse/housewdome.mdl",
    bunker="models/cw_props_pote/campement/bunker.mdl", tour_anaxes="models/mason/venator/anaxestower.mdl",
    # bâtiments trouvés dans d'autres packs (iter 15) : SWTOR (Cosmos), Fallout Universe, Alysseum, map Ziost
    bunker_dome="models/starwars/syphadias/props/sw_tor/bioware_ea/props/neutral/neu_bunker_denova.mdl", bunker_bas="models/starwars/syphadias/props/sw_tor/bioware_ea/props/neutral/neu_bunker.mdl",
    guerite="models/starwars/syphadias/props/sw_tor/bioware_ea/props/imperial/imp_guardhouse.mdl",
    tente_grande="models/starwars/syphadias/props/sw_tor/bioware_ea/props/neutral/neu_tent_large.mdl", tente_moy="models/starwars/syphadias/props/sw_tor/bioware_ea/props/neutral/neu_tent_medium.mdl",
    tente_ouverte="models/starwars/syphadias/props/sw_tor/bioware_ea/props/republic/rep_tent_opensided.mdl", maison_tour="models/falloutuniverse/housewtower.mdl",
    tour_guet="models/reizer_props/alysseum_project/watch_towers/watch_tower_01/watch_tower_01.mdl",
    temple_sith="models/ziost/arch/zio_arch_temple_exterior.mdl",
    tente_dome="models/ziost/arch/hth_arch_camp_tent_large.mdl",
    # grotte sith
    arche="models/rakata/rak_rock_arch_01.mdl", mur_roche="models/rakata/rkp_env_rock_wall_large_01.mdl",
    statue_sith="models/starwars/syphadias/props/sw_tor/bioware_ea/props/alderaan/ald_statue_02.mdl",
    statue_sith2="models/starwars/syphadias/props/sw_tor/bioware_ea/props/sith/sith_interior_statue.mdl",
    banniere_sith="models/starwars/syphadias/props/sw_tor/bioware_ea/props/sith/sith_banner_huge.mdl",
    bassin_lave="models/niksacokica/furniture/furn_stronghold_darklordsith_deco_floor_lavapool.mdl",
)
INTERIEURS = {"maison_a", "maison_b", "immeuble", "maison_dome", "bunker", "tour_anaxes", "bunker_dome",
              "bunker_bas", "guerite", "maison_tour", "tente_grande", "tente_ouverte"}
ROCHE = "rp_anaxes/rp_anaxes_rockface_2"


DISPERSE = {"falaise1", "falaise2", "falaise3", "roche1", "roche2", "roche3", "cristal_a", "cristal_b", "debris",
            "echafaud", "obelisque"}
PETITS = {"caisse1", "caisse2", "caisse3", "caisse4", "baril1", "baril2", "barricade", "barricade_rep", "barriere",
          "balise", "groupe", "bidon", "antenne", "reservoir", "droide_hk", "droide_astro", "terminal",
          "gravats1", "gravats2", "gravats_bas1", "gravats_bas2", "statue_tete", "statue_torse", "statue_bras", "autel",
          "tombe1", "tombe2", "tombe3", "lampe_tombe", "os", "crane_krayt", "brasero", "banniere", "banniere_tombee",
          "ferraille1", "ferraille2", "ferraille3", "caisse_imp", "caisse_cassee", "generateur_hs", "moteur", "plaque",
          "benne", "mortier", "lampadaire", "bassin_lave"}
INCLINES = {"droide_hk", "droide_astro", "gravats_bas1", "gravats_bas2", "statue_bras", "os", "banniere_tombee",
            "ferraille1", "ferraille2", "caisse_cassee", "generateur_hs", "moteur", "plaque"}      # débris couchés selon la pente comme les roches
ROCHES = {"falaise1", "falaise2", "falaise3", "roche1", "roche2", "roche3"}


class Poseur:
    def __init__(self, vmf, H, lave, route, nappes=()):
        self.vmf, self.H, self.lave, self.route = vmf, H, lave, route
        self.nappes = list(nappes)      # dalles de lave réellement construites (rectangles, plus larges que le masque)
        cat = json.loads(CATALOGUE.read_text(encoding="utf8"))
        self.bb, self.statique, self.phy = {}, {}, {}
        for k, m in M.items():
            assert m in cat, f"modèle absent du catalogue : {m}"
            assert os.path.exists(os.path.join(CONTENU, m)), f"modèle absent du disque : {m}"
            # boîte réelle mesurée dans Blender (tools/mesure_modeles.py) : l'en-tête MDL peut mentir
            self.bb[k] = (np.array(cat[m].get("reel_min", cat[m]["min"])), np.array(cat[m].get("reel_max", cat[m]["max"])))
            with open(os.path.join(CONTENU, m), "rb") as f:
                drapeaux = struct.unpack_from("<i", f.read(160), 152)[0]
            self.statique[k] = bool(drapeaux & 0x10)        # STUDIOHDR_FLAGS_STATIC_PROP
            self.phy[k] = bool(cat[m]["phy"])
        self.occupe = []          # (x, y, rayon) monde
        self.n = {}
        self.refus = {"lave": 0, "route": 0, "place": 0, "bord": 0, "pente": 0, "chevauche": 0}
        self.journal, self.region = [], ""
        self.dynamiques = 0
        self.lumieres = 0
        self.rects = []           # empreintes orientées des bâtiments posés : (coins, k)
        self.poses = []           # (k, x, y, z_bas, yaw, hauteurs du sol sous l'empreinte)
        self.clips = 0
        self.interdit = []        # cercles (x, y, r) monde où aucun petit prop ne va (grille de spawn)

    # ---------------------------------------------------------------- relief
    def _ij(self, x, y):
        n = self.H.shape[0] - 1
        return (min(n, max(0, int(round((x + P.BORD) / PAS)))), min(n, max(0, int(round((y + P.BORD) / PAS)))))

    def sol(self, x, y):
        fx, fy = (x + P.BORD) / PAS, (y + P.BORD) / PAS
        n = self.H.shape[0] - 2
        i, j = min(n, max(0, int(fx))), min(n, max(0, int(fy)))
        tx, ty = fx - i, fy - j
        h = self.H
        return (h[i, j] * (1 - tx) * (1 - ty) + h[i + 1, j] * tx * (1 - ty) + h[i, j + 1] * (1 - tx) * ty
                + h[i + 1, j + 1] * tx * ty)

    def sur_nappe(self, x, y):
        """Le point (monde) est-il au-dessus d'une dalle de lave visible (sol plus bas que la surface de lave) ?"""
        return any(x0 <= x <= x1 and y0 <= y <= y1 and self.sol(x, y) < niv + 48 for x0, y0, x1, y1, niv in self.nappes)

    def empreinte_locale(self, k, marge=0):
        """Mêmes 16 points que `empreinte`, en coordonnées du modèle (u, v)."""
        mn, mx = self.bb[k]
        return [(u, v) for u in np.linspace(mn[0] - marge, mx[0] + marge, 4)
                for v in np.linspace(mn[1] - marge, mx[1] + marge, 4)]

    @staticmethod
    def rz(pitch, yaw, roll):
        """Fonction (u, v, w) -> composante z monde d'un point du modèle (angles Source, AngleMatrix)."""
        sp, cp = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
        sr, cr = math.sin(math.radians(roll)), math.cos(math.radians(roll))
        return lambda u, v, w: -sp * u + sr * cp * v + cr * cp * w

    def empreinte(self, k, x, y, yaw, marge=0):
        mn, mx = self.bb[k]
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        pts = []
        for u in np.linspace(mn[0] - marge, mx[0] + marge, 4):
            for v in np.linspace(mn[1] - marge, mx[1] + marge, 4):
                pts.append((x + u * c - v * s, y + u * s + v * c))
        return pts

    # ---------------------------------------------------------------- pose
    def _refus(self, raison, k, px, py, journal=True):
        if journal:
            self.refus[raison] += 1
            self.journal.append((self.region, k, raison, round(px), round(py)))
        return False

    def pose(self, k, px, py, *a, cherche=None, **kw):
        """Comme _pose ; pour un bâtiment (non dispersé), si le point exact est refusé on cherche le point
        accepté le plus proche dans un rayon `cherche` (par défaut 900), sur des anneaux de 150.
        Retourne le point plan retenu, ou None."""
        if cherche is None:
            cherche = 300 if k in ("obelisque", "echafaud") else 0 if k in DISPERSE else 120 if k in PETITS else 900
        if self._pose(k, px, py, *a, **kw):
            return px, py
        for r in range(150, cherche + 1, 150):
            n = max(6, int(2 * math.pi * r / 150))
            for i in range(n):
                t = 2 * math.pi * i / n
                q = px + r * math.cos(t), py + r * math.sin(t)
                if self._pose(k, *q, *a, journal=False, **kw):
                    return q
        return None

    def _pose(self, k, px, py, yaw=0.0, enfonce=8, dz=0.0, pitch=0.0, roll=0.0, libre=False, base="min",
             rayon=None, fade=None, solide=6, journal=True, pente_max=None, enfoui_max=0.75):
        """Pose le modèle k au point plan (px, py). base='min' : posé au plus bas du sol sous l'empreinte
        (aucun bord en l'air), 'moy' : hauteur moyenne (roches, enfoncées). Retourne True si posé."""
        x, y = P.monde(px, py)
        mn, mx = self.bb[k]
        r = rayon if rayon is not None else 0.35 * ((mx[0] - mn[0]) + (mx[1] - mn[1])) / 2
        marge = 8 if k in PETITS else 48         # petits props : empreinte serrée
        pts = self.empreinte(k, x, y, yaw, marge=marge)
        if any(max(abs(a), abs(b)) > P.BORD - 64 for a, b in pts):
            return self._refus("bord", k, px, py, journal)
        ij = [self._ij(a, b) for a, b in pts] + [self._ij(x, y)]
        if any(not np.isnan(self.lave[i, j]) for i, j in ij) or any(self.sur_nappe(a, b) for a, b in pts):
            return self._refus("lave", k, px, py, journal)
        if not libre:
            if any(self.route[i, j] > 0.4 for i, j in ij):
                return self._refus("route", k, px, py, journal)
            if k in DISPERSE and any(math.hypot(x - a, y - b) < r + rb for a, b, rb in self.occupe):
                return self._refus("place", k, px, py, journal)
        if k in PETITS and any(math.hypot(x - a, y - b) < rb for a, b, rb in self.interdit):
            return self._refus("place", k, px, py, journal)
        coins = self.rect(k, x, y, yaw)
        if not libre and k not in DISPERSE and any(chevauche(coins, c2) for c2, _ in self.rects):
            return self._refus("chevauche", k, px, py, journal)
        hs = [self.sol(a, b) for a, b in pts]
        haut = mx[2] - mn[2]
        if pente_max is None:
            if (k in DISPERSE and k not in ("obelisque", "echafaud")) or k in INCLINES:
                pente_max = 10 ** 6                   # roches et falaises : épousent la pente (voir plus bas)
            else:
                pente_max = min(280, max(64, 0.35 * haut))   # sinon le côté haut enterre un petit bâtiment
        if max(hs) - min(hs) > pente_max:          # bâtiment à cheval sur un bord de falaise : refusé
            return self._refus("pente", k, px, py, journal)
        if base == "min":
            z = min(hs) - mn[2] - enfonce + dz
        elif (k in ROCHES or k in INCLINES) and pitch == 0 and roll == 0:
            # roche / falaise : inclinée pour épouser le plan moyen du sol (35° max), enfoncée juste assez
            # pour qu'aucun coin ne reste en l'air, refusée si le relief la noie
            A = np.array([[1, a - x, b - y] for a, b in pts])
            (c0, gx, gy), *_ = np.linalg.lstsq(A, np.array(hs), rcond=None)
            cy_, sy_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            su, sv = gx * cy_ + gy * sy_, -gx * sy_ + gy * cy_
            pitch = -max(-35.0, min(35.0, math.degrees(math.atan(su))))
            roll = max(-35.0, min(35.0, math.degrees(math.atan(sv))))
            rz = self.rz(pitch, yaw, roll)
            # écart entre le sol et le dessous incliné du modèle, en chaque point de l'empreinte
            uvs = self.empreinte_locale(k, marge=marge)
            fond = [rz(u, v, mn[2]) for u, v in uvs]           # z relatif à l'origine
            # origine telle que le dessous suive le sol ; « creux » = sol plus bas que le dessous
            # le dessous passe partout sous le sol (il le touche au point le plus défavorable), puis 32 de plus
            z = min(h - f for h, f in zip(hs, fond)) - min(enfonce, 32)
            dessus = [z + rz(u, v, mx[2]) for u, v in uvs]
            noye = sum(h > d - 24 for h, d in zip(hs, dessus))
            if noye > len(hs) * (1 - enfoui_max) + 1:
                return self._refus("pente", k, px, py, journal)
            z += dz
        else:
            # roche posée à mi-pente : jamais plus de 32 de vide sous le côté bas, et refusée si la pente l'enterre
            z0 = min(float(np.mean(hs)), min(hs) + enfonce + 32)
            if max(hs) - (z0 - enfonce) > enfoui_max * haut:
                return self._refus("pente", k, px, py, journal)
            z = z0 - mn[2] - enfonce + dz
        e = dict(model=M[k], origin=f"{x:.0f} {y:.0f} {z:.0f}", angles=f"{pitch:.1f} {yaw:.1f} {roll:.1f}",
                 solid=solide, skin=0, disableshadows=0, screenspacefade=0)
        g = max(mx - mn)
        if g > 900 and (base != "min" or enfonce >= 100):
            # gros modèle enfoncé : son origine est sous terre -> éclairé comme dans le noir. Point d'éclairage
            # au-dessus du modèle, en plein air.
            self.lumieres += 1
            nom = f"or_lum_{self.lumieres}"
            self.vmf.create_ent("info_lighting", targetname=nom, origin=f"{x:.0f} {y:.0f} {z + mx[2] + 96:.0f}")
            e["lightingorigin"] = nom
        if k not in PETITS:
            fade = None                          # roches, épaves, bâtiments : visibles de loin, jamais de fondu
        elif fade is None:                       # petits props : fondu selon la plus grande dimension
            fade = (1200, 1600) if g < 48 else (2200, 2800) if g < 128 else (3500, 4200) if g < 300 else (5000, 6000)
        if fade:
            e.update(fademindist=fade[0], fademaxdist=fade[1])
        if self.statique[k]:
            self.vmf.create_ent("prop_static", **e)
        else:
            # modèle non compilé en $staticprop (fichier du créateur non modifiable) : prop_dynamic immobile
            e.pop("screenspacefade")
            e.update(DisableBoneFollowers=1, spawnflags=0, RandomAnimation=0, SetBodyGroup=0,
                     gmod_allowphysgun=0, gmod_allowtools="aucun")
            self.vmf.create_ent("prop_dynamic", **e)
            self.dynamiques += 1
        self.occupe.append((x, y, r))
        if k not in DISPERSE:
            self.rects.append((coins, k))
        self.poses.append((k, x, y, z + mn[2], yaw, hs))
        if not self.phy[k] and solide:
            self.clip(k, x, y, z, yaw)
        self.n[k] = self.n.get(k, 0) + 1
        return True

    def rect(self, k, x, y, yaw, retrait=0.12):
        """Coins de l'empreinte orientée, réduite de `retrait` de chaque côté (les modèles ne remplissent pas leur boîte)."""
        mn, mx = self.bb[k]
        if k in ("tour_guet", "tour_indus"):
            retrait = 0                          # tours sur pieds : la boîte est occupée jusqu'aux pieds
        du, dv = (mx[0] - mn[0]) * retrait, (mx[1] - mn[1]) * retrait
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        return [(x + u * c - v * s, y + u * s + v * c)
                for u, v in ((mn[0] + du, mn[1] + dv), (mx[0] - du, mn[1] + dv), (mx[0] - du, mx[1] - dv), (mn[0] + du, mx[1] - dv))]

    def clip(self, k, x, y, z, yaw):
        """Modèle sans maillage de collision (.phy absent) : bloc playerclip carré inscrit, pour ne pas le traverser."""
        mn, mx = self.bb[k]
        cu, cv = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        cx, cy = x + cu * c - cv * s, y + cu * s + cv * c
        d = 0.3 * min(mx[0] - mn[0], mx[1] - mn[1])
        d = max(16, int(d // 16) * 16)
        cx, cy = round(cx / 16) * 16, round(cy / 16) * 16
        z0 = int((z + mn[2]) // 16) * 16 - 32
        z1 = int((z + mx[2] - 0.15 * (mx[2] - mn[2])) // 16) * 16
        geo.boite(self.vmf, cx - d, cy - d, z0, cx + d, cy + d, z1, geo.CLIP)
        self.clips += 1

    def lumiere(self, x, y, z, couleur="255 196 140 260", d50=256, d0=720):
        """Lumière précalculée (monde)."""
        self.vmf.create_ent("light", origin=f"{x:.0f} {y:.0f} {z:.0f}", _light=couleur, _lightHDR="-1 -1 -1 1",
                            _fifty_percent_distance=d50, _zero_percent_distance=d0)
        self.n["_lumieres_int"] = self.n.get("_lumieres_int", 0) + 1

    def eclaire_interieur(self):
        """Lumières dans le dernier bâtiment praticable posé : au centre de sa boîte, une par niveau de ~360 u."""
        k, x, y, zb, yaw, _ = self.poses[-1]
        mn, mx = self.bb[k]
        cu, cv = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        cx, cy = x + cu * c - cv * s, y + cu * s + cv * c
        haut = mx[2] - mn[2]
        etages = max(1, int(haut // 360))
        grand = max(mx[0] - mn[0], mx[1] - mn[1]) > 900
        for e in range(etages):
            z = zb + 8 + min(110, haut * 0.6) + e * haut / etages
            self.lumiere(cx, cy, z, "255 200 150 320" if grand else "255 200 150 220",
                         d50=320 if grand else 220, d0=900 if grand else 600)

    def brut(self, k, x, y, z, yaw=0.0, pitch=0.0, roll=0.0, solide=6):
        """Pose directe en coordonnées MONDE (z = dessous du modèle), sans contrôle du relief (grotte)."""
        mn, mx = self.bb[k]
        e = dict(model=M[k], origin=f"{x:.0f} {y:.0f} {z - mn[2]:.0f}", angles=f"{pitch:.1f} {yaw:.1f} {roll:.1f}",
                 solid=solide, skin=0, disableshadows=0)
        if self.statique[k]:
            e["screenspacefade"] = 0
            self.vmf.create_ent("prop_static", **e)
        else:
            e.update(DisableBoneFollowers=1, spawnflags=0, RandomAnimation=0, SetBodyGroup=0,
                     gmod_allowphysgun=0, gmod_allowtools="aucun")
            self.vmf.create_ent("prop_dynamic", **e)
            self.dynamiques += 1
        if not self.phy[k] and solide:
            self.clip(k, x, y, z - mn[2], yaw)
        self.n[k] = self.n.get(k, 0) + 1


def chevauche(a, b):
    """Deux rectangles orientés (4 coins chacun) se recouvrent-ils ? (axes séparateurs)"""
    for poly in (a, b):
        for i in range(4):
            (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % 4]
            nx, ny = y0 - y1, x1 - x0
            pa = [nx * x + ny * y for x, y in a]
            pb = [nx * x + ny * y for x, y in b]
            if max(pa) <= min(pb) or max(pb) <= min(pa):
                return False
    return True


def yaw_plan(deg_svg):
    """Angle de rotation SVG (sens horaire, y vers le bas) -> yaw Source (sens trigo, y vers le haut)."""
    return -deg_svg


def autour(px, py, rayon, n, depart=0.0):
    for i in range(n):
        a = math.radians(depart + 360 * i / n)
        yield px + rayon * math.cos(a), py + rayon * math.sin(a), a


def cap_vers(px, py, cx, cy):
    """yaw Source pour que l'axe +x du modèle pointe du point (px, py) vers (cx, cy) (coordonnées plan)."""
    return math.degrees(math.atan2(-(cy - py), cx - px))


# ==================================================================== régions
def atterrissage(p, rnd):
    """A : piste de 3 aires, briefing sous tentes, dépôt, radôme. Spawn (−11 800, 12 200) laissé libre."""
    for k, (px, py) in enumerate([(-9700, 10600), (-9500, 12100), (-9800, 13600)]):
        p.pose("piste", px, py, yaw=90 + rnd.uniform(-6, 6), enfonce=110, libre=True)
    for px, py, yaw in [(-13600, 10300, 20), (-12900, 9800, -15), (-14200, 11000, 75)]:
        p.pose("tente", px, py, yaw=yaw)
    for px, py, yaw in [(-13900, 14300, 30), (-13000, 14900, -10)]:
        p.pose("chenille", px, py, yaw=yaw)
    for px, py, yaw in [(-14600, 13500, 0), (-12300, 15100, 90)]:
        p.pose("abri", px, py, yaw=yaw)
    p.pose("radome", -14600, 9500, yaw=15)
    for px, py in [(-8700, 9300), (-8800, 15000), (-15000, 15200)]:
        p.pose("mirador", px, py, yaw=rnd.uniform(0, 360))
    for px, py in [(-10800, 9400), (-8600, 12200)]:
        p.pose("canon", px, py, yaw=cap_vers(px, py, 0, 0))


def avant_poste(p, rnd):
    """B : cour autour du sceau (−12 100, 300), bâtiments en arc (pas d'alignement), relais au fond."""
    cx, cy = P.SCEAUX["B"]
    p.pose("deflecteur", -14300, -900, yaw=20)
    for px, py, yaw in [(-10400, -1300, 200), (-13900, 1500, 10)]:
        p.pose("bastion", px, py, yaw=yaw, enfonce=24)
    for px, py, yaw in [(-12700, -1600, 35), (-10200, 1500, -20)]:
        p.pose("poste", px, py, yaw=yaw)
    for px, py, _ in autour(cx, cy, 2500, 5, depart=-20):
        p.pose("mirador", px, py, yaw=cap_vers(px, py, cx, cy))
    p.pose("radome", -15000, 1000, yaw=40)
    for px, py in [(-9200, -1500), (-9100, 1700)]:
        p.pose("tourelle", px, py, yaw=cap_vers(px, py, -5000, py))
    for px, py in [(-10900, 300), (-11400, -900), (-11300, 1400)]:
        p.pose("canon", px, py, yaw=cap_vers(px, py, -6000, 0))
    for px, py, yaw in [(-13400, -300, 80), (-12500, 1900, 5)]:
        p.pose("abri", px, py, yaw=yaw)
    p.pose("chenille", -14700, -1800, yaw=60)


def fracture(p, rnd):
    """C : complexe Sith sur les lèvres de la faille + 3 descentes (ascenseur, éboulis, puits)."""
    cx, cy = P.SCEAUX["C"]
    a = math.radians(42)                                   # axe du complexe (SVG)
    for t in (-1900, -900, 200, 1300):
        for s in (-1, 1):
            px = cx + t * math.cos(a) - s * 1000 * math.sin(a)
            py = cy + t * math.sin(a) + s * 1000 * math.cos(a)
            p.pose(rnd.choice(["ruine1", "ruine2"]), px, py, yaw=yaw_plan(42) + 90 * s + rnd.uniform(-15, 15),
                   base="moy", enfonce=60)
    for t in range(-2000, 2001, 500):
        for s in (-1, 1):
            px = cx + t * math.cos(a) - s * 760 * math.sin(a)
            py = cy + t * math.sin(a) + s * 760 * math.cos(a)
            p.pose("obelisque", px, py, yaw=rnd.uniform(0, 90))
    p.pose("trone", cx + 2300 * math.cos(a), cy + 2300 * math.sin(a), yaw=yaw_plan(42) + 180)
    # descente 1 : ascenseur de chantier
    p.pose("grue", -12800, -8200, yaw=35, libre=True)
    p.pose("tour_indus", -12500, -8500, yaw=0)
    p.pose("cage", -13150, -7900, yaw=10)
    # descente 2 : éboulis
    for i in range(7):
        p.pose(rnd.choice(["roche1", "roche2", "roche3"]), -6200 + rnd.uniform(-600, 600),
               -3600 + rnd.uniform(-600, 600), yaw=rnd.uniform(0, 360), base="moy", enfonce=50, libre=True, enfoui_max=0.9, cherche=400)
    # descente 3 : puits
    q = p.pose("cage", -7600, -12400, yaw=0, libre=True)
    if q:
        p.pose("reacteur", *q, yaw=0, libre=True, cherche=0)       # au centre de la cage


def croiseur(p, rnd):
    """Nord : la frégate couchée dans son sillon, débris projetés en avant et sur les côtés."""
    S = P.SILLON
    ang = math.radians(S["angle"])
    yaw = yaw_plan(S["angle"])
    mn, mx = p.bb["epave"]
    ang_c = math.radians(-14)                               # axe du sillon (plan)
    vx, vy = math.cos(ang_c), math.sin(ang_c)
    hx, hy = S["c"][0], S["c"][1] + 1100                 # décalé vers le sud : la coque (2 950 de large) tient avant le bord
    yaw_c = yaw_plan(-14) - 90                              # axe long du modèle (+y) le long du sillon
    cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2       # centre réel de la coque (repère modèle)
    c, s_ = math.cos(math.radians(yaw_c)), math.sin(math.radians(yaw_c))
    ox, oy = cx * c - cy * s_, cx * s_ + cy * c             # décalage monde du centre
    p.pose("epave", hx - ox, hy + oy, yaw=yaw_c, roll=-6, enfonce=220, libre=True, base="min", cherche=0,
           pente_max=10 ** 6)
    ux, uy = vx, vy
    for i in range(10):
        t, s = rnd.uniform(-5000, 5500), rnd.choice([-1, 1]) * rnd.uniform(1300, 2400)
        p.pose("debris", hx + t * ux - s * uy, hy + t * uy + s * ux, yaw=rnd.uniform(0, 360),
               pitch=rnd.uniform(-15, 15), enfonce=60, base="moy", fade=(5000, 6000))
    p.pose("atte", hx + 3000 * ux + 1800 * uy, hy + 3000 * uy - 1800 * ux, yaw=yaw + 120, roll=18,
           enfonce=60, base="moy")


def dans_poly(px, py, poly):
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
            c = not c
    return c


def aiguille(p, rnd, px, py):
    """Aiguille d'obsidienne : 2 ou 3 falaises empilées et tournées (jusqu'à ~1 300 u), cristaux au pied."""
    yaw = rnd.uniform(0, 360)
    if not p.pose("falaise3", px, py, yaw=yaw, base="moy", enfonce=120, pitch=rnd.uniform(-6, 6)):
        return False
    etages = rnd.choice([1, 1, 2])
    for e in range(etages):
        p.pose(rnd.choice(["falaise3", "roche3"]), px + rnd.uniform(-60, 60), py + rnd.uniform(-60, 60),
               yaw=yaw + rnd.uniform(60, 140), dz=380 * (e + 1), base="moy", enfonce=120, libre=True,
               pitch=rnd.uniform(-8, 8), roll=rnd.uniform(-8, 8))
    for _ in range(rnd.choice([0, 1, 1])):
        a = rnd.uniform(0, 6.28)
        p.pose(rnd.choice(["cristal_a", "cristal_b"]), px + 420 * math.cos(a), py + 420 * math.sin(a),
               yaw=rnd.uniform(0, 360), base="moy", enfonce=30, fade=(2600, 3200), libre=True)
    return True


def obsidienne(p, rnd):
    """NE : labyrinthe ouvert d'aiguilles (tirage de Poisson, écart ≥ 760)."""
    poly = [(7200, -15800), (16000, -15800), (16000, -8000), (9600, -7200), (7000, -10400)]
    pts, essais = [], 0
    while len(pts) < 70 and essais < 6000:
        essais += 1
        px, py = rnd.uniform(7000, 16000), rnd.uniform(-15800, -7200)
        if dans_poly(px, py, poly) and all(math.hypot(px - a, py - b) > 760 for a, b in pts):
            if aiguille(p, rnd, px, py):
                pts.append((px, py))
    # blocs bas entre les aiguilles (couverts)
    for _ in range(60):
        px, py = rnd.uniform(7000, 16000), rnd.uniform(-15800, -7200)
        if dans_poly(px, py, poly):
            p.pose(rnd.choice(["roche1", "roche2"]), px, py, yaw=rnd.uniform(0, 360), base="moy", enfonce=40,
                   fade=(4500, 5500))


def temple(p, rnd):
    """D : sanctuaire Sith en ruine sur l'île, allée d'obélisques depuis la chaussée ouest."""
    cx, cy = P.SCEAUX["D"]
    for px, py, a in autour(cx, cy, 1250, 5, depart=15):
        p.pose(rnd.choice(["ruine1", "ruine2"]), px, py, yaw=math.degrees(-a) + 90, base="moy", enfonce=40)
    for px, py, a in autour(cx, cy, 650, 4, depart=45):
        p.pose("gardien", px, py, yaw=cap_vers(px, py, cx, cy) + 180)
    p.pose("trone", cx + 300, cy - 500, yaw=cap_vers(cx + 300, cy - 500, 6600, -200))
    # allée : de la chaussée (9 600, 1 200) vers le centre
    x0, y0 = 9600, 1200
    for i in range(1, 6):
        t = i / 6
        qx, qy = x0 + (cx - x0) * t, y0 + (cy - y0) * t
        nx, ny = -(cy - y0), (cx - x0)
        l = math.hypot(nx, ny)
        for s in (-1, 1):
            p.pose("obelisque", qx + s * 260 * nx / l, qy + s * 260 * ny / l, yaw=rnd.uniform(0, 90))
    for px, py in [(10200, 2900), (12800, 400), (12600, 3000)]:
        p.pose("statue", px, py, yaw=cap_vers(px, py, cx, cy))
    p.pose("statue_brisee", 10300, 200, yaw=40)
    for _ in range(14):
        a, r = rnd.uniform(0, 6.28), rnd.uniform(1700, 2500)
        p.pose(rnd.choice(["roche1", "roche2", "falaise2"]), cx + r * math.cos(a), cy + r * 1.05 * math.sin(a),
               yaw=rnd.uniform(0, 360), base="moy", enfonce=60, fade=(4500, 5500))


def ilot(p, rnd):
    cx, cy = 13400, 8200
    for _ in range(16):
        a, r = rnd.uniform(0, 6.28), rnd.uniform(0, 1300)
        p.pose(rnd.choice(["falaise1", "falaise2", "falaise3", "roche3"]), cx + r * math.cos(a),
               cy + 0.8 * r * math.sin(a), yaw=rnd.uniform(0, 360), base="moy", enfonce=80)


def raffinerie(p, rnd):
    """E' : cuves sur pieds, colonnes de raffinage, réacteur, poutres de tuyaux entre les blocs."""
    cx, cy = 7400, 11800
    for px, py, _ in autour(cx, cy, 1150, 4, depart=30):
        p.pose("cuve", px, py, yaw=rnd.uniform(0, 360))
    for px, py, a in autour(cx, cy, 500, 3, depart=-10):
        p.pose("raffinerie", px, py, yaw=math.degrees(-a))
    q = p.pose("cage", cx + 1600, cy - 300, yaw=0)
    if q:
        p.pose("reacteur", *q, yaw=0, libre=True, cherche=0)
    p.pose("poutre", cx - 200, cy + 900, yaw=8, enfonce=-260, libre=True)
    for px, py in [(cx - 1700, cy - 700), (cx - 1500, cy + 800), (cx + 900, cy + 1300), (cx + 600, cy - 1400)]:
        p.pose("tour_indus", px, py, yaw=rnd.uniform(0, 360))
    for px, py, yaw in [(cx - 900, cy - 1200, 30), (cx + 1900, cy + 700, 200)]:
        p.pose("grue", px, py, yaw=yaw)
    p.pose("mirador", 5600, 11300, yaw=0)


def mines(p, rnd):
    """E : foreuses et grues autour du bassin de lave, chenilles minières, poutres de tuyaux sur la lèvre."""
    B = P.MINE_BASSIN
    cx, cy = B["c"]
    for _, _, a in autour(cx, cy, 1, 7, depart=10):
        q = cx + (B["rx"] + 900) * math.cos(a), cy + (B["ry"] + 900) * math.sin(a)   # lèvre de l'ellipse
        p.pose("foreuse", q[0], q[1], yaw=math.degrees(-a))
    for px, py, yaw in [(cx - 1500, cy - 1900, 60), (cx + 1300, cy + 2000, 240), (cx + 1400, cy - 1500, 150)]:
        p.pose("grue", px, py, yaw=yaw)
    for px, py, yaw in [(-4300, 10400, 15), (-1100, 14600, 200)]:
        p.pose("chenille", px, py, yaw=yaw)
    p.pose("poutre", cx - 1500, cy + 300, yaw=90, enfonce=-220)
    for px, py in [(-4400, 13600), (-900, 10500), (-1000, 12800)]:
        p.pose("tour_indus", px, py, yaw=rnd.uniform(0, 360))
    for px, py, yaw in [(-4000, 11600, 80), (-1500, 10300, 10)]:
        p.pose("abri", px, py, yaw=yaw)
    for _ in range(10):
        p.pose("echafaud", cx + rnd.uniform(-2000, 2000), cy + rnd.uniform(-2600, 2600), yaw=rnd.uniform(0, 360),
               enfonce=4, fade=(4000, 5000))


def extraction(p, rnd):
    """H : 4 aires d'atterrissage décalées, tours de garde, défense anti-aérienne."""
    for px, py, yaw in [(12500, 12200, 4), (14100, 12000, -6), (12700, 13900, 92), (14300, 14000, 85)]:
        p.pose("piste", px, py, yaw=yaw, enfonce=110)
    for px, py in [(11800, 11500), (14700, 14500)]:
        p.pose("mirador", px, py, yaw=45)
    for px, py in [(14800, 11500), (12000, 14700)]:
        p.pose("tourelle", px, py, yaw=cap_vers(px, py, 13400, 13000) + 180)
    for px, py in [(13400, 11400), (11600, 13100), (13300, 15000)]:
        p.pose("canon", px, py, yaw=cap_vers(px, py, 13400, 13000) + 180)


def forteresse(p, rnd):
    """F : quatre tours-canons aux coins (tournées vers l'extérieur), trône et gardiens au centre (objectif final),
    cercle d'obélisques, batteries côté est. Les axes des rampes (ouest, nord, sud) restent dégagés."""
    def libre_axe(px, py):
        return not ((abs(py) < 500 and px < 0) or (abs(px) < 500))
    for ang in (32, -32):                                     # deux tours-canons côté est (pas de rampe)
        px, py = 1050 * math.cos(math.radians(ang)), 1050 * math.sin(math.radians(ang))
        p.pose("tour_canon", px, py, yaw=-ang - 90, enfonce=24, cherche=300)
    for a in (math.radians(135), math.radians(225)):          # batteries turbolaser au nord-ouest et au sud-ouest
        p.pose("turbolaser", 1330 * math.cos(a), 1330 * math.sin(a), yaw=math.degrees(-a), cherche=300)
    for ang in (64, -64):                                      # canons servis entre les tours-canons et les rampes
        px, py = 1520 * math.cos(math.radians(ang)), 1520 * math.sin(math.radians(ang))
        p.pose("canon", px, py, yaw=-ang, cherche=300)
    p.pose("trone", 0, 0, yaw=180)
    for px, py, a in autour(0, 0, 560, 6, depart=30):
        p.pose("gardien", px, py, yaw=math.degrees(-a))
    for px, py, a in autour(0, 0, 1650, 20, depart=9):
        if libre_axe(px, py):
            p.pose("obelisque", px, py, yaw=rnd.uniform(0, 90))


def cretes(p, rnd):
    """Roches violettes le long des crêtes de secteur et sur la lèvre du volcan (casse les arêtes lisses)."""
    for (x0, y0), (x1, y1) in P.CRETES:
        L = math.hypot(x1 - x0, y1 - y0)
        for i in range(int(L // 380)):
            t = (i + rnd.uniform(0.1, 0.9)) * 380 / L
            px, py = x0 + (x1 - x0) * t + rnd.uniform(-350, 350), y0 + (y1 - y0) * t + rnd.uniform(-350, 350)
            p.pose(rnd.choice(["falaise1", "falaise2", "falaise3", "roche3"]), px, py, yaw=rnd.uniform(0, 360),
                   base="moy", enfonce=140, enfoui_max=0.9, cherche=450)
    for px, py, a in autour(0, 0, P.CALDEIRA["r_bord"] + 250, 34, depart=3):
        if min(abs(math.degrees(a) % 90 - 0), abs(math.degrees(a) % 90 - 90)) < 12:
            continue                                        # brèches des rampes (et l'est, sans rampe)
        p.pose(rnd.choice(["falaise1", "falaise2", "falaise3"]), px, py, yaw=math.degrees(-a) + 90,
               base="moy", enfonce=160, enfoui_max=0.9, cherche=450)


TAS = ["caisse1", "caisse2", "caisse3", "caisse4", "caisse1", "baril1", "baril2", "baril1", "baril2", "groupe",
       "reservoir", "terminal", "antenne"]


def depot(p, rnd, px, py, n=12, rayon=420):
    """Dépôt de matériel : caisses (parfois empilées par 2-3), barils, groupes, réservoirs, autour d'un point."""
    for _ in range(n):
        a, r = rnd.uniform(0, 6.28), rnd.uniform(60, rayon)
        k = rnd.choice(TAS)
        qx, qy, yaw = px + r * math.cos(a), py + r * math.sin(a), rnd.uniform(0, 360)
        q = p.pose(k, qx, qy, yaw=yaw, enfonce=2, cherche=0)
        if q and k.startswith("caisse") and rnd.random() < 0.45:
            for e in range(rnd.choice([1, 1, 2])):         # pile : posée sur la caisse du dessous
                p.pose(rnd.choice(["caisse1", "caisse2", "caisse3", "caisse4"]), *q, yaw=yaw + rnd.uniform(-20, 20),
                       enfonce=2, dz=32 * (e + 1), libre=True, cherche=0)


def ligne(p, rnd, cx, cy, rayon, a0, a1, pas=260, modele=None):
    """Ligne de couverts en arc (angles plan en degrés), le long de la tangente, petits écarts irréguliers."""
    a = a0
    while a <= a1:
        t = math.radians(a)
        px, py = cx + rayon * math.cos(t), cy + rayon * math.sin(t)
        k = modele or rnd.choice(["barricade", "barricade", "barricade_rep", "barricade_rep"])
        rad = -a                                         # yaw Source de la direction radiale
        yaw = rad + 90 if k == "barricade" else rad      # axe long du modèle sur la tangente
        p.pose(k, px + rnd.uniform(-30, 30), py + rnd.uniform(-30, 30), yaw=yaw + rnd.uniform(-8, 8), enfonce=4,
               cherche=0)
        a += math.degrees(pas / rayon) * rnd.uniform(0.9, 1.6)


def couverts(p, rnd, cx, cy, r0, r1, n):
    """Couverts épars dans une grande cour : paires de barricades en V, orientées au hasard (pas de grille)."""
    for _ in range(n):
        a, r = rnd.uniform(0, 6.28), rnd.uniform(r0, r1)
        px, py, yaw = cx + r * math.cos(a), cy + r * math.sin(a), rnd.uniform(0, 360)
        q = p.pose("barricade", px, py, yaw=yaw, enfonce=4, cherche=150)
        if q:
            t = math.radians(-yaw)                       # même repère que le plan (y vers le sud)
            p.pose(rnd.choice(["barricade", "barricade_rep", "barricade"]), q[0] + 120 * math.cos(t) + 60 * math.sin(t),
                   q[1] + 120 * math.sin(t) - 60 * math.cos(t), yaw=yaw + rnd.choice([-55, 55]),
                   enfonce=4, cherche=60)


def details(p, rnd):
    """Petit décor : dépôts près des bâtiments, lignes de couverts, balises d'atterrissage, débris de droïdes."""
    # A : zone d'atterrissage
    for px, py in [(-13200, 10700), (-13300, 14100), (-12200, 9800), (-10800, 13900)]:
        depot(p, rnd, px, py)
    for px, py in [(-9700, 10600), (-9500, 12100), (-9800, 13600)]:
        p.pose("balise", px - 900, py + rnd.uniform(-200, 200), yaw=0, cherche=300)
    ligne(p, rnd, -11800, 12200, 2600, -40, 40)                  # couverts face au centre de la planète
    # B : avant-poste, cour du sceau
    cx, cy = P.SCEAUX["B"]
    for px, py in [(-12900, -900), (-11100, 1700), (-13500, 800), (-11500, -1300)]:
        depot(p, rnd, px, py, n=10)
    ligne(p, rnd, cx, cy, 1500, -50, 50)
    ligne(p, rnd, cx, cy, 1700, 130, 230)
    couverts(p, rnd, cx, cy, 350, 1300, 9)
    # C : fracture, chantier de l'ascenseur
    depot(p, rnd, -12100, -7800, n=14)
    depot(p, rnd, -7200, -11800, n=8)
    # croiseur : débris de droïdes et caisses éjectées autour de l'épave
    S = P.SILLON
    for _ in range(90):
        a, r = rnd.uniform(0, 6.28), rnd.uniform(1500, 3600)
        p.pose(rnd.choice(["droide_hk", "droide_astro", "droide_astro", "caisse2", "baril2"]),
               S["c"][0] + r * math.cos(a) * 1.4, S["c"][1] + 1100 + r * math.sin(a) * 0.7,
               yaw=rnd.uniform(0, 360), enfonce=6, cherche=0, base="moy")
    # raffinerie et mines
    for px, py in [(7000, 10900), (8100, 12500), (6300, 12300), (8800, 11200)]:
        depot(p, rnd, px, py, n=10)
    for px, py in [(-4000, 10900), (-1400, 11400), (-1800, 13900), (-3900, 14200), (-4600, 12500)]:
        depot(p, rnd, px, py, n=10)
    # H : extraction, balises entre les aires et ceinture de couverts
    for px, py in [(13300, 12100), (13500, 13950), (12600, 13050), (14200, 13000)]:
        p.pose("balise", px, py, yaw=rnd.uniform(0, 360), cherche=300)
    for px, py in [(11900, 12400), (14700, 13200), (13300, 14800)]:
        depot(p, rnd, px, py, n=10)
    ligne(p, rnd, 13400, 13000, 2300, 140, 260)
    couverts(p, rnd, 13400, 13000, 200, 1500, 6)
    couverts(p, rnd, -11000, 12000, 900, 2200, 6)          # A : entre les aires et le spawn
    # F : forteresse, couverts sur les trois rampes (sans les fermer)
    for a in (180, 90, 270):
        for s in (-1, 1):
            ligne(p, rnd, 0, 0, 2050, a + s * 9 - 4, a + s * 9 + 4, modele="barriere")


RUINE = ["gravats1", "gravats2", "gravats_bas1", "gravats_bas2", "gravats_bas1", "statue_bras", "statue_tete", "os",
         "banniere_tombee"]
BATAILLE = ["ferraille1", "ferraille2", "ferraille3", "caisse_cassee", "generateur_hs", "moteur", "plaque",
            "droide_hk", "droide_astro", "gravats_bas2", "banniere_tombee"]


def semis(p, rnd, cx, cy, r0, r1, n, choix, ellipse=1.0):
    """n objets tirés dans `choix`, semés au hasard dans un anneau (r0, r1)."""
    for _ in range(n):
        a, r = rnd.uniform(0, 6.28), rnd.uniform(r0, r1)
        p.pose(rnd.choice(choix), cx + r * math.cos(a), cy + ellipse * r * math.sin(a), yaw=rnd.uniform(0, 360),
               enfonce=6, base="moy", cherche=0)


def cimetiere(p, rnd, cx, cy, rangs=4, par_rang=6, cap=0.0):
    """Champ de stèles en rangs irréguliers (écart ~90), quelques lampes de tombe."""
    c, s_ = math.cos(math.radians(cap)), math.sin(math.radians(cap))
    for i in range(rangs):
        for j in range(par_rang):
            if rnd.random() < 0.2:
                continue                                  # stèle manquante
            u, v = (j - par_rang / 2) * 90 + rnd.uniform(-15, 15), (i - rangs / 2) * 110 + rnd.uniform(-15, 15)
            p.pose(rnd.choice(["tombe1", "tombe2", "tombe3"]), cx + u * c - v * s_, cy + u * s_ + v * c,
                   yaw=-cap + rnd.uniform(-10, 10), enfonce=6, cherche=0)
    for _ in range(3):
        p.pose("lampe_tombe", cx + rnd.uniform(-250, 250), cy + rnd.uniform(-200, 200), yaw=0, enfonce=2, cherche=0)


def ruines_detail(p, rnd):
    """Sanctuaires (temple D, complexe de la faille C, forteresse F) : gravats, statues brisées, stèles, braseros."""
    cx, cy = P.SCEAUX["D"]
    semis(p, rnd, cx, cy, 500, 1600, 40, RUINE)
    for px, py in [(cx - 700, cy + 900), (cx + 900, cy - 800)]:
        p.pose("statue_torse", px, py, yaw=rnd.uniform(0, 360), enfonce=30, cherche=200)
    p.pose("autel", cx, cy + 250, yaw=cap_vers(cx, cy + 250, 9600, 1200) + 90, cherche=150)
    for px, py, a in autour(cx, cy, 420, 6, depart=20):
        p.pose("brasero", px, py, yaw=0, enfonce=2, cherche=80)
    cimetiere(p, rnd, cx + 1300, cy + 1400, cap=-30)
    # faille C : le long de l'axe du complexe
    cx, cy = P.SCEAUX["C"]
    a = math.radians(42)
    for t in range(-2000, 2001, 400):
        for s in (-1, 1):
            d = rnd.uniform(300, 1300)
            p.pose(rnd.choice(RUINE), cx + t * math.cos(a) - s * d * math.sin(a), cy + t * math.sin(a) + s * d * math.cos(a),
                   yaw=rnd.uniform(0, 360), enfonce=6, base="moy", cherche=0)
    tx, ty = cx + 2300 * math.cos(a), cy + 2300 * math.sin(a)        # trône
    for px, py, _ in autour(tx, ty, 380, 4, depart=45):
        p.pose("brasero", px, py, yaw=0, enfonce=2, cherche=80)
    p.pose("autel", tx - 500 * math.cos(a), ty - 500 * math.sin(a), yaw=yaw_plan(42), cherche=150)
    cimetiere(p, rnd, cx - 1400 * math.cos(a) + 1300 * math.sin(a), cy - 1400 * math.sin(a) - 1300 * math.cos(a), cap=42)
    # forteresse F : braseros et bannières autour du trône (entre les gardiens)
    for px, py, a in autour(0, 0, 330, 6, depart=0):
        p.pose("brasero", px, py, yaw=0, enfonce=2, cherche=60)
    for px, py, a in autour(0, 0, 820, 8, depart=22):
        p.pose("banniere", px, py, yaw=math.degrees(-a), enfonce=2, cherche=80)


def bataille(p, rnd):
    """Champs de bataille entre les bases : épaves de matériel, gravats, crânes de krayt dans la plaine, mortiers."""
    for cx, cy, r in [(-6500, 4000, 2200), (-9000, 6200, 1600), (-5600, 9000, 1500), (4000, -4500, 2000),
                      (7500, 5500, 1800), (-3000, -9500, 1500), (9000, 9200, 1400)]:
        semis(p, rnd, cx, cy, 0, r, 26, BATAILLE)
    for px, py, yaw in [(-7800, 6800, 30), (5200, -6800, 200), (10400, 7800, 120), (-1200, -11500, 300)]:
        p.pose("crane_krayt", px, py, yaw=yaw, base="moy", enfonce=60, cherche=600)
    for px, py in [(-13300, -1500), (-14200, 1800), (12100, 12900), (14700, 13600), (-10800, 11000)]:
        p.pose("mortier", px, py, yaw=cap_vers(px, py, 0, 0), cherche=400)
    for cx, cy in [(-3800, 11400), (-1300, 12800), (7400, 11800)]:
        semis(p, rnd, cx, cy, 200, 1400, 14, ["benne", "plaque", "caisse_imp", "caisse_imp", "ferraille3"])


def lampadaires(p, rnd):
    """Lampadaires le long de la route circulaire (repères de navigation), côtés alternés."""
    n = int(2 * math.pi * P.ROUTE_R / 650)
    for i in range(n):
        a = 2 * math.pi * i / n
        r = P.ROUTE_R + (1 if i % 2 else -1) * 330
        p.pose("lampadaire", r * math.cos(a), r * math.sin(a), yaw=math.degrees(-a), enfonce=2, cherche=150)


# ==================================================================== villages et grotte (iter 14)
# bourgs à l'écart du cratère, entre les bases : combats de rue et d'intérieur ailleurs qu'au centre.
VILLAGES = [  # (nom, centre plan, rayons x/y, composition)
    ("bourg_sud_ouest", (-9200, 6300), (2300, 1100),
     ["immeuble", "maison_a", "maison_a", "maison_b", "maison_dome", "maison_tour", "bunker", "maison_b",
      "maison_b", "maison_dome", "tour_guet"]),
    ("hameau_grotte", (-5000, -7900), (1300, 900),
     ["maison_a", "maison_b", "maison_tour", "maison_dome", "tour_guet", "tente_moy", "maison_b"]),
    ("poste_minier_nord", (1400, -10200), (1500, 1100),
     ["bunker_dome", "tour_indus", "guerite", "bunker_bas", "maison_tour", "tente_grande", "tour_indus", "bunker"]),
    ("camp_est", (7600, -5300), (1300, 1100),
     ["bunker_dome", "guerite", "tente_ouverte", "tente_grande", "bunker_bas", "tour_guet", "tente_moy"]),
]
TEMPLE_SITH = (-10400, -5000)      # plaine plate à l'ouest (écart de relief < 60 sous l'empreinte)


def villages(p, rnd):
    for nom, (cx, cy), (rx, ry), compo in VILLAGES:
        n = len(compo)
        depart = rnd.uniform(0, 360)
        for i, k in enumerate(compo):
            a = math.radians(depart + 360 * i / n + rnd.uniform(-12, 12))
            f = rnd.uniform(0.55, 0.95)
            px, py = cx + rx * f * math.cos(a), cy + ry * f * math.sin(a)
            yaw = cap_vers(px, py, cx, cy) + rnd.choice([0, 90, 180, 270]) + rnd.uniform(-15, 15)
            # bâtiment praticable : sol presque plat sous l'empreinte, sinon le relief remonte dans les pièces
            pm = 40 if k in INTERIEURS else None
            if p.pose(k, px, py, yaw=yaw, enfonce=2 if pm else 6, cherche=750, pente_max=pm):
                p.eclaire_interieur()
        depot(p, rnd, cx, cy, n=10, rayon=380)
        couverts(p, rnd, cx, cy, 500, min(rx, ry) * 0.9, 6)
        for px, py, _ in autour(cx, cy, min(rx, ry) * 0.45, 4, depart=rnd.uniform(0, 90)):
            q = p.pose("lampadaire", px, py, yaw=rnd.uniform(0, 360), enfonce=2, cherche=200)
            if q:
                x, y = P.monde(*q)
                p.lumiere(x, y, p.sol(x, y) + 200, "255 190 130 300", d50=380, d0=1100)


def temple_sith(p, rnd):
    """Temple sith (map Ziost, auteur kawingo, utilisation autorisée avec crédit) sur la plaine ouest, campement
    de tentes et braseros autour, allée de bannières vers l'entrée."""
    cx, cy = TEMPLE_SITH
    q = p.pose("temple_sith", cx, cy, yaw=90, enfonce=272, cherche=600)   # socle à z=0, marches jusqu'à -232
    if not q:
        raise RuntimeError("temple sith : aucun emplacement accepté")
    x, y = P.monde(*q)
    z = p.sol(x, y)
    for dx, dy in ((0, 0), (500, 500), (-500, -500)):
        p.lumiere(x + dx, y + dy, z + 260, "255 110 80 380", d50=420, d0=1300)
    for dx, dy in ((1500, 0), (-1500, 0), (0, 1700), (0, -1700)):     # faces à l'ombre du couchant
        p.lumiere(x + dx, y + dy, p.sol(x + dx, y + dy) + 700, "255 150 110 450", d50=700, d0=2200)
    for px, py, a in autour(q[0], q[1], 1900, 7, depart=rnd.uniform(0, 50)):
        if p.pose("tente_dome", px, py, yaw=cap_vers(px, py, *q) + 180, enfonce=6, cherche=300):
            tx, ty = p.poses[-1][1:3]                 # position réelle (la recherche a pu la décaler)
            p.lumiere(tx, ty, p.sol(tx, ty) + 120, "255 170 110 200", d50=200, d0=600)
    for px, py, _ in autour(q[0], q[1], 1550, 8, depart=rnd.uniform(0, 45)):
        p.pose(rnd.choice(["brasero", "banniere_sith", "statue_sith2"]), px, py, yaw=cap_vers(px, py, *q), cherche=200)
    depot(p, rnd, q[0] + 1600, q[1] - 900, n=8, rayon=320)
    couverts(p, rnd, q[0], q[1], 1700, 2300, 6)


GROTTE = dict(c=(-6500, -10400), L=1920, W=1792, H=768, ep=64)


def grotte_sith(p, rnd):
    """Grotte sith : salle creusée (brushes de roche), entrée sous une arche rocheuse, statue géante sur un autel
    à gradins, bassins de lave, bannières, braseros. Murs extérieurs masqués par des parois rocheuses."""
    g = GROTTE
    X, Y = P.monde(*g["c"])
    L, W, Hc, ep = g["L"], g["W"], g["H"], g["ep"]
    x0, x1, y0, y1 = X - L // 2, X + L // 2, Y - W // 2, Y + W // 2
    hs = [p.sol(a, b) for a in np.linspace(x0 - 128, x1 + 128, 12) for b in np.linspace(y0 - 128, y1 + 128, 10)]
    z0 = int(math.ceil((max(hs) + 16) / 16) * 16)
    zb = int(math.floor((min(hs) - 96) / 16) * 16)
    zt = z0 + Hc
    v = p.vmf
    R = ROCHE
    geo.boite(v, x0 - ep, y0 - ep, zb, x1 + ep, y1 + ep, z0, R)                 # sol
    geo.boite(v, x0 - ep, y0 - ep, zt, x1 + ep, y1 + ep, zt + ep, R)           # plafond
    geo.boite(v, x0 - ep, y0 - ep, z0, x0, y1 + ep, zt, R)                     # ouest
    geo.boite(v, x0, y0 - ep, z0, x1, y0, zt, R)                               # sud (monde)
    geo.boite(v, x0, y1, z0, x1, y1 + ep, zt, R)                               # nord
    porte, hp = 320, 448                                                       # entrée est : 640 x 448
    geo.boite(v, x1, y0 - ep, z0, x1 + ep, Y - porte, zt, R)
    geo.boite(v, x1, Y + porte, z0, x1 + ep, y1 + ep, zt, R)
    geo.boite(v, x1, Y - porte, z0 + hp, x1 + ep, Y + porte, zt, R)
    det = v.create_ent("func_detail")
    zs, xm = z0, x1 + ep
    while zs > p.sol(xm + 8, Y) + 4 and zs > zb:                               # marches 8 x 16 vers dehors
        geo.boite(v, xm, Y - porte - 64, zb, xm + 16, Y + porte + 64, zs, R, ent=det)
        xm, zs = xm + 16, zs - 8
    for _ in range(26):                                                        # stalactites en gradins
        a, b = rnd.randrange(x0 + 64, x1 - 192, 16), rnd.randrange(y0 + 64, y1 - 192, 16)
        if abs(a - (X - 320)) < 520 and abs(b - Y) < 520:
            continue
        la, lb, d = rnd.choice([128, 192, 256, 320]), rnd.choice([128, 192, 256]), rnd.choice([64, 128, 192, 256])
        geo.boite(v, a, b, zt - d, min(x1, a + la), min(y1, b + lb), zt, R, ent=det)
    for _ in range(18):                                                        # renflements des parois
        cote = rnd.choice("nso")
        lg, pr, h = rnd.choice([192, 256, 384]), rnd.choice([48, 96, 144]), rnd.choice([160, 320, 512, Hc])
        if cote == "o":
            b = rnd.randrange(y0, y1 - lg, 16)
            geo.boite(v, x0, b, z0, x0 + pr, b + lg, z0 + h, R, ent=det)
        else:
            a = rnd.randrange(x0, x1 - lg - 256, 16)
            bb = (y0, y0 + pr) if cote == "s" else (y1 - pr, y1)
            geo.boite(v, a, bb[0], z0, a + lg, bb[1], z0 + h, R, ent=det)
    ax = X - 320                                                               # autel à 3 gradins de 16
    for i, demi in enumerate((416, 320, 224)):
        geo.boite(v, ax - demi, Y - demi, z0, ax + demi, Y + demi, z0 + 16 * (i + 1), R, ent=det)
    p.brut("statue_sith", ax, Y, z0 + 48, yaw=0)
    for sgn in (-1, 1):
        p.brut("statue", ax + 160, Y + sgn * 640, z0, yaw=0)
        p.brut("bassin_lave", ax + 640, Y + sgn * 260, z0, yaw=0)
        for xx in (x0 + 520, X + 300, x1 - 300):
            p.brut("statue_sith2", xx, Y + sgn * (W // 2 - 200), z0, yaw=-90 * sgn)
            p.brut("brasero", xx + 160, Y + sgn * (W // 2 - 260), z0)
        p.brut("banniere_sith", x0 + 60, Y + sgn * 520, zt - 70 - 557, yaw=0)
        p.brut("gardien", x1 - 160, Y + sgn * (porte + 140), z0, yaw=180)
    for k, (a, b) in (("autel", (ax + 520, Y)), ("os", (X + 500, Y - 500)), ("crane_krayt", (X + 200, Y + 520)),
                      ("tombe1", (x0 + 300, y0 + 260)), ("tombe2", (x0 + 300, y1 - 260)), ("os", (x0 + 600, y1 - 300))):
        p.brut(k, a, b, z0, yaw=rnd.uniform(0, 360))
    p.lumiere(ax + 260, Y, z0 + 520, "200 90 255 700", d50=700, d0=1800)     # violet sur la statue
    for sgn in (-1, 1):
        p.lumiere(ax + 640, Y + sgn * 260, z0 + 48, "255 70 30 400", d50=380, d0=1000)
        p.lumiere(X + 400, Y + sgn * 560, z0 + 220, "255 60 40 300", d50=420, d0=1200)
        p.lumiere(x0 + 300, Y + sgn * 600, z0 + 220, "255 60 40 260", d50=400, d0=1100)
    p.lumiere(x1 - 200, Y, z0 + 300, "255 140 100 180", d50=380, d0=1000)
    coins = [(x0 - 200, y0 - 200), (x1 + 200, y0 - 200), (x1 + 200, y1 + 200), (x0 - 200, y1 + 200)]
    p.rects.append((coins, "grotte"))
    p.occupe.append((X, Y, max(L, W) / 2 + 200))
    p.interdit.append((X, Y, max(L, W) / 2 + 200))
    def pied(k, x, y, yaw):                                                    # dessous = point le plus bas du sol
        (ax0, ay0, _), (ax1, ay1, _) = p.bb[k]
        c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        return min(p.sol(x + u * c - w * s_, y + u * s_ + w * c) for u in (ax0 * .8, 0, ax1 * .8)
                   for w in (ay0 * .8, 0, ay1 * .8)) - 24
    # habillage extérieur : anneau de falaises sombres (même roche que les parois), sur deux rangs
    tour = []
    for t in np.arange(0, 1, 1 / 10):
        tour += [(x0 - 230, y0 + t * (y1 - y0), 90), (x0 + t * (x1 - x0), y0 - 230, 0), (x0 + t * (x1 - x0), y1 + 230, 180)]
    for t in (0.08, 0.3):                                                      # de part et d'autre de l'entrée
        tour += [(x1 + 220, y0 + t * (y1 - y0) * 0.6, -90), (x1 + 220, y1 - t * (y1 - y0) * 0.6, -90)]
    for xx, yy, yw in tour:
        yw += rnd.uniform(-25, 25)
        k = rnd.choice(["falaise1", "falaise2", "falaise3"])
        z = pied(k, xx, yy, yw)
        p.brut(k, xx, yy, z, yaw=yw)
        if z + 520 < zt - 120:                                                 # second rang pour masquer la boîte
            k2 = rnd.choice(["falaise2", "falaise3", "roche3"])
            p.brut(k2, xx + rnd.uniform(-40, 40), yy + rnd.uniform(-40, 40), z + 440, yaw=yw + rnd.uniform(-40, 40))
    p.brut("roche3", x1 + 260, Y, zt - 200, yaw=rnd.uniform(0, 360), solide=0)   # linteau au-dessus de l'entrée
    for _ in range(6):
        p.brut(rnd.choice(["falaise1", "falaise2", "roche1", "roche2"]), rnd.uniform(x0 + 200, x1 - 200),
               rnd.uniform(y0 + 200, y1 - 200), zt + 32, yaw=rnd.uniform(0, 360))
    p.grotte = dict(X=X, Y=Y, z0=z0, zt=zt, x1=x1)


def place(vmf, H, lave, route, nappes=()):
    rnd = random.Random(4127)
    p = Poseur(vmf, H, lave, route, nappes)
    sx, sy = P.monde(*P.SPAWN_A)
    p.occupe.append((sx, sy, 700))            # grille de spawn laissée libre
    p.interdit.append((sx, sy, 800))
    for f in (grotte_sith, forteresse, atterrissage, avant_poste, fracture, croiseur, temple, ilot, raffinerie, mines,
              extraction, obsidienne, cretes, villages, temple_sith, details, ruines_detail, bataille, lampadaires):
        compte = lambda: sum(v for k, v in p.n.items() if not k.startswith("_"))
        avant, p.region = compte(), f.__name__
        f(p, rnd)
        p.n["_" + f.__name__] = compte() - avant
    journal = Path(__file__).resolve().parents[2] / "build" / "props_refus.json"
    journal.write_text(json.dumps(p.journal, indent=0), encoding="utf8")
    total = sum(v for k, v in p.n.items() if not k.startswith("_"))
    return dict(props=total, dynamiques=p.dynamiques, clips=p.clips, points_lumiere=p.lumieres, par_region={k[1:]: v for k, v in p.n.items() if k.startswith("_")}, refus=p.refus,
                par_modele={k: v for k, v in p.n.items() if not k.startswith("_")})
