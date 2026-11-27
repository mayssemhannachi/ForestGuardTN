"""
montecarlo.py - Simulation Monte Carlo en 3 modes :
  1. Sequentiel (un seul processus)
  2. Multi-processus local (multiprocessing)
  3. Threads (pour demontrer l'absence de gain a cause du GIL)

On utilise multiprocessing pour le calcul CPU-bound car le GIL empeche
les threads d'executer du calcul Python en parallele sur plusieurs coeurs.
"""
import time
import multiprocessing
import threading
from simulation.fire_model import (creer_grille, simuler_propagation,
                                     fusionner_resultats, calculer_probabilites)
from common.config import CONFIG


def executer_lot(args):
    """
    Executer un lot de runs Monte Carlo.
    Cette fonction est appelee par chaque worker (processus).

    args = (grille, taille, nb_etapes, vent_vitesse, vent_direction,
            humidite, p_base, seed_debut, nb_runs_lot)
    """
    (grille, taille, nb_etapes, vent_vitesse, vent_direction,
     humidite, p_base, seed_debut, nb_runs_lot) = args

    resultats = []
    for i in range(nb_runs_lot):
        seed = seed_debut + i
        resultat = simuler_propagation(
            grille, taille, nb_etapes,
            vent_vitesse, vent_direction, humidite, p_base, seed
        )
        resultats.append(resultat)

    # Fusionner les resultats de ce lot
    compteurs = fusionner_resultats(resultats, taille)
    return compteurs


def simulation_sequentielle(grille, taille, nb_runs, nb_etapes,
                             vent_vitesse, vent_direction, humidite, p_base):
    """
    Mode 1 : Tout faire dans un seul processus, sequentiellement.
    """
    print("[SEQUENTIEL] Debut de la simulation...")
    debut = time.time()

    args = (grille, taille, nb_etapes, vent_vitesse, vent_direction,
            humidite, p_base, 0, nb_runs)
    compteurs = executer_lot(args)

    duree = time.time() - debut
    print(f"[SEQUENTIEL] Termine en {duree:.2f} secondes")

    probas = calculer_probabilites(compteurs, taille, nb_runs)
    return probas, duree


def simulation_multiprocessus(grille, taille, nb_runs, nb_etapes,
                               vent_vitesse, vent_direction, humidite, p_base,
                               nb_workers=None):
    """
    Mode 2 : Repartir les runs sur plusieurs processus.
    On utilise multiprocessing.Pool pour le parallelisme.

    C'est ici que le GIL n'est plus un probleme : chaque processus
    a son propre interpreteur Python et utilise un coeur different.
    """
    if nb_workers is None:
        nb_workers = CONFIG["nb_workers"]

    print(f"[MULTIPROCESSUS] Debut avec {nb_workers} workers...")
    debut = time.time()

    # Decouper en lots
    batch_size = CONFIG["batch_size"]
    lots = []
    seed_courant = 0

    while seed_courant < nb_runs:
        nb_dans_lot = min(batch_size, nb_runs - seed_courant)
        args = (grille, taille, nb_etapes, vent_vitesse, vent_direction,
                humidite, p_base, seed_courant, nb_dans_lot)
        lots.append(args)
        seed_courant += nb_dans_lot

    print(f"[MULTIPROCESSUS] {len(lots)} lots crees")

    # Lancer les processus avec Pool
    # multiprocessing.Pool distribue les lots aux workers automatiquement
    with multiprocessing.Pool(processes=nb_workers) as pool:
        resultats = pool.map(executer_lot, lots)

    # Fusionner tous les resultats
    compteurs_final = fusionner_resultats(resultats, taille)

    duree = time.time() - debut
    print(f"[MULTIPROCESSUS] Termine en {duree:.2f} secondes")

    probas = calculer_probabilites(compteurs_final, taille, nb_runs)
    return probas, duree


def simulation_threads(grille, taille, nb_runs, nb_etapes,
                        vent_vitesse, vent_direction, humidite, p_base,
                        nb_threads=None):
    """
    Mode 3 : Meme chose mais avec des threads.
    Sert a DEMONTRER que les threads ne donnent PAS de gain
    pour le calcul CPU-bound a cause du GIL.
    """
    if nb_threads is None:
        nb_threads = CONFIG["nb_workers"]

    print(f"[THREADS] Debut avec {nb_threads} threads...")
    debut = time.time()

    # Decouper en lots
    batch_size = CONFIG["batch_size"]
    lots = []
    seed_courant = 0

    while seed_courant < nb_runs:
        nb_dans_lot = min(batch_size, nb_runs - seed_courant)
        args = (grille, taille, nb_etapes, vent_vitesse, vent_direction,
                humidite, p_base, seed_courant, nb_dans_lot)
        lots.append(args)
        seed_courant += nb_dans_lot

    # Stocker les resultats de chaque thread
    resultats = [None] * len(lots)

    def worker_thread(index, args):
        """Fonction executee par chaque thread."""
        resultats[index] = executer_lot(args)

    # Creer et lancer les threads
    threads = []
    for i, lot_args in enumerate(lots):
        t = threading.Thread(target=worker_thread, args=(i, lot_args))
        threads.append(t)
        t.start()

    # Attendre la fin de tous les threads avec join()
    for t in threads:
        t.join()

    # Fusionner
    compteurs_final = fusionner_resultats(
        [r for r in resultats if r is not None], taille
    )

    duree = time.time() - debut
    print(f"[THREADS] Termine en {duree:.2f} secondes (pas de gain a cause du GIL)")

    probas = calculer_probabilites(compteurs_final, taille, nb_runs)
    return probas, duree

