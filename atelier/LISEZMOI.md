# Atelier — éditeur de maps Gmod

L'Atelier est l'application qui accompagne la compétence `gmod-map`. Elle permet de :
- voir et retoucher une map en 3D (déplacer, ajouter ou retirer des bâtiments et des objets) ;
- emprunter des bâtiments à d'autres maps installées, **en respectant leur licence** et en créditant leurs créateurs ;
- générer et compiler la map sans passer par la ligne de commande.

Toutes les retouches sont enregistrées à part : le `.vmf` d'origine n'est jamais modifié.

## Ce qu'il faut
| Logiciel | Obligatoire ? | Pourquoi |
|---|---|---|
| Python 3.10+ et `srctools` (`python -m pip install srctools`) | oui | le serveur de l'Atelier et la lecture des maps |
| Garry's Mod (Steam) | oui | les modèles, les textures et les outils de compilation (trouvé automatiquement) |
| Blender 4.x + addon **Plumber** | pour la 3D | aperçus 3D et vignettes des modèles (trouvé automatiquement) |
| Node.js LTS | pour l'application de bureau | télécharge Electron (sinon l'Atelier s'ouvre dans le navigateur) |
| Internet | oui | la vue 3D charge la bibliothèque three.js en ligne |

## Lancer
- **Dans le navigateur** : double-clic sur `lancer.bat`. La page `http://localhost:8765` s'ouvre ; laisse la fenêtre noire
  ouverte pendant que tu travailles.
- **Sur le bureau (recommandé)** : une seule fois, double-clic sur `installer.bat`. Il installe Electron dans `app\node_modules`
  et crée le raccourci **« Atelier »** sur le bureau. Ensuite, double-clic sur ce raccourci.
- **Dans sa propre fenêtre, sans raccourci** : après l'installation, double-clic sur `Atelier.cmd`.

Au premier lancement, l'Atelier cherche Gmod, Blender et Claude tout seul. Si un chemin n'est pas trouvé, il se règle dans
l'écran des réglages (le fichier `reglages.json` est créé à côté, il reste sur ton PC).

## Projets
- « Nouvelle map » crée un dossier avec `atelier.json` et un `.vmf` de départ.
- `projet_exemple.json` montre les clés d'un projet fait avec un générateur Python (comme ceux de `reference/`).
- Les fichiers `projets.json`, `reglages.json` et `inventaire.json` sont propres à chaque PC : ils ne sont pas partagés.
