# Taskbar Tycoon

Un petit idle game qui vit sur la barre des tâches de Windows. On pose des bâtiments, ils rapportent de l'argent pendant qu'on travaille, et leur emplacement compte autant que leur prix.

![La barre du jeu : l'argent à gauche, neuf bâtiments reliés entre eux, puis les boutons case, coffres et étoile](docs/barre.png)

Écrit en Python avec Tkinter, sans aucune dépendance à installer.

## Lancer le jeu

Il faut Windows et [Python](https://www.python.org/downloads/) (testé avec les versions 3.11, 3.12 et 3.14).

```
git clone https://github.com/JulesGilli/TaskbarTycoon.git
cd TaskbarTycoon
python taskbar_tycoon.pyw
```

On peut aussi double-cliquer sur `taskbar_tycoon.pyw`. La barre se pose sur la barre des tâches, reste au-dessus des autres fenêtres et se cache toute seule quand une application passe en plein écran.

## Jouer

| Geste | Effet |
|---|---|
| Clic sur une case vide | construire un bâtiment |
| Clic ou molette vers le haut sur un bâtiment | l'améliorer |
| Maj + clic | l'améliorer au maximum |
| Ctrl + clic | le faire évoluer (à partir du niveau 50) |
| Clic droit sur un bâtiment | déplacer, vendre, évoluer |
| Clic sur l'argent | gagner un petit bonus |
| Clic sur ⭐ | renaissance et boutique |
| Glisser la poignée ⋮ | déplacer la barre |
| Clic droit sur la poignée ⋮ | guide, sauvegardes, options |

Un tutoriel guide les premières minutes, et les autres systèmes apparaissent au fil des parties.

## Le voisinage

Deux bâtiments côte à côte s'aident ou se gênent. Une Ferme et une Scierie forment un Village (+40 % chacune), une Usine pollue la Ferme d'à côté (−30 %), une Mine alimente l'Usine (+75 %). Le menu de construction calcule le gain réel à l'endroit choisi, effet sur les voisins compris.

![Le menu Construire compare le gain, l'effet sur les voisins et le prix de chaque bâtiment](docs/construire.png)

Sur la barre, un trait vert signale un bonus, un trait rouge un malus. Le guide intégré liste toutes les règles :

![Le guide des voisins : ce que chaque bâtiment reçoit de ceux d'à côté](docs/guide.png)

## Ce qu'il y a dedans

- **12 bâtiments**, de la Ferme au Multivers, et **18 formes évoluées** qui changent les règles de voisinage.
- **Renaissance** : on repart de zéro contre des étoiles, avec 10 bonus permanents à acheter, dont trois automates qui jouent à notre place.
- **9 biomes** à choisir à chaque renaissance, presque tous avec un avantage et un inconvénient.
- **17 cartes** à trouver dans des coffres, pour tordre les règles du jeu. Tout se gagne en jouant, il n'y a aucun achat réel.
- **8 défis** à contraintes, **85 succès** et des pièces dorées à attraper.
- **Transcendance** : une deuxième couche de prestige, avec ses reliques.
- **Gains hors-ligne** : les bâtiments continuent de produire jeu fermé, à rendement réduit et pendant 8 h au départ.

| Les étoiles | Les cartes |
|---|---|
| ![L'onglet Étoiles : renaissance et boutique de bonus](docs/etoiles.png) | ![L'onglet Cartes : coffres, cartes équipées et collection](docs/cartes.png) |

## Sauvegardes

La partie est enregistrée toutes les 10 secondes dans `%USERPROFILE%\.taskbar_tycoon`, avec des copies de secours régulières. Le menu de la poignée ⋮ permet aussi de l'exporter ou de l'importer par le presse-papiers. Tout reste sur l'ordinateur : le jeu ne se connecte à rien.

Pour jouer une partie à part, donner un autre dossier dans la variable d'environnement `TASKBAR_TYCOON_DIR`.

## Le code

| Fichier | Rôle |
|---|---|
| `taskbar_tycoon.pyw` | le lanceur |
| `tycoon/content.py` | bâtiments, évolutions, biomes, règles de voisinage : toutes les tables d'équilibrage |
| `tycoon/cards.py`, `challenges.py`, `achievements.py`, `unlocks.py` | cartes, défis, succès, déblocages |
| `tycoon/game.py` | la logique du jeu, sans interface |
| `tycoon/ui.py`, `panel.py`, `picker.py`, `theme.py`, `anim.py` | la barre, les fenêtres et les animations |
| `tycoon/save.py` | sauvegardes, versions et migrations |
| `tycoon/winapi.py` | les appels à Windows (barre des tâches, plein écran) |
| `tools/` | des robots qui jouent tout seuls pour régler l'équilibrage |

```
python -m unittest discover tests
python tools/simulate.py
```

La suite est dans la [feuille de route](ROADMAP.md).
