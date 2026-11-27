"""
main.py - Point d'entree du serveur de commandement ForestGuard TN
Lance tous les threads du serveur :
  - Listener TCP (accepte les connexions)
  - Moniteur de heartbeat
  - Detecteur de feux
  - Planificateur de simulations
  - Dispatcher de camions
  - Ecrivain SQLite
  - Dashboard web

Usage : python -m server.main
"""
import threading
import time
import sys
import os

# Ajouter le dossier parent au path pour les imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from common.config import CONFIG
from common.models import Camion
from server.db_writer import DBWriter
from server.detector import Detecteur
from server.dispatcher import Dispatcher
from server.scheduler import Planificateur
from server.listener import Listener
from server.heartbeat import MoniteurHeartbeat
from server.web import DashboardWeb


def creer_etat_partage():
    """
    Creer l'etat partage du serveur.
    Toutes les donnees partagees entre les threads sont ici.
    Le Lock protege l'acces concurrent a cet etat.
    """
    etat = {
        # === Synchronisation ===
        "lock": threading.Lock(),           # Section critique

        # === Donnees ===
        "stations": {},                     # {station_id: Station}
        "camions": {},                      # {camion_id: Camion}
        "incidents_actifs": [],             # Liste des incidents en cours
        "ordres_en_attente": [],            # Ordres a envoyer aux brigades

        # === Connexions TCP ===
        "connexions_stations": {},          # {station_id: socket}
        "connexions_brigades": {},          # {brigade_id: socket}
        "connexions_workers": {},           # {worker_id: socket}

        # === Resultats ===
        "derniere_simulation": None,        # Derniers resultats de simulation
        "performances": {},                 # Metriques de performance
        "journal": [],                      # Journal d'evenements
    }
    return etat


def initialiser_camions(etat):
    """Creer les camions de toutes les brigades."""
    nb_brigades = CONFIG["nb_brigades"]
    trucks_par_brigade = CONFIG["trucks_per_brigade"]

    for b in range(1, nb_brigades + 1):
        brigade_id = f"BRG-{b:02d}"
        for t in range(1, trucks_par_brigade + 1):
            camion_id = f"T-{b:02d}-{t:02d}"
            # Position aleatoire sur la grille
            import random
            pos = [random.randint(0, CONFIG["grid_size"] - 1),
                   random.randint(0, CONFIG["grid_size"] - 1)]
            camion = Camion(camion_id, brigade_id, pos)
            etat["camions"][camion_id] = camion

    nb_total = len(etat["camions"])
    print(f"[SERVEUR] {nb_total} camions initialises dans {nb_brigades} brigades")


def main():
    print("=" * 60)
    print("   ForestGuard TN - Serveur de Commandement")
    print("   Systemes Paralleles et Distribues - ISAMM")
    print("=" * 60)
    print()

    # 1. Creer l'etat partage
    etat = creer_etat_partage()

    # 2. Initialiser les camions
    initialiser_camions(etat)

    # 3. Creer les composants
    db_writer = DBWriter()
    detecteur = Detecteur(etat)
    dispatcher = Dispatcher(etat, use_lock=True)
    planificateur = Planificateur(etat, dispatcher, db_writer)
    listener = Listener(etat, detecteur, planificateur, db_writer)
    moniteur_hb = MoniteurHeartbeat(etat, db_writer)
    dashboard = DashboardWeb(etat)

    # 4. Demarrer tous les composants
    db_writer.demarrer()
    planificateur.demarrer()
    listener.demarrer()
    moniteur_hb.demarrer()
    dashboard.demarrer()

    print()
    print("[SERVEUR] Tous les composants sont demarres !")
    print("[SERVEUR] Appuyez sur Ctrl+C pour arreter")
    print()

    # 5. Boucle principale - attendre Ctrl+C
    try:
        while True:
            time.sleep(1)

            # Afficher periodiquement l'etat
            with etat["lock"]:
                nb_stations = len(etat["stations"])
                nb_en_ligne = sum(1 for s in etat["stations"].values()
                                  if s.statut == "EN_LIGNE")
                nb_incidents = len(etat["incidents_actifs"])
                nb_camions_dispo = sum(1 for c in etat["camions"].values()
                                       if c.etat == "DISPONIBLE")

            # Afficher toutes les 10 secondes
            if int(time.time()) % 10 == 0:
                print(f"[SERVEUR] Stations: {nb_en_ligne}/{nb_stations} | "
                      f"Incidents: {nb_incidents} | "
                      f"Camions dispo: {nb_camions_dispo}")

    except KeyboardInterrupt:
        print("\n[SERVEUR] Arret en cours...")

    # 6. Arreter proprement tous les composants
    listener.arreter()
    moniteur_hb.arreter()
    planificateur.arreter()
    db_writer.arreter()

    print("[SERVEUR] Arrete proprement. Au revoir !")


if __name__ == "__main__":
    main()

