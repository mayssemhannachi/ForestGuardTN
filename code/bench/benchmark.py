"""
benchmark.py - Comparaison des 3 modes de simulation
Mesure le temps d'execution et calcule le speedup.

Demos :
1. Threads vs Processus (preuve du GIL)
2. Sequentiel vs Multi-processus avec 1, 2, 4 workers
3. Courbe de speedup

Usage : python -m bench.benchmark
"""
import sys
import os
import time
import random

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from common.config import CONFIG
from simulation.fire_model import creer_grille, calculer_surface_touchee
from simulation.montecarlo import (simulation_sequentielle,
                                     simulation_multiprocessus,
                                     simulation_threads)


def benchmark_threads_vs_processus():
    """
    Demo 1 : Meme simulation avec threads puis avec processus.
    Les threads ne donnent PAS de gain car le GIL bloque le calcul
    parallele en Python. Les processus donnent un vrai gain.
    """
    print("=" * 60)
    print("  DEMO 1 : Threads vs Processus (preuve du GIL)")
    print("=" * 60)
    print()

    taille = CONFIG["grid_size"]
    nb_runs = CONFIG["monte_carlo_runs"]
    nb_etapes = CONFIG["simulation_steps"]
    p_base = CONFIG["fire_base_probability"]

    # Creer la grille avec un feu au centre
    random.seed(42)
    position_feu = [taille // 2, taille // 2]
    grille = creer_grille(taille, position_feu)

    vent_v = 25
    vent_d = 180
    humidite = 30

    # 1. Sequentiel (reference)
    _, temps_seq = simulation_sequentielle(
        grille, taille, nb_runs, nb_etapes, vent_v, vent_d, humidite, p_base
    )

    # 2. Avec 4 threads
    _, temps_threads = simulation_threads(
        grille, taille, nb_runs, nb_etapes, vent_v, vent_d, humidite, p_base,
        nb_threads=4
    )

    # 3. Avec 4 processus
    _, temps_proc = simulation_multiprocessus(
        grille, taille, nb_runs, nb_etapes, vent_v, vent_d, humidite, p_base,
        nb_workers=4
    )

    print()
    print("--- RESULTATS ---")
    print(f"Sequentiel    : {temps_seq:.2f}s")
    print(f"4 Threads     : {temps_threads:.2f}s  "
          f"(speedup = {temps_seq/temps_threads:.2f}x)")
    print(f"4 Processus   : {temps_proc:.2f}s  "
          f"(speedup = {temps_seq/temps_proc:.2f}x)")
    print()
    print("=> Les threads n'accelerent pas (GIL). "
          "Les processus utilisent les coeurs.")
    print()

    return temps_seq, temps_threads, temps_proc


def benchmark_speedup():
    """
    Demo 2 : Speedup avec 1, 2, 4 et 8 workers.
    S(p) = T(1) / T(p) et E(p) = S(p) / p
    """
    print("=" * 60)
    print("  DEMO 2 : Courbe de speedup")
    print("=" * 60)
    print()

    taille = CONFIG["grid_size"]
    nb_runs = CONFIG["monte_carlo_runs"]
    nb_etapes = CONFIG["simulation_steps"]
    p_base = CONFIG["fire_base_probability"]

    random.seed(42)
    position_feu = [taille // 2, taille // 2]
    grille = creer_grille(taille, position_feu)

    vent_v = 25
    vent_d = 180
    humidite = 30

    # Temps sequentiel (reference)
    _, temps_ref = simulation_sequentielle(
        grille, taille, nb_runs, nb_etapes, vent_v, vent_d, humidite, p_base
    )

    # Tester avec differents nombres de workers
    nb_workers_liste = [1, 2, 4]
    resultats = []

    for nb_w in nb_workers_liste:
        _, duree = simulation_multiprocessus(
            grille, taille, nb_runs, nb_etapes, vent_v, vent_d, humidite, p_base,
            nb_workers=nb_w
        )
        speedup = temps_ref / duree
        efficacite = speedup / nb_w
        resultats.append((nb_w, duree, speedup, efficacite))

    print()
    print("--- RESULTATS ---")
    print(f"{'Workers':>8} | {'Temps (s)':>10} | {'Speedup':>8} | {'Efficacite':>10}")
    print("-" * 45)
    print(f"{'1 (seq)':>8} | {temps_ref:>10.2f} | {'1.00':>8} | {'1.00':>10}")
    for nb_w, duree, sp, eff in resultats:
        print(f"{nb_w:>8} | {duree:>10.2f} | {sp:>8.2f} | {eff:>10.2f}")
    print()

    return resultats


def main():
    print()
    print("*" * 60)
    print("*  ForestGuard TN - Benchmarks de simulation")
    print("*  Systemes Paralleles et Distribues - ISAMM")
    print("*" * 60)
    print()

    # Demo 1 : GIL
    benchmark_threads_vs_processus()

    # Demo 2 : Speedup
    benchmark_speedup()

    print("Benchmarks termines !")


if __name__ == "__main__":
    main()

