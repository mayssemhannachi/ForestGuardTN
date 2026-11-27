"""
brigade.py - Script d'une brigade de pompiers
Chaque brigade se connecte au serveur et recoit les ordres de dispatch.
Elle gere l'etat de ses camions.

Usage : python -m clients.brigade [brigade_id]
"""
import sys
import time
import threading
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from common.protocol import creer_socket_client, envoyer_message, recevoir_message
from common.config import CONFIG


def main():
    # Parametres par defaut
    brigade_id = "BRG-01"
    if len(sys.argv) >= 2:
        brigade_id = sys.argv[1]

    host = CONFIG["server_host"]
    port = CONFIG["server_port"]

    print(f"[{brigade_id}] Brigade de pompiers")
    print(f"[{brigade_id}] Connexion au serveur {host}:{port}...")

    try:
        sock = creer_socket_client(host, port)
    except ConnectionRefusedError:
        print(f"[{brigade_id}] Impossible de se connecter au serveur")
        return

    # Envoyer HELLO
    envoyer_message(sock, {
        "type": "HELLO",
        "role": "brigade",
        "id": brigade_id
    })

    # Attendre le ACK
    ack = recevoir_message(sock)
    if ack:
        print(f"[{brigade_id}] Connecte au serveur")

    # Etat local des camions de cette brigade
    camions_locaux = {}

    print(f"[{brigade_id}] En attente d'ordres... (Ctrl+C pour arreter)")

    try:
        while True:
            # Recevoir un message du serveur
            msg = recevoir_message(sock)
            if msg is None:
                print(f"[{brigade_id}] Connexion fermee")
                break

            if msg["type"] == "DISPATCH_ORDER":
                camion_id = msg["camion_id"]
                incident_id = msg["incident_id"]
                position = msg["position_cible"]

                print(f"[{brigade_id}] ORDRE RECU : Camion {camion_id} -> "
                      f"Incident {incident_id} a la position {position}")

                # Mettre a jour l'etat du camion
                camions_locaux[camion_id] = "EN_ROUTE"

                # Informer le serveur
                envoyer_message(sock, {
                    "type": "TRUCK_STATUS",
                    "camion_id": camion_id,
                    "etat": "EN_ROUTE",
                    "incident_id": incident_id
                })

                # Simuler l'arrivee sur place apres un delai (dans un thread)
                def simuler_arrivee(c_id, i_id, delai=5):
                    time.sleep(delai)
                    camions_locaux[c_id] = "SUR_PLACE"
                    print(f"[{brigade_id}] Camion {c_id} arrive sur place !")
                    try:
                        envoyer_message(sock, {
                            "type": "TRUCK_STATUS",
                            "camion_id": c_id,
                            "etat": "SUR_PLACE",
                            "incident_id": i_id
                        })
                    except (BrokenPipeError, OSError):
                        pass

                t = threading.Thread(target=simuler_arrivee,
                                      args=(camion_id, incident_id),
                                      daemon=True)
                t.start()

            elif msg["type"] == "SHUTDOWN":
                print(f"[{brigade_id}] Arret demande")
                break

    except KeyboardInterrupt:
        print(f"\n[{brigade_id}] Arret...")
    except (BrokenPipeError, OSError):
        print(f"[{brigade_id}] Connexion perdue")

    sock.close()
    print(f"[{brigade_id}] Termine")


if __name__ == "__main__":
    main()

