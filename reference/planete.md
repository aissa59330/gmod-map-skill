# Moteur « planète » (Oricon) — terrain ouvert en déplacements, réaliste, ±16 384

Code : `reference/generator_oricon/` (build.py + paquet `oricon/`), outils `reference/tools_oricon/`,
addon de photos `reference/addons/or_photos/`. Écrit de zéro pour Oricon (planète volcanique SWRP, ~100 joueurs,
sans logique de phases). **Réutiliser la méthode, pas le tracé.**

## Chaîne
`plan.py` (tracé en coordonnées « plan » : x est, y SUD ; monde Source = (x, −y))
→ `relief.py` `hauteurs(X, Y)` vectorisé numpy : altitude, lave (NaN = pas de lave), poids de route, nappes
→ `geo.py` : dalles de déplacement 992 u puissance 4 (32 × 32 sur ±15 872) posées sur un prisme nodraw de 8,
  peinture alpha (roche sur les pentes / abords de lave, terre sur les routes), nappes de lave = brushes plats,
  coque (sol nodraw, plafond ciel 7 168, murs ciel + clip joueur), blocs nodraw world sous le relief (bandes
  fusionnées, cachent la vue), func_viscluster au-dessus de 3 328
→ `ciel.py` : ciel 3D 1/16 qui prolonge le relief jusqu'à l'horizon (montagnes, volcans, mer de lave)
→ `batiments.py` : classe `Poseur` (prop_static posés sur le relief) + une fonction par lieu
→ `build.py` : ambiance (light_environment, shadow_control, env_sun, brouillard), spawns, export VMF + .json.

## Règles du Poseur (batiments.py)
- Chaque modèle vient du catalogue `build/catalogue_modeles.json` (rempli par `tools_oricon/extrait_modeles.py`
  depuis les .gma installés ; boîtes réelles mesurées par `mesure_modeles.py` via Blender, l'en-tête MDL ment parfois).
- `pose(k, px, py, yaw, enfonce, cherche, pente_max)` : refuse la lave, les routes, les chevauchements ;
  si refusé, cherche autour (spirale jusqu'à `cherche`). Bâtiment praticable : `pente_max` ~40 (sinon le relief
  remonte dans les pièces) et enfoncement faible.
- Pas de grille : angles et écarts variés (`autour`, `cap_vers`), architecture faite de modèles, pas de boîtes.
- `eclaire_interieur()` : lumière dans chaque bâtiment praticable (sinon intérieur noir).
- **Piège** : un modèle « praticable » (collision concave, `convexes.py`) peut n'être qu'une COQUE vide (terrain comme
  sol, aucun meuble). Vérifier sur une photo intérieure avant de le classer dans INTERIEURS.

## Vérifier sans compiler
`tools_oricon/trous.py` : marches et bords de lave visibles, props en l'air / trop enterrés, spawns mal placés,
routes trop raides → `build/trous.json`.

## Compiler et photographier
- `tools_oricon/compile.ps1 -Mode test|final [-Cpu]` : vbsp++ / vvis++ / vrad++ / bspzip++, **`-noskyboxrecurse`
  obligatoire** (voir SKILL.md § 5).
- `tools_oricon/photos_jeu.ps1 -Tag <iter> [-Cmd "mat_fullbright 1"]` : instance Gmod séparée (-multirun), addon
  `or_photos` copié puis retiré, points de vue en coordonnées MONDE, JPG + fps.txt dans shots\<Tag>. Ne tue que son PID.
  `-Cmd` = commandes client de diagnostic (solo local, sv_cheats posé par l'addon).
- Piège vécu : un vrai retour à la ligne dans une chaîne Lua (écrit via Python) casse tout l'addon → le jeu reste au
  spawn, aucune photo. Si la tournée ne produit rien : capturer la fenêtre (PrintWindow) avant de relancer.

## Diagnostiquer l'éclairage (ordre qui a marché)
1. Même défaut en GPU et en `-Cpu` → pas VRAD++.
2. Monter l'ambiance (×3) : si les ombres restent noires, le ciel n'est pas « vu » depuis ces points.
3. Chercher ce qui bloque le ciel : brushes hauts, gros props… et **le ciel 3D** (VRAD prolonge les rayons dedans).

## Reprendre des bâtiments d'une autre map
- Lire d'abord la licence sur la page Workshop (beaucoup disent « do not edit » : Lothal, Daro, Kamino, Vardos de
  Bananakin) ; autorisé avec crédit : Dantooine, Arbooine (Goldie) ; open source sous conditions (publication
  publique, open source, crédits) : Vassek 3, Temple, Fort, Swamp.
- Téléchargement : SteamCMD (Valve) `+login anonymous +workshop_download_item 4000 <id>` dans `C:\Maps\steamcmd`
  (code de sortie 7 au premier lancement = auto-mise à jour, le fichier est quand même là) ; extraire le .bsp du .gma.
- Décompilation : BSPSource (GitHub ata4/bspsrc, version Windows avec Java inclus) :
  `C:\Maps\bspsrc\bin\java.exe -m info.ata4.bspsrc.app/info.ata4.bspsrc.app.src.BspSourceLauncher -o out.vmf map.bsp`.
- Repérer les bâtiments : vue de dessus des brushes non-nature (Pillow) + portes + altitudes ; les textures sont
  souvent embarquées dans le .bsp (à embarquer aussi ou map d'origine requise). Créditer l'auteur dans la description.
