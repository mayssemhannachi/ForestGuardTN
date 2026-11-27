"""
station_swarm.py - Lance plusieurs stations en meme temps
Utile pour le test de charge (50 stations simultanees).

Usage : python -m clients.station_swarm [nb_stations]
"""
import sys
import threading
import random
import time
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from common.protocol import creer_socket_client, envoyer_message, recevoir_message
from common.config import CONFIG


def station_worker(station_id, position, host, port, duree=30):
    """Fonction executee par chaque thread-station."""
    try:
        sock = creer_socket_client(host, port)
    except ConnectionRefusedError:
        print(f"[{station_id}] Connexion refusee")
        return

    # HELLO
    envoyer_message(sock, {
        "type": "HELLO",
        "role": "station",
        "id": station_id,
        "pos": position
    })

    ack = recevoir_message(sock)
    if ack is None:
        print(f"[{station_id}] Connexion refusee par le serveur (limite atteinte)")
        sock.close()
        return

    print(f"[{station_id}] Connecte")

    debut = time.time()
    compteur = 0

    while time.time() - debut < duree:
        compteur += 1
        # Mesure normale
        mesure = {
            "type": "READING",
            "station": station_id,
            "ts": time.time(),
            "pos": position,
            "temp": round(random.uniform(20, 35), 1),
            "hum": round(random.uniform(30, 70), 1),
            "wind": [round(random.uniform(0, 20), 1), random.randint(0, 359)],
            "smoke": round(random.uniform(0, 0.3), 2)
        }
        try:
            envoyer_message(sock, mesure)

            # Heartbeat
            envoyer_message(sock, {
                "type": "HEARTBEAT",
                "id": station_id,
                "ts": time.time()
            })
        except (BrokenPipeError, OSError):
            break

        time.sleep(1)

    sock.close()
    print(f"[{station_id}] Termine ({compteur} mesures en {duree}s)")


def main():
    nb_stations = CONFIG["nb_stations"]
    if len(sys.argv) >= 2:
        nb_stations = int(sys.argv[1])

    host = CONFIG["server_host"]
    port = CONFIG["server_port"]
    taille_grille = CONFIG["grid_size"]

    print(f"[SWARM] Lancement de {nb_stations} stations...")

    threads = []
    for i in range(1, nb_stations + 1):
        station_id = f"ST-{i:02d}"
        position = [random.randint(0, taille_grille - 1),
                    random.randint(0, taille_grille - 1)]

        t = threading.Thread(target=station_worker,
                              args=(station_id, position, host, port, 30))
        threads.append(t)
        t.start()
        time.sleep(0.05)  # petit delai pour ne pas surcharger

    print(f"[SWARM] {nb_stations} stations lancees !")

    # Attendre la fin de toutes les stations
    for t in threads:
        t.join()

    print(f"[SWARM] Toutes les stations sont terminees")


if __name__ == "__main__":
    main()

