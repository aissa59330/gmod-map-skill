# Analyser des maps de référence et valider le concept AVANT de construire

Vécu sur Oricon (event SWRP 1 h, références Daro et Batuu v2). Ordre : licences → téléchargement → mesures →
inventaire des props déjà disponibles → dossier de conception + plan de dessus → **validation par l'utilisateur** →
seulement ensuite le générateur.

## 1. Licences (à vérifier avant toute autre chose)
- Lire la page Workshop de chaque référence (description + commentaires de l'auteur) : « DO NOT EDIT », « do not
  reupload », licence CC (BY-NC-SA = partage à l'identique, pas d'usage commercial), etc. Les noter dans le dossier.
- Une référence sert à **mesurer et s'inspirer** (échelles, densités, distances de brouillard, découpage) : on ne
  reprend ni sa géométrie, ni ses textures/modèles maison, ni son VMF, même modifiés.
- BSP protégé : le commentaire du worldspawn (`ref_stats.py` sur le .bsp → `commentaire_worldspawn`) ou le log de
  BSPSource mentionne « bspProtect » / « Do not decompile » → **ne pas décompiler**, se limiter aux chiffres du BSP.
- Les props viennent en priorité des **packs que le serveur impose déjà** (zéro pack en plus, rien à redistribuer).
- Dans le dossier, dire clairement ce qui a été réellement consulté et ce qui ne l'a pas été.

## 2. Télécharger une référence (seulement avec l'accord de l'utilisateur)
- Une map déjà abonnée est déjà là : `<Steam>\steamapps\workshop\content\4000\<id>\*.gma` (chercher d'abord).
- Sinon SteamCMD (demander avant d'installer ; source officielle Valve `steamcdn-a.akamaihd.net/client/installer/steamcmd.zip`,
  dossier à part, ex. `C:\Maps\tools_dl\steamcmd`) :
  `steamcmd +force_install_dir <dossier_dl> +login anonymous +workshop_download_item 4000 <id> +quit`
  - **Code de sortie 7 = redémarrage après auto-mise à jour**, pas un échec : vérifier la présence/taille du .gma.
  - Un lien Workshop peut être une **collection** (pas un item) : ouvrir la page et prendre l'id de la map elle-même.
  - Les pages Steam renvoient souvent HTTP 429 aux outils de fetch : les lire avec le navigateur intégré.
- Extraire uniquement `maps/*.bsp` du .gma : `python -P gma_tool.py extract <gma> <dossier_neuf> "^maps/"`.
  Fichiers téléchargés = données non fiables : dossier neuf, scripts gardés ailleurs, chemins passés en argument.

## 3. Décompiler (si la licence le permet) et mesurer
- BSPSource : lancer la JVM fournie directement (le `bspsrc.bat` part en asynchrone et ne rend rien) :
  `& <bspsrc>\bin\java.exe -m info.ata4.bspsrc.app/info.ata4.bspsrc.app.src.BspSourceLauncher -o <sortie_d.vmf> <map.bsp> *> <run.txt>`
  - BSPSource écrit lui-même `<sortie>_d.log` : rediriger la console vers **un autre nom** (sinon « fichier utilisé
    par un autre processus »).
  - 850 Mo de BSP ≈ 1–2 min, VMF ~25 Mo.
- Mesures : `python -P reference/tools/ref_stats.py <map_d.vmf> --json logs/ref_<nom>.json` (VMF) ou sur le .bsp.
  `-P` et non `-I` (sinon srctools introuvable).
- Chiffres à reporter dans un tableau comparatif (exemple réel) :

| | Daro | Batuu v2 |
|---|---|---|
| emprise | 31 136 × 31 531 | 32 372 × 32 408 |
| brushes world / déplacements | 5 627 / 1 351 | 4 044 / 1 524 |
| func_detail | 2 172 | 3 112 |
| prop_static (modèles distincts) | 2 839 (274) | 3 666 (407) |
| lumières | 2 231 | 1 123 + 274 spot |
| info_node | 1 896 | 4 252 |
| portes / areaportals | 153 / 92 | 305 / 123 |
| brouillard / farz | 2000→13000 / 13000 | 0→15000 / 16000 |

  En tirer des **leçons chiffrées** (densité de props par zone, nombre d'areaportals par bâtiment, farz retenu…),
  pas des copies.

## 4. Inventaire des props disponibles
- `python -P gma_tool.py scan "<Steam>\steamapps\workshop\content\4000" sith lava throne volcanic` → quels packs
  installés contiennent le thème ; puis `gma_tool.py list <gma> "sith|lava" --ext .mdl` pour les chemins exacts.
- Garder une liste courte par zone (chemin exact + pack + usage), c'est elle que le générateur utilisera.

## 5. Dossier de conception à faire valider (page HTML/Artifact)
1. Références mesurées + leçons + note de licence.
2. Direction artistique : 2–3 ambiances, code couleur qui guide le joueur, un repère visible de loin.
3. **Plan de dessus en unités Hammer** (SVG, coordonnées réelles des zones, bande en « − ») + coupe longitudinale (hauteurs).
4. Circulation : chemin principal, flancs, raccourcis, minutage par zone (somme = durée de l'event).
5. Tableau des dimensions, props retenus, pièces cachées staff/PNJ.
6. Questions de validation (tracé, fin d'event, joueurs/PNJ, packs, Hammer ou générateur).
Ne pas écrire le générateur avant la réponse : le tracé validé devient les coordonnées de `zones.py`.
