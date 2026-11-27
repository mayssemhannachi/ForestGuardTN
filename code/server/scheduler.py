"""
scheduler.py - Planificateur de simulation
Retire les incidents de la file prioritaire et lance les simulations.
Le Semaphore limite le nombre de simulations simultanees.
"""
import threading
import queue
import time
import random
from common.config import CONFIG
from common.protocol import envoyer_message
from simulation.fire_model import creer_grille, calculer_surface_touchee
from simulation.montecarlo import (simulation_sequentielle,
                                     simulation_multiprocessus)


class Planificateur:
    """Planifie et lance les simulations pour les incidents detectes."""

    def __init__(self, etat_partage, dispatcher, db_writer=None):
        self.etat = etat_partage
        self.dispatcher = dispatcher
        self.db_writer = db_writer
        # File prioritaire des incidents (thread-safe)
        self.file_incidents = queue.PriorityQueue()
        # Semaphore : limiter les simulations simultanees
        self.semaphore = threading.Semaphore(CONFIG["max_simulations"])
        self.stop_event = threading.Event()
        self.thread = None

    def ajouter_incident(self, incident):
        """Ajouter un incident dans la file prioritaire."""
        self.file_incidents.put(incident)
        print(f"[PLANIF] Incident {incident.id} ajoute a la file "
              f"(priorite: {incident.priorite})")

    def demarrer(self):
        """Demarrer le thread planificateur."""
        self.thread = threading.Thread(target=self._boucle_planification,
                                        name="Planificateur", daemon=True)
        self.thread.start()
        print("[PLANIF] Planificateur demarre")

    def _boucle_planification(self):
        """
        Boucle principale : retirer les incidents de la file et
        lancer les simulations dans des threads separes.
        """
        while not self.stop_event.is_set():
            try:
                # Attendre un incident dans la file (timeout 1s)
                incident = self.file_incidents.get(timeout=1.0)
            except queue.Empty:
                continue

            # Lancer la simulation dans un thread separe
            # Le Semaphore limite le nombre de simulations en parallele
            t = threading.Thread(target=self._traiter_incident,
                                args=(incident,), daemon=True)
            t.start()

    def _traiter_incident(self, incident):
        """Traiter un incident : simulation + affectation des camions."""
        # Acquerir le semaphore (attendre si trop de simulations en cours)
        self.semaphore.acquire()
        try:
            print(f"[PLANIF] Traitement de l'incident {incident.id}...")
            incident.statut = "EN_COURS"

            if self.db_writer:
                self.db_writer.enregistrer_incident(incident)

            # Creer la grille avec le feu au point de detection
            taille = CONFIG["grid_size"]
            random.seed(42)  # reproductibilite
            grille = creer_grille(taille, incident.position)

            # Lancer la simulation Monte Carlo en mode multiprocessus
            nb_runs = CONFIG["monte_carlo_runs"]
            nb_etapes = CONFIG["simulation_steps"]
            p_base = CONFIG["fire_base_probability"]

            # Parametres du vent (depuis la derniere mesure de la station)
            vent_vitesse = 25
            vent_direction = 180
            humidite = 30

            # Recuperer les vraies valeurs si dispo
            with self.etat["lock"]:
                station = self.etat["stations"].get(incident.station_id)
                if station and station.derniere_mesure:
                    m = station.derniere_mesure
                    vent_vitesse = m.get("wind", [25, 180])[0]
                    vent_direction = m.get("wind", [25, 180])[1]
                    humidite = m.get("hum", 30)

            # Simulation multiprocessus (utilise plusieurs coeurs)
            probas, duree = simulation_multiprocessus(
                grille, taille, nb_runs, nb_etapes,
                vent_vitesse, vent_direction, humidite, p_base
            )

            # Stocker les resultats
            with self.etat["lock"]:
                self.etat["derniere_simulation"] = {
                    "incident_id": incident.id,
                    "probas": probas,
                    "duree": duree,
                    "taille": taille
                }

            # Calculer la surface touchee
            seuil = CONFIG["propagation_threshold"]
            surface = calculer_surface_touchee(probas, taille, seuil)
            print(f"[PLANIF] Surface a risque : {surface} cellules")

            # Determiner le nombre de camions necessaires
            # Regle simple : 1 camion pour 100 cellules a risque, minimum 1
            nb_camions = max(1, surface // 100)
            nb_camions = min(nb_camions, 6)  # maximum 6 camions
            print(f"[PLANIF] {nb_camions} camion(s) requis")

            # Affecter les camions via le dispatcher
            camions = self.dispatcher.affecter_camions(incident, nb_camions)
            incident.camions_affectes = [c.id for c in camions]

            if camions:
                print(f"[PLANIF] {len(camions)} camion(s) affecte(s) a {incident.id}")
                # Envoyer les ordres aux brigades (via l'etat partage et socket TCP)
                with self.etat["lock"]:
                    for camion in camions:
                        ordre = {
                            "type": "DISPATCH_ORDER",
                            "incident_id": incident.id,
                            "camion_id": camion.id,
                            "position_cible": incident.position
                        }
                        self.etat["ordres_en_attente"].append(ordre)
                        # Envoyer l'ordre directement a la socket de la brigade
                        sock_brigade = self.etat["connexions_brigades"].get(camion.brigade_id)
                        if sock_brigade:
                            try:
                                envoyer_message(sock_brigade, ordre)
                                print(f"[PLANIF] Ordre envoye a la brigade {camion.brigade_id} pour camion {camion.id}")
                            except Exception as e:
                                print(f"[PLANIF] Erreur d'envoi TCP a {camion.brigade_id}: {e}")
                        else:
                            print(f"[PLANIF] Brigade {camion.brigade_id} non connectee en direct")
            else:
                print(f"[PLANIF] Aucun camion disponible pour {incident.id} !")

            if self.db_writer:
                self.db_writer.enregistrer_incident(incident)

        except Exception as e:
            print(f"[PLANIF] Erreur lors du traitement : {e}")
        finally:
            self.semaphore.release()

    def arreter(self):
        """Arreter le planificateur."""
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=5)

