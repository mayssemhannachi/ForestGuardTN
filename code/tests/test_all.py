"""
test_all.py - Tests unitaires simples pour valider les composants du projet
Compatible avec unittest standard : python -m unittest discover tests
"""
import unittest
import threading
import queue
import time
import os
import sys

# Ajouter la racine du code au sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from common.models import Incident, Camion, Station, Mesure
from common.config import CONFIG
from simulation.fire_model import (creer_grille, simuler_propagation,
                                  fusionner_resultats, calculer_probabilites,
                                  calculer_surface_touchee)
from server.dispatcher import Dispatcher
from server.detector import Detecteur
import asyncio
from clients.async_station_swarm import station_coroutine


class TestModels(unittest.TestCase):
    """Test des structures de donnees basiques."""

    def test_incident_priorite(self):
        """Tester que la comparaison d'incidents favorise la priorite la plus haute."""
        inc_faible = Incident("ST-01", [10, 10], priorite=2.5)
        inc_grave = Incident("ST-02", [20, 20], priorite=8.0)

        # Dans une PriorityQueue (min-heap), l'element avec priorité plus grande doit sortir avant
        pq = queue.PriorityQueue()
        pq.put(inc_faible)
        pq.put(inc_grave)

        premier = pq.get()
        self.assertEqual(premier.id, inc_grave.id)

    def test_camion_creation(self):
        """Tester les etats initiaux d'un camion."""
        camion = Camion("T-01-01", "BRG-01", [15, 20])
        self.assertEqual(camion.etat, "DISPONIBLE")
        self.assertIsNone(camion.incident_id)


class TestFireModel(unittest.TestCase):
    """Test du modele simplifie de propagation."""

    def test_creation_grille(self):
        taille = 20
        grille = creer_grille(taille, [10, 10])
        self.assertEqual(len(grille), taille)
        self.assertEqual(len(grille[0]), taille)
        self.assertEqual(grille[10][10], -1)  # La cellule est en feu

    def test_simulation_run(self):
        taille = 15
        grille = creer_grille(taille, [7, 7])
        # 3 etapes
        res = simuler_propagation(grille, taille, 3, 20, 180, 20, 0.5, seed=42)
        self.assertEqual(len(res), taille)
        # La cellule de depart a brule
        self.assertEqual(res[7][7], 1)

    def test_fusion_et_probabilites(self):
        taille = 5
        run1 = [[0]*5 for _ in range(5)]
        run2 = [[0]*5 for _ in range(5)]
        run1[2][2] = 1
        run2[2][2] = 1
        run2[2][3] = 1

        compteurs = fusionner_resultats([run1, run2], taille)
        self.assertEqual(compteurs[2][2], 2)
        self.assertEqual(compteurs[2][3], 1)

        probas = calculer_probabilites(compteurs, taille, nb_runs=2)
        self.assertEqual(probas[2][2], 1.0)
        self.assertEqual(probas[2][3], 0.5)

        surface = calculer_surface_touchee(probas, taille, seuil=0.5)
        self.assertEqual(surface, 2)


class TestDispatcherLock(unittest.TestCase):
    """Test de l'exclusion mutuelle avec threading.Lock sur l'affectation de camions."""

    def test_affectation_avec_lock(self):
        etat = {
            "lock": threading.Lock(),
            "camions": {
                "T-1": Camion("T-1", "B-1", [10, 10])
            }
        }
        dispatcher = Dispatcher(etat, use_lock=True)
        inc1 = Incident("ST-1", [12, 12], priorite=5)
        inc2 = Incident("ST-2", [14, 14], priorite=4)

        resultats = []

        def affecter(inc):
            c = dispatcher.affecter_camions(inc, 1)
            if c:
                resultats.append(c[0].id)

        t1 = threading.Thread(target=affecter, args=(inc1,))
        t2 = threading.Thread(target=affecter, args=(inc2,))
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # Un seul camion etait libre, donc exactement 1 seule affectation reussie !
        self.assertEqual(len(resultats), 1)
        self.assertEqual(resultats[0], "T-1")


class TestDetection(unittest.TestCase):
    """Test de la regle de detection a seuil."""

    def test_detection_deux_mesures_consecutives(self):
        etat = {
            "lock": threading.Lock(),
            "stations": {"ST-01": Station("ST-01", [5, 5])},
            "incidents_actifs": []
        }
        detecteur = Detecteur(etat)

        # Mesure 1 elevee
        m1 = {"temp": 55.0, "smoke": 0.8, "wind": [20, 0]}
        inc1 = detecteur.verifier_mesure("ST-01", m1)
        self.assertIsNone(inc1)  # Doit attendre la 2e mesure consecutive

        # Mesure 2 elevee
        m2 = {"temp": 56.0, "smoke": 0.9, "wind": [25, 0]}
        inc2 = detecteur.verifier_mesure("ST-01", m2)
        self.assertIsNotNone(inc2)  # Maintenant le feu est detecte !
        self.assertEqual(inc2.station_id, "ST-01")


class TestAsyncio(unittest.TestCase):
    """Test de l'approche asynchrone (asyncio - Chapitre 3)."""

    def test_coroutine_gestion_erreur_serveur_ferme(self):
        """Tester qu'une coroutine gere proprement le cas ou le serveur est indisponible."""
        # Port inaccessible
        async def run():
            await station_coroutine("ST-TEST-ASYNC", [0, 0], "127.0.0.1", 59999, duree=1)

        # La coroutine doit se terminer sans lever d'exception non interceptee
        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()

