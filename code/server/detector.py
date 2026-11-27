"""
detector.py - Detection des departs de feu
La detection se fait par regle a seuils configurables :
si la temperature ET la fumee depassent les seuils sur 2 mesures consecutives,
on cree un incident.
"""
import threading
import time
from common.config import CONFIG
from common.models import Incident


class Detecteur:
    """Detecte les departs de feu a partir des mesures des stations."""

    def __init__(self, etat_partage):
        # Reference vers l'etat partage du serveur
        self.etat = etat_partage
        # Seuils configurables
        self.seuil_temp = CONFIG["detection_temp_threshold"]
        self.seuil_fumee = CONFIG["detection_smoke_threshold"]
        self.nb_consecutif = CONFIG["detection_consecutive"]

    def verifier_mesure(self, station_id, mesure_dict):
        """
        Verifier si une mesure declenche la detection.
        On regarde les N dernieres mesures de la station.

        Retourne un Incident si feu detecte, sinon None.
        """
        # Recuperer la station dans l'etat partage
        with self.etat["lock"]:
            station = self.etat["stations"].get(station_id)
            if station is None:
                return None

            # Ajouter la mesure a l'historique
            station.historique_mesures.append(mesure_dict)
            # Garder seulement les N dernieres mesures
            if len(station.historique_mesures) > self.nb_consecutif:
                station.historique_mesures = station.historique_mesures[-self.nb_consecutif:]

            # Verifier si les N dernieres mesures depassent les seuils
            if len(station.historique_mesures) < self.nb_consecutif:
                return None  # pas assez de mesures

            toutes_au_dessus = True
            for m in station.historique_mesures[-self.nb_consecutif:]:
                if m["temp"] < self.seuil_temp or m["smoke"] < self.seuil_fumee:
                    toutes_au_dessus = False
                    break

            if not toutes_au_dessus:
                return None

            # Verifier qu'il n'y a pas deja un incident actif pour cette station
            for inc in self.etat["incidents_actifs"]:
                if inc.station_id == station_id and inc.statut != "RESOLU":
                    return None  # incident deja en cours

            # Calculer la priorite de l'incident
            # Plus le vent est fort et la fumee elevee, plus c'est grave
            derniere = mesure_dict
            priorite = (derniere["temp"] / 50.0 +
                       derniere["smoke"] * 2.0 +
                       derniere["wind"][0] / 30.0)
            priorite = round(priorite, 2)

            # Creer l'incident
            position = station.position
            incident = Incident(station_id, position, priorite)

            print(f"[DETECTEUR] FEU DETECTE a la station {station_id} !")
            print(f"[DETECTEUR] Incident {incident.id} - priorite {priorite}")

            # Ajouter aux incidents actifs
            self.etat["incidents_actifs"].append(incident)

            # Reinitialiser l'historique
            station.historique_mesures = []

            return incident

