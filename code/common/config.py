"""
config.py - Chargement de la configuration depuis config.json
Chaque parametre est lu depuis le fichier JSON.
"""
import json
import os

# Trouver le chemin du fichier config.json (dans le dossier parent de common/)
_config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")

def charger_config():
    """Lire le fichier config.json et retourner un dictionnaire."""
    with open(_config_path, "r") as f:
        config = json.load(f)
    return config

# Charger la config une seule fois au demarrage
CONFIG = charger_config()

