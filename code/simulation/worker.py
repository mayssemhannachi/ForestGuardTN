"""
worker.py - Worker distant de simulation Monte Carlo
Ce script se connecte au serveur par TCP, recoit des taches (lots de runs)
et renvoie les resultats.

Usage : python -m simulation.worker [host] [port]
"""
import sys
import time
import os
import json
from common.protocol import creer_socket_client, envoyer_message, recevoir_message
from common.config import CONFIG
from simulation.fire_model import simuler_propagation, fusionner_resultats


def main():
    host = CONFIG["server_host"]
    port = CONFIG["server_port"]

    # Arguments optionnels en ligne de commande
    if len(sys.argv) >= 3:
        host = sys.argv[1]
        port = int(sys.argv[2])

    worker_id = f"WORKER-{os.getpid()}"
    print(f"[{worker_id}] Connexion au serveur {host}:{port}...")

    try:
        sock = creer_socket_client(host, port)
    except ConnectionRefusedError:
        print(f"[{worker_id}] Impossible de se connecter au serveur")
        return

    # Envoyer HELLO pour s'identifier
    envoyer_message(sock, {
        "type": "HELLO",
        "role": "worker",
        "id": worker_id
    })

    print(f"[{worker_id}] Connecte. En attente de taches...")

    while True:
        # Recevoir une tache du serveur
        msg = recevoir_message(sock)
        if msg is None:
            print(f"[{worker_id}] Connexion fermee par le serveur")
            break

        if msg["type"] == "SIM_TASK":
            task_id = msg["task_id"]
            print(f"[{worker_id}] Tache recue : {task_id}")

            # Extraire les parametres de la tache
            grille = msg["grille"]
            taille = msg["taille"]
            nb_etapes = msg["nb_etapes"]
            vent_vitesse = msg["vent_vitesse"]
            vent_direction = msg["vent_direction"]
            humidite = msg["humidite"]
            p_base = msg["p_base"]
            seed_debut = msg["seed_debut"]
            nb_runs = msg["nb_runs"]

            # Executer les runs de simulation
            debut = time.time()
            resultats = []
            for i in range(nb_runs):
                seed = seed_debut + i
                resultat = simuler_propagation(
                    grille, taille, nb_etapes,
                    vent_vitesse, vent_direction, humidite, p_base, seed
                )
                resultats.append(resultat)

            compteurs = fusionner_resultats(resultats, taille)
            duree = time.time() - debut

            print(f"[{worker_id}] Tache {task_id} terminee en {duree:.2f}s")

            # Envoyer le resultat au serveur
            envoyer_message(sock, {
                "type": "SIM_RESULT",
                "task_id": task_id,
                "worker_id": worker_id,
                "compteurs": compteurs,
                "duree": duree
            })

        elif msg["type"] == "SHUTDOWN":
            print(f"[{worker_id}] Arret demande par le serveur")
            break

    sock.close()
    print(f"[{worker_id}] Termine")


if __name__ == "__main__":
    main()

