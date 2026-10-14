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

### ✅ 1.1 Succès 🏆 (fait)
57 succès dans `tycoon/achievements.py`, 11 catégories : Fortune, Revenu, Construction, Niveaux,
Voisinage, Renaissance, Transcendance, Boutiques, Clics, Temps et 4 Secrets.
- Chacun : **+2 % de revenus pour toujours** (gardé après renaissance et transcendance).
- Vérifiés après chaque action et chaque seconde ; rattrapés au premier lancement d'une vieille sauvegarde.
- Onglet 🏆 du panneau (grille par catégorie, détail au survol, date de déblocage), pastille ✦,
  toast au déblocage (clic → ouvre l'onglet), file d'attente de toasts.
- Sauvegarde v4. Ajouter un succès = une ligne `_add(...)` avec sa condition.

Idées : succès de défis et de biomes quand ils existeront, récompenses cosmétiques (thèmes de barre).

### ✅ 1.2 Pièce dorée 🪙 (faite)
Toutes les 3–8 min (barre visible seulement), une pièce apparaît **12 s** sur une case occupée,
avec un anneau qui se vide. Au clic, tirage pondéré (réglages dans `content.py`) :
- **Frénésie** 40 % : revenus x7 pendant 30 s (compteur 🔥 sous l'argent, ne dure pas hors-ligne)
- **Jackpot** 35 % : 15 min de revenus d'un coup
- **Coup de main** 20 % : +5 niveaux gratuits au bâtiment sous la pièce
- **Étoile filante** 5 % : +10 % des étoiles en attente (au moins 1)
- Bonus d'étoiles 🍀 **Chance** : pièces 10 % plus fréquentes par niveau (max 10).
- Succès : Chercheur d'or, Orpailleur, Midas, Frénésie + secret « Distrait ».

À brancher plus tard : la pièce comme source de **Coffres de plans** (phase 2.4).

### 1.3 Notifications discrètes (désactivables)
Nouveau bâtiment abordable, renaissance qui double le gain précédent, case achetable.

---

## Phase 2 — Le puzzle de placement ⭐ priorité

L'idée qui plaît : **où** on pose un bâtiment doit compter autant que **quoi** on pose.
Aujourd'hui la meilleure stratégie est « 16 fois le même bâtiment » ; il faut la casser.

### ✅ 2.1 Bonus et malus de voisinage (fait)

Règles dans `content.py` (`SAME_TYPE`, `PAIR_RULES`, `AURAS`, `COPY_RULES`). Effet reçu par le bâtiment de gauche :

| Bâtiment | Voisin | Effet | Nom |
|---|---|---|---|
| Tous | même type | **+25 %** (sauf exceptions) | Synergie |
| Ferme ↔ Scierie | l'un l'autre | **+40 %** aux deux | Village |
| Ferme | Usine | **−30 %** | Pollution |
| Mine | Scierie | **+30 %** | Étais |
| Usine | Mine | **+75 %** | Industrie |
| Banque | Usine / Banque | **+50 %** / **−20 %** | Investissement / Concurrence |
| Laboratoire | Banque / Mine | **+40 %** / **−25 %** | Mécénat / Vibrations |
| Laboratoire | — | **+5 % à toute la barre** par labo | Recherche |
| Spatioport | Usine / Labo | **+50 %** / **+40 %** | Logistique / Recherche spatiale |
| Portail | voisins | copie **20 %** de leurs revenus | Écho |
| Forge stellaire | Spatioport / Portail / Forge | **+100 %** / **+40 %** / **−15 %** | Ravitaillement / Flux / Surchauffe |
| Trou noir | Forge / tous ses voisins | **+80 %** / leur inflige **−40 %** | Accrétion / Gravité |
| Nébuleuse | Forge / Nébuleuse | **+50 %** / **+50 %** | Pouponnière / Amas |
| Multivers | autre type / Multivers | **+30 %** / **−50 %** | Convergence / Paradoxe |

- Barre : trait **vert** (bonus), **rouge** (malus), **orange** (l'un gagne, l'autre perd), **▼** sur un bâtiment gêné.
- Infobulle : détail du voisinage, de la Recherche et de l'Écho.
- Menu Construire : gain réel en /s à cet endroit, « ▲ +40 % ici », « ⚠ gêne les autres ».
- 📖 Guide des voisins (poignée ⋮, menu Construire, clic droit sur un bâtiment).
- Fin de partie : 11 Forges collées = −49 % ; alterner Forge/Spatioport = +12 % par rapport à avant.

Idées pour la suite : portée 2 (relique « Pont »), règles modifiées par les biomes et les évolutions,
aperçu en direct de l'effet d'un déplacement.

### ✅ 2.2 Évolutions de bâtiments (faites)
Au niveau 50, un bâtiment peut **évoluer** 2 fois : 9 familles × 2 = **18 formes** (`EVOLUTIONS` dans `content.py`).
- Coût : 20 x la prochaine amélioration. Effet : revenu de base **x10**, niveau remis à 1,
  améliorations x2 plus chères par palier. Les évolutions repartent à zéro à chaque renaissance.
- La forme garde sa famille (succès, cartes et achats la comptent toujours comme une Ferme…)
  mais **ses règles de voisinage changent** : une règle propre à la forme passe avant celle de la
  famille, sinon elle hérite. Ex. Ranch : ne craint plus l'Usine (+10 % Fourrage) mais gêne la Banque
  (−20 % Odeurs) ; Usine robotisée : ne pollue plus ; Bourse : plus de Concurrence ; Sphère de Dyson :
  plus de Surchauffe ; Forage planétaire et Accélérateur : malus à tous leurs voisins ; Trésor royal :
  bonus à tous ses voisins ; Vortex/Nexus : copient 30/40 %.
- Barre : ★ par palier, contour violet quand l'évolution est payable, Ctrl+clic pour évoluer,
  entrée dans le menu clic droit, infobulle avec la prochaine forme.
- Guide : les formes découvertes s'affichent sous leur famille. 4 succès « Évolutions ». Sauvegarde v6.

Idées : évolutions des bâtiments cosmiques, cartes propres aux formes évoluées, évolutions gardées
par une relique.

### 2.3 Nouveaux bâtiments de fin de partie
Débloqués après X renaissances : Trou noir 🕳 (malus à ses deux voisins, énorme revenu),
Ruche cosmique (bonus qui s'étend à 2 cases), Usine à réalités, Bibliothèque infinie…

### ✅ 2.4 Coffres de plans 🎁 (faits — gacha léger, jamais d'argent réel)
Tout est dans `tycoon/cards.py`.
- **Sources** : 1 par succès (rétroactif : 1 par succès déjà débloqué), renaissance (1 + 1 par
  puissance de 10 d'étoiles), transcendance (5), pièce dorée (8 %), achat (10 min de revenus, x1.6
  à chaque achat dans la partie).
- **17 cartes** — Communes : boosts de Ferme/Scierie/Mine, hors-ligne, clic, Jackpot ·
  Rares : Filtre à particules, Entente, Radiateur, Amortisseurs (annulent un malus puis le
  retournent en bonus), Aimant (pièces +3–8 s) · Épiques : **Pont** (saute une case vide),
  Crédit agricole (Ferme ↔ Banque), Astrologue (+étoiles), Écho amplifié (Portail) ·
  Légendaires : **Pierre angulaire**, **Grand architecte** (tous les voisins du même type).
- **Raretés** : 60 / 30 / 9 / 1 %, épique ou mieux garanti tous les 20 coffres.
- **Niveaux** : 1, 2, 4, 8, 16 exemplaires → niveaux 1 à 5 ; au max, les doublons donnent des 🔹
  (5/15/50/200) qui fabriquent la carte choisie (20/60/200/800).
- **Équipement** : 3 emplacements, +1 par transcendance (5 max) ; gardées pour toujours.
- UI : onglet 🎴 (ouvrir 1 / tout, acheter, collection par rareté, détail, équiper, fabriquer),
  tuile 🎁 sur la barre quand il y a des coffres, toast spécial pour une légendaire,
  trait du Pont dessiné sur la case vide, guide et infobulles qui tiennent compte des cartes.
- 6 succès de cartes. Sauvegarde v5.

Idées : cartes liées aux bâtiments cosmiques, cartes « malus contre gros bonus », emplacement de carte
en relique, événement « coffre doré » rare.

---

## Phase 3 — Méta-progression

### ✅ 3.1 Biomes de renaissance (faits)
À chaque renaissance, on choisit le biome de la partie suivante parmi **3 tirés au hasard**
(+1 par niveau de la relique 🧭 **Cartographe**, max 2) ou la 🌿 **Plaine** (aucun effet), toujours proposée.
Le tirage est fait une seule fois par partie (rouvrir le panneau ne relance pas les dés).
- 🏜 **Désert** : Mines x2, Fermes et Scieries −50 %
- 🏝 **Archipel** : effets de voisinage x2, 10 cases max
- 🏙 **Métropole** : constructions et améliorations −30 %, aucun gain hors-ligne
- 🌲 **Forêt ancienne** : Scieries x3, paliers x2 5 niveaux plus tôt, Usines −30 %
- 🌋 **Volcan** : Mines, Usines et Forges x1.5, Pollution −60 % (« Cendres »)
- 🏖 **Côte d'or** : pièces dorées 2x plus fréquentes, Jackpots +50 %, revenus −10 %
- ❄ **Toundra** : +50 % d'étoiles à la renaissance, revenus −25 %
- 🌌 **Faille cosmique** (après 1 transcendance) : bâtiments cosmiques x3, autres −20 %
- Une transcendance repart en Plaine. Bordure de la barre à la couleur du biome, biome affiché dans
  l'onglet Renaissance, l'infobulle de l'argent, celle des bâtiments et le guide.
- 5 succès « Biomes ». Sauvegarde v7. Ajouter un biome = une entrée dans `BIOMES` (`content.py`).

### ✅ 3.2 Défis (faits)
Onglet ⚔ Défis. Lancer un défi relance la partie (renaissance si des étoiles sont prêtes) et on repart
**comme au premier jour** : étoiles, reliques, succès, cartes et bonus d'étoiles suspendus (rien n'est
perdu). Réussir = récompense définitive, les contraintes sautent et la partie continue. Abandonner,
renaître ou transcender arrête le défi sans récompense. Bordure rouge sur la barre pendant le défi.

| Défi | Contrainte | Objectif | Récompense |
|---|---|---|---|
| 🤏 Minimaliste | 5 cases max | 1B | +1 case de départ |
| 🌾 Monoculture | un seul type à la fois | 10M | voisins du même type +10 % |
| 🧘 Zen | ni clics ni pièces | 100B | +2 h de hors-ligne max |
| ⏱ Sprint | 15 min | 100M | Frénésie +50 % de durée |
| 🏭 Pollueur | 4 Usines collées à une Ferme | 1B | Pollution réduite de moitié |
| 🧱 Sans améliorations | tout reste niveau 1 | 100M | constructions −10 % |
| 🏚 Ermite | aucun effet de voisinage | 10B | effets de voisinage +10 % |
| 🥀 Disette | revenus ÷10 | 1M | revenus +25 % |

Calibrage : `python tools/simulate_challenges.py` (bot qui sait aussi remplacer un bâtiment).
3 succès « Défis ». Sauvegarde v9. Idées : défis hebdomadaires tirés au sort, défis cumulables.

### ✅ 3.3 Automatisation (faite — bonus d'étoiles)
- 👷 **Contremaître** (20 ⭐, x3 par niveau, max 5) : toutes les 5 s, améliore le bâtiment le moins
  cher, une fois par niveau.
- 📋 **Architecte** (50 ⭐) : mémorise la disposition à chaque renaissance/transcendance (sauf si la
  barre est vide) et la reconstruit de gauche à droite dès que c'est payable. Une case que le joueur
  a construite autrement, ou un bâtiment vendu, ne sont jamais refaits.
- 🧮 **Comptable** (100 ⭐) : renaît tout seul quand le gain atteint +100 / 200 / 500 % des étoiles déjà
  gagnées (10 au minimum), dans le dernier biome choisi à la main s'il est proposé, sinon en Plaine.
- Réglages : clic droit sur la poignée ⋮ → 🤖 Automatisation (activer/couper, seuil du Comptable).
  Infobulle de l'étoile : « 🤖 Au travail ». Gardés après transcendance avec l'Héritage.
- Les automates ne travaillent que jeu ouvert (pas hors-ligne). 5 succès. Sauvegarde v8.

### 3.4 Transcendance 🌌 → faite (voir phase 0.5)
Reste à brancher : voisinage à distance 2. (Fait depuis : 4ᵉ/5ᵉ choix de biome avec le Cartographe,
emplacements de cartes par transcendance.)

---

## Phase 4 — Confort et personnalisation

### ✅ 4.1 Animations et transitions (faites)
Moteur dans `tycoon/anim.py` (courbes ease-out/back, tweens nommés, testé), boucle d'images à
60 i/s quand ça bouge, 30 sinon. Option **✨ Animations** (menu de la poignée) pour tout couper.
- Barre : entrée en fondu depuis la barre des tâches ; tuiles qui rebondissent à la construction,
  à l'amélioration (même faite par le Contremaître ou l'Architecte) et à l'évolution (éclat blanc +
  onde violette) ; tremblement sur un refus ; survol progressif ; cascade d'apparition après une
  renaissance, une transcendance ou un défi ; nouvelle case qui « pousse ».
- Argent qui défile (en échelle log) au lieu de sauter ; barre de progression sous l'argent vers la
  prochaine étoile (ou l'objectif du défi) ; « +X » qui s'envolent (clic, Jackpot, pièces).
- Pièce dorée qui apparaît en rebondissant, flotte et tourne sur elle-même ; onde dorée au ramassage.
- Lueurs qui respirent (évolution payable, renaissance prête, coffres, transcendance).
- Fenêtres (panneau, guide, toasts, infobulles) : apparition glissée + fondu, disparition en fondu.
- Panneau : soulignement qui glisse d'un onglet à l'autre, fondu du contenu, survol des onglets,
  suspense à l'ouverture d'un coffre (plus long pour un épique/légendaire), éclat des boutons d'achat.

### ✅ 4.2 Confort (fait)
- Panneau **défilant à la molette** (défilement amorti + ascenseur fin) : il ne dépasse plus de l'écran.
- **Molette vers le haut sur une tuile = améliorer.**
- **Sauvegardes de secours** automatiques (renaissance, transcendance, défi, Comptable, toutes les
  heures ; 10 gardées dans `backups/`), **export/import** par le presse-papiers (texte `TT1:…`),
  ouverture du dossier — menu 💾 Sauvegardes de la poignée.

### ✅ 4.3 Progression et tutoriel (faits)
Tout n'est plus visible d'un coup : `tycoon/unlocks.py` dévoile les systèmes un par un, avec une
annonce « ✨ Nouveau » (une phrase d'explication, clic = ouvre l'onglet) et un ✦ sur l'onglet apparu.

| Déblocage | Condition |
|---|---|
| 🏆 Succès (comptés en silence avant) | 2K gagnés |
| 📖 Guide des voisins | 2 types de bâtiments posés |
| 🪙 Pièces dorées | 10K gagnés |
| 🎴 Coffres et cartes (les coffres gagnés avant t'attendent) | 1ʳᵉ renaissance |
| 🧭 Biomes, 💤 Sommeil, 🍀 Chance | 2ᵉ renaissance |
| ⚔ Défis, 👷 Contremaître | 3ᵉ renaissance |
| 📋 Architecte / 🧮 Comptable | 4ᵉ / 5ᵉ renaissance |
| 🦋 Évolutions | un bâtiment au niveau 50 |
| 🌌 Onglet Transcendance (aperçu) | 250K étoiles |

- Tutoriel en bulles (construire, améliorer, cliquer, Village, nouvelle case, 1ʳᵉ renaissance,
  boutique), qui flottent au-dessus de l'élément concerné ; ✕ pour en passer une, « Passer le tutoriel ».
- Vieilles sauvegardes : tout ce qui est déjà mérité se débloque au chargement (une annonce résumée).
- Les tests et simulateurs coupent la progression (`Game.PROGRESSIVE = False`). Sauvegarde v10.

Corrigé au passage : survoler une icône de succès changeait la hauteur du panneau, qui bougeait
sous la souris et faisait boucler le survol. Zones de description à hauteur fixe, panneau qui ne
rétrécit plus tant qu'il est ouvert, position horizontale figée à l'ouverture.

### ✅ 4.4 Lisibilité : hiérarchie et code couleur (faits)
Un seul système visuel partout, défini dans `tycoon/theme.py` (couleurs, polices, composants).

| Couleur | Sens |
|---|---|
| 🟡 or | argent (montants, prix abordables) |
| 🟢 vert | gain, bonus, ce qui aide |
| 🔴 rouge | malus, perte, refus, trop cher |
| ⭐ jaune étoile | étoiles, renaissance |
| 🟣 violet | évolutions, reliques, transcendance |
| 🟠 orange | coffres, cartes, chance (frénésie) |
| 🔵 bleu clair | information, nouveautés, effets sur toute la barre |
| 🩷 corail | défis |
| 🔷 bleu vif | bouton d'achat « neutre » |

- Même hiérarchie dans chaque fenêtre : titre > **chiffre clé en gros** > lignes « libellé gris /
  valeur colorée » > progression > touches (pastilles « Clic », « Maj+clic »…).
- Infobulles structurées (`RichTip`) : bâtiment (revenu et part de la production, modificateurs
  un par ligne, palier suivant en jauge, évolution, commandes), argent, étoile, pièce, case vide.
- Panneau refait (`tycoon/panel.py`) : cartes de chiffres clés en haut de chaque onglet, bouton
  principal, boutiques en lignes « nom + niveau / description / effet actuel en vert / prix »,
  statistiques repliables, défi en cours en bandeau, fiche de carte avec rareté et niveau.
- **Menu Construire en tableau** (`tycoon/picker.py`) : gain/s (vert, rouge s'il fait perdre),
  effets de voisinage en pastilles, prix en or ou en rouge, « ★ meilleur gain » ; mis à jour en
  direct, colonnes qui ne rétrécissent pas, fermeture au clic dehors / Échap / changement d'appli.
- Toasts « icône + titre coloré » avec une ligne d'explication en gris et un liseré de couleur.
- Compteur d'argent : montant (or) > revenu (vert) > jauge, sans chevauchement.
- Guide des voisins : intro courte, légende des traits de la barre en pastilles.

### 4.5 Reste à faire
Thèmes de la barre (débloqués par succès), onglet Stats avec graphique, mode compact,
sons optionnels, coins arrondis des fenêtres (couleur transparente).

---

## Ordre recommandé
1. ~~Phase 0~~ ✅
2. ~~Phase 0.5 : Transcendance~~ ✅
3. ~~Phase 2.1 : bonus/malus de voisinage~~ ✅ · ~~Phase 1.1 : succès~~ ✅
4. ~~Pièce dorée~~ ✅ · ~~Coffres de plans~~ ✅
5. ~~Évolutions~~ ✅ · ~~Biomes~~ ✅ · ~~Automatisation~~ ✅
6. ~~Défis~~ ✅ · ~~Animations et confort~~ ✅ · ~~Progression~~ ✅ · ~~Lisibilité~~ ✅ · thèmes, stats, mode compact

Après chaque étape : `python -m unittest discover tests` puis `python tools/simulate.py`
(1ʳᵉ renaissance < 10 min, partie complète entre 30 min et 2 h).
