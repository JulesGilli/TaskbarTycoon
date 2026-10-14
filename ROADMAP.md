# Taskbar Tycoon — Feuille de route du contenu

Objectif : allonger la durée de vie sans casser la boucle actuelle (poser → améliorer → renaître),
et **sans jamais casser une sauvegarde existante**.

État actuel : 12 bâtiments (dont 3 cosmiques), 16 à 20 cases, synergie entre voisins identiques,
paliers x2, renaissance (étoiles = √(gains / 100K)), 6 bonus d'étoiles, Transcendance avec
5 bonus de reliques, gains hors-ligne, statistiques.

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

## ✅ Phase 0.5 — Transcendance 🌌 (faite)

Choix : **garder l'emballement des étoiles** et ajouter une deuxième couche de prestige comme mur.

- Débloquée à **1M étoiles gagnées** (celles de la partie en cours comptent).
- Reliques ◆ = `floor(3 × (étoiles / 1M) ^ 0.25)` : 1M → 3, 16M → 6, 470M → 14.
  La racine quatrième est le mur : **16x plus d'étoiles pour 2x plus de reliques**.
- Remet à zéro : argent, cases, étoiles, bonus d'étoiles, renaissances.
  Garde : reliques, boutique de reliques, statistiques, total gagné.
- Chaque relique gagnée : **+50 % de revenus**, même dépensée.
- Boutique de reliques : Puissance cosmique (x2, sans limite), Écho stellaire (+2 % par étoile),
  Héritage (garde les bonus d'étoiles sauf Productivité), Horizon (16 → 20 cases),
  Distorsion (+4 h de hors-ligne max).
- Nouveaux bâtiments : 🕳 Trou noir (1ʳᵉ transcendance), ✴ Nébuleuse (2ᵉ), ♾ Multivers (3ᵉ).
- Panneau à 2 onglets ⭐ / 🌌, pastille violette sur l'étoile quand c'est disponible.
- Sauvegarde v3. Rythme : `python tools/simulate_transcend.py` (4 reliques → ~2–4 j pour revenir à 1M
  étoiles ; 14 reliques → ~10 h).

Idées pour plus tard : succès liés à la Transcendance, 4ᵉ bâtiment cosmique, reliques qui modifient
le voisinage (« Pont », voisinage à distance 2), une 3ᵉ couche si un jour la 2ᵉ s'emballe aussi.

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

### 3.4 Transcendance 🌌 → faite (voir phase 0.5)
Reste à brancher sur les phases suivantes : reliques donnant un 4ᵉ choix de biome,
plus d'emplacements de cartes, voisinage à distance 2.

---

## Phase 4 — Confort et personnalisation
Thèmes de la barre (débloqués par succès), onglet Stats avec graphique, mode compact,
molette = améliorer, Ctrl+clic = vendre, `save.bak` tournant + export/import en texte.

---

## Ordre recommandé
1. ~~Phase 0~~ ✅
2. ~~Phase 0.5 : Transcendance~~ ✅
3. **Phase 2.1** (bonus/malus de voisinage) + Phase 1.1 (succès)
4. Pièce dorée + Coffres de plans (la pièce sert de source de coffres)
5. Évolutions, biomes, automatisation
6. Défis, confort

Après chaque étape : `python -m unittest discover tests` puis `python tools/simulate.py`
(1ʳᵉ renaissance < 10 min, partie complète entre 30 min et 2 h).
