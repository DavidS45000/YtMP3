"""Configuration des tests d'interface : Qt sans affichage."""

import os

# Lu par Qt à la création de l'application : fenêtres rendues hors écran, sans affichage.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
