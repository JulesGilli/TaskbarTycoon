#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Taskbar Tycoon — un mini idle game qui vit sur la barre des tâches Windows.
Double-clique sur ce fichier pour jouer.

  Case vide, clic gauche        : construire un bâtiment
  Bâtiment, clic gauche         : améliorer (Maj+clic : au maximum)
  Bâtiment, clic droit          : options (améliorer max, déplacer, vendre)
  Clic sur l'argent             : petit bonus manuel
  Poignée ⋮ à gauche            : glisser pour déplacer, clic droit pour le menu
  ⭐                            : renaissance + boutique d'étoiles

Sauvegarde : %USERPROFILE%\\.taskbar_tycoon\\save.json
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tycoon.ui import main  # noqa: E402

if __name__ == "__main__":
    main()
