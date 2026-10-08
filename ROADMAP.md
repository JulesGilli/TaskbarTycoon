# Taskbar Tycoon — Feuille de route du contenu

Objectif : allonger la durée de vie sans casser la boucle actuelle (poser → améliorer → renaître),
et **sans jamais casser une sauvegarde existante**.

État actuel : 9 bâtiments, 16 cases, synergie entre voisins identiques, paliers x2,
renaissance (étoiles = √(gains / 100K)), 6 bonus d'étoiles, gains hors-ligne, statistiques.

---

## ✅ Phase 0 — Fondations (faite)

- Code découpé dans `tycoon/` : `content.py` (tables), `game.py` (logique), `save.py`,
  `ui.py`, `winapi.py`, `util.py`. `taskbar_tycoon.pyw` n'est plus qu'un lanceur.
- Sauvegardes versionnées (`version: 2`) avec migrations ; copie `save.v1.bak` avant conversion.
- Événements dans `Game` (`build`, `upgrade`, `sell`, `swap`, `slot`, `click`, `rebirth`, `perk`, `offline`)
  pour brancher succès, quêtes et coffres sans toucher aux actions.
- Statistiques persistantes, affichées en bas du panneau ⭐.
- Voisinage piloté par des données : `SAME_TYPE_BONUS` + `PAIR_RULES` (bonus **et malus**) dans `content.py`.
- Tests : `python -m unittest discover tests` · Équilibrage : `python tools/simulate.py`.

---

## ⚠ Phase 0.5 — Fin de partie qui s'emballe (à décider ensemble)

Constat sur une vraie partie : en 2 renaissances, 15 078 étoiles, tous les bonus au max sauf
Productivité, et +2,7 M d'étoiles disponibles à la renaissance suivante.
Cause : les étoiles croissent en √(gains) et chaque étoile ajoute +10 % **linéairement**,
donc chaque partie rapporte de quoi rendre la suivante beaucoup plus riche → explosion.

Pistes (aucune n'enlève d'étoiles déjà gagnées) :
1. **Bonus dégressif** : +10 % par étoile jusqu'à 100, puis la puissance croît en √ au-delà.
2. **Étoiles en log** au-delà d'un seuil : `gain = √(E/1e5)` jusqu'à 1e12, puis logarithmique.
3. **Contenu plus haut** : bâtiments jusqu'à 1e30+ pour que les gros nombres servent à quelque chose.
4. Garder l'explosion comme « fun » mais ajouter la **Transcendance** (phase 3.4) comme vrai mur.

→ À choisir avant la phase 2, sinon les nouveaux bâtiments seront dépassés en une partie.

---

## Phase 1 — Gains rapides

### 1.1 Succès 🏆 (≈ 40)
Chaque succès débloqué donne **+2 % de revenus permanents** (jamais perdus).
- Argent : 1K, 1M, 1B, 1T, 1Qa… · Collection : chaque type de bâtiment, 16 cases remplies
- Niveaux : 25 / 50 / 100 / 200 · Synergie : 3, 5, 8 identiques à la suite
- Renaissances : 1, 5, 10, 25 · Secrets : 1 000 clics, vendre un niveau 50, jouer à 3 h du matin…
UI : onglet 🏆 dans le panneau + toast au déblocage. Se branche sur les événements existants.

### 1.2 Pièce dorée 🪙
Toutes les 3–8 min, une pièce apparaît quelques secondes sur une case. Au clic, au hasard :
**Frénésie** (x7 pendant 30 s), **Jackpot** (+15 min de revenus), **Coup de main** (amélioration gratuite).
Bonus d'étoiles « Chance » : +10 % de fréquence par niveau.

### 1.3 Notifications discrètes (désactivables)
Nouveau bâtiment abordable, renaissance qui double le gain précédent, case achetable.

---

## Phase 2 — Le puzzle de placement ⭐ priorité

L'idée qui plaît : **où** on pose un bâtiment doit compter autant que **quoi** on pose.
Aujourd'hui la meilleure stratégie est « 16 fois le même bâtiment » ; il faut la casser.

### 2.1 Bonus et malus de voisinage (`PAIR_RULES`)

| Bâtiment | Voisin | Effet | Idée |
|---|---|---|---|
| Ferme | Scierie | **+40 %** | Village |
| Ferme | Usine | **−30 %** | Pollution |
| Mine | Usine | Usine **+75 %** | Industrie |
| Banque | Banque | **−20 %** | Concurrence (casse la monoculture) |
| Laboratoire | Mine | **−25 %** | Vibrations |
| Laboratoire | n'importe | **+5 % à toute la barre** | Recherche |
| Spatioport | Usine | **+50 %** | Chaîne logistique |
| Portail | n'importe | copie 20 % des revenus des voisins | Instable |
| Forge stellaire | Forge stellaire | **−15 %** au lieu de +25 % | Surchauffe |

- Les malus s'affichent en **rouge** dans l'infobulle et par un trait rouge entre les cases
  (le trait de couleur actuel montre déjà les synergies).
- Un aperçu en survolant le menu « Construire » : « ici : +40 % / −30 % ».
- Les règles « toute la barre » demandent d'étendre `adjacency()` à une portée globale.

### 2.2 Évolutions de bâtiments
Au niveau 50, un bâtiment peut **évoluer** (Ferme → Ranch → Agro-empire) : nouvelle icône,
revenu de base x10, niveau remis à 1, et **ses règles de voisinage changent** (le Ranch ne craint
plus l'Usine mais gêne la Banque…). 3 tiers × 9 bâtiments = 27 pièces de puzzle.

### 2.3 Nouveaux bâtiments de fin de partie
Débloqués après X renaissances : Trou noir 🕳 (malus à ses deux voisins, énorme revenu),
Ruche cosmique (bonus qui s'étend à 2 cases), Usine à réalités, Bibliothèque infinie…

### 2.4 Coffres de plans 🎁 (gacha léger, jamais d'argent réel)
- **Comment on en gagne** : pièce dorée (rare), succès, renaissance (1 par tranche d'étoiles),
  et achat avec l'argent du jeu à prix croissant.
- **Ce qu'ils contiennent** : des **cartes** qui modifient le puzzle plutôt que des chiffres bruts :
  - *Filtre à particules* (rare) : l'Usine ne pollue plus ses voisins
  - *Ferme dorée* (épique) : une variante de la Ferme, +100 % et synergie avec la Banque
  - *Pont* (rare) : deux cases séparées par une case vide comptent comme voisines
  - *Pierre angulaire* (légendaire) : une case dont le bâtiment reçoit les bonus de toutes les autres
- **Raretés** : Commune 60 %, Rare 30 %, Épique 9 %, Légendaire 1 %.
- **Garde-fous** : épique garanti tous les 20 coffres ; les doublons donnent des fragments pour
  améliorer une carte déjà possédée ; collection visible dans un onglet 🎴.
- Les cartes équipées restent après une renaissance (nombre d'emplacements limité → choix).

---

## Phase 3 — Méta-progression

### 3.1 Biomes de renaissance
À chaque renaissance, choisir 1 biome parmi 3 tirés au hasard : **Désert** (Fermes −50 %, Mines +100 %),
**Archipel** (10 cases, voisinage x2), **Métropole** (bâtiments −30 %, pas de hors-ligne),
**Forêt ancienne** (Scieries x3, paliers 5 niveaux plus tôt). Les biomes peuvent aussi modifier `PAIR_RULES`.

### 3.2 Défis
Parties à contraintes récompensées une fois : « Minimaliste » (1M avec 5 cases), « Monoculture »,
« Sans clic », « Course » (10M en 20 min), « Pollueur » (gagner 1B avec 4 Usines à côté de Fermes).

### 3.3 Automatisation (bonus d'étoiles chers)
**Contremaître** (améliore seul), **Architecte** (reconstruit la disposition après renaissance),
**Comptable** (renaissance auto au-delà d'un seuil).

### 3.4 Transcendance 🌌
Vers 500 étoiles au total (à recaler après la phase 0.5). Réinitialise étoiles et bonus,
donne des **Reliques** : 20 cases, voisinage à distance 2, 4ᵉ choix de biome, plus d'emplacements de cartes…

---

## Phase 4 — Confort et personnalisation
Thèmes de la barre (débloqués par succès), onglet Stats avec graphique, mode compact,
molette = améliorer, Ctrl+clic = vendre, `save.bak` tournant + export/import en texte.

---

## Ordre recommandé
1. ~~Phase 0~~ ✅
2. **Phase 0.5** : décider du rééquilibrage
3. **Phase 2.1** (bonus/malus de voisinage) + Phase 1.1 (succès)
4. Pièce dorée + Coffres de plans (la pièce sert de source de coffres)
5. Évolutions, biomes, automatisation
6. Défis, Transcendance, confort

Après chaque étape : `python -m unittest discover tests` puis `python tools/simulate.py`
(1ʳᵉ renaissance < 10 min, partie complète entre 30 min et 2 h).
