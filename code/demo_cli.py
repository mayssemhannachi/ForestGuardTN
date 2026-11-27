"""
demo_cli.py - Menu interactif de démonstration pour la soutenance (FR-19)
Permet à l'étudiant d'exécuter facilement les différents scénarios :
  1. Comparaison Threads vs Multiprocessing (Impact du GIL)
  2. Démonstration de la Race Condition (Sans Lock vs Avec Lock)
  3. Lancer les tests unitaires
  4. Envoyer un faux départ de feu (test de détection et dispatch)
  5. Guide des questions de soutenance (rappel des slides du cours)

Usage : python demo_cli.py
"""
import sys
import os
import time
import subprocess

# S'assurer que le chemin est correct
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from common.config import CONFIG
from common.protocol import creer_socket_client, envoyer_message, recevoir_message


def afficher_banniere():
    print("=" * 65)
    print("      FORESTGUARD TN - PLATEFORME DE SURVEILLANCE DISTRIBUÉE")
    print("        Module : Systèmes Parallèles et Distribués (ISAMM)")
    print("=" * 65)


def afficher_menu():
    print("\n--- MENU DE DÉMONSTRATION ---")
    print("1. [DÉMO 1] Benchmark : Threads vs Multiprocessing (Preuve du GIL)")
    print("2. [DÉMO 2] Benchmark : Courbe de Speedup (1, 2, 4 cœurs)")
    print("3. [DÉMO 3] Race Condition sur les camions (Sans Lock vs Avec Lock)")
    print("4. [DÉMO 4] Déclencher un départ de feu manuel (envoi TCP au serveur)")
    print("5. [DÉMO 5] Essaim Asynchrone : 30 stations sur 1 seul thread (module asyncio)")
    print("6. [TESTS]  Lancer tous les tests unitaires (unittest)")
    print("7. [AIDE]   Fiche de révision pour la soutenance (Questions du prof)")
    print("0. Quitter")
    print("-" * 65)


def demo_asyncio():
    print("\n>>> Exécution de l'essaim asynchrone avec asyncio...")
    import asyncio
    from clients.async_station_swarm import async_main
    try:
        asyncio.run(async_main(nb_stations=30, duree=10))
    except Exception as e:
        print(f"[-] Erreur asyncio : {e}")


def demo_gil():
    print("\n>>> Exécution de la démonstration GIL (threads vs processus)...")
    from bench.benchmark import benchmark_threads_vs_processus
    benchmark_threads_vs_processus()


def demo_speedup():
    print("\n>>> Exécution de la courbe de speedup...")
    from bench.benchmark import benchmark_speedup
    benchmark_speedup()


def demo_race():
    print("\n>>> Exécution de la démonstration Race Condition...")
    from bench.race_demo import demo_sans_lock, demo_avec_lock
    demo_sans_lock()
    time.sleep(1)
    demo_avec_lock()


def declencher_feu_manuel():
    print("\n>>> Envoi de mesures anormales pour simuler un feu...")
    host = CONFIG["server_host"]
    port = CONFIG["server_port"]

    try:
        sock = creer_socket_client(host, port)
    except ConnectionRefusedError:
        print(f"[-] Erreur : Impossible de joindre le serveur sur {host}:{port}.")
        print("    Veuillez d'abord démarrer le serveur avec : python -m server.main")
        return

    # S'enregistrer comme station ST-TEST
    envoyer_message(sock, {
        "type": "HELLO",
        "role": "station",
        "id": "ST-TEST",
        "pos": [25, 25]
    })
    recevoir_message(sock)

    print("[+] Connexion établie. Envoi de 2 mesures successives avec temp=65°C et fumée=0.85...")
    for i in (1, 2):
        mesure = {
            "type": "READING",
            "station": "ST-TEST",
            "ts": time.time(),
            "pos": [25, 25],
            "temp": 65.0,
            "hum": 15.0,
            "wind": [35.0, 180],
            "smoke": 0.85
        }
        envoyer_message(sock, mesure)
        print(f"    - Mesure {i}/2 envoyée")
        time.sleep(0.5)

    print("[+] Mesures envoyées ! Regardez la console du serveur et le dashboard web.")
    sock.close()


def executer_tests():
    print("\n>>> Exécution des tests unitaires...")
    subprocess.run([sys.executable, "-m", "unittest", "discover", "tests"])


def afficher_aide_soutenance():
    print("\n" + "=" * 65)
    print("   POINTS CLÉS DU COURS À RETENIR (Dr. Mounira EBDELLI)")
    print("=" * 65)
    print("""
1. Pourquoi des PROCESSUS pour la simulation ?
   -> Calcul CPU-bound (calculs intensifs de probabilité).
   -> GIL (Global Interpreter Lock) en Python : un seul thread exécute du bytecode
      Python à la fois. Les threads ne parallélisent donc pas le calcul CPU.
   -> Multiprocessing crée plusieurs interpréteurs indépendants sur plusieurs cœurs.

2. Pourquoi des THREADS pour le serveur et les clients ?
   -> Tâches I/O-bound (attente réseau socket, écriture disque SQLite).
   -> Le GIL est automatiquement relâché pendant les opérations d'attente I/O.
   -> Les threads sont légers et partagent la mémoire de l'état du serveur.

3. À quoi sert threading.Lock ?
   -> Assure l'exclusion mutuelle (section critique) lors de la réservation
      des camions (vérifier la disponibilité PUIS réserver doit être atomique).
   -> Sans Lock : risque de race condition (le même camion est attribué à 2 feux).

4. Pourquoi une Queue pour SQLite (DBWriter) ?
   -> SQLite n'aime pas les écritures simultanées par plusieurs threads.
   -> Pattern Producteur/Consommateur : les threads déposent dans la file,
      un unique thread consommateur écrit en base.
5. Pourquoi ASYNCIO (clients/async_station_swarm.py) ?
   -> Chapitre 3 du cours : programmation asynchrone par coroutines.
   -> Contrairement aux threads OS qui ont chacun leur pile mémoire et subissent
      les changements de contexte, asyncio fait tourner des centaines de stations
      sur UN SEUL thread grâce à l'Event Loop et la concurrence coopérative (await).
""")


def main():
    afficher_banniere()
    while True:
        afficher_menu()
        choix = input("Votre choix [0-7] : ").strip()
        if choix == "1":
            demo_gil()
        elif choix == "2":
            demo_speedup()
        elif choix == "3":
            demo_race()
        elif choix == "4":
            declencher_feu_manuel()
        elif choix == "5":
            demo_asyncio()
        elif choix == "6":
            executer_tests()
        elif choix == "7":
            afficher_aide_soutenance()
        elif choix == "0":
            print("\nAu revoir et bonne chance pour la présentation !")
            break
        else:
            print("Choix invalide. Réessayez.")


if __name__ == "__main__":
    main()

