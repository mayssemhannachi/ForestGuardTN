"""
station.py - Script d'une station capteur
Chaque station envoie periodiquement des mesures et des heartbeats
au serveur via TCP.

Usage : python -m clients.station [station_id] [pos_x] [pos_y]
"""
import sys
import time
import random
import threading
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from common.protocol import creer_socket_client, envoyer_message, recevoir_message
from common.config import CONFIG


def envoyer_heartbeats(sock, station_id, stop_event):
    """Thread qui envoie des heartbeats periodiquement."""
    intervalle = CONFIG["heartbeat_interval"]

    while not stop_event.is_set():
        try:
            envoyer_message(sock, {
                "type": "HEARTBEAT",
                "id": station_id,
                "ts": time.time()
            })
        except (BrokenPipeError, OSError):
            break
        time.sleep(intervalle)


def generer_mesure_normale(station_id, position):
    """Generer une mesure normale (pas de feu)."""
    return {
        "type": "READING",
        "station": station_id,
        "ts": time.time(),
        "pos": position,
        "temp": round(random.uniform(20, 35), 1),  # temperature normale
        "hum": round(random.uniform(30, 70), 1),    # humidite normale
        "wind": [round(random.uniform(0, 20), 1),    # vent faible
                 random.randint(0, 359)],
        "smoke": round(random.uniform(0, 0.3), 2)   # peu de fumee
    }


def generer_mesure_feu(station_id, position):
    """Generer une mesure indiquant un feu (temperature et fumee elevees)."""
    return {
        "type": "READING",
        "station": station_id,
        "ts": time.time(),
        "pos": position,
        "temp": round(random.uniform(50, 70), 1),    # temperature tres elevee !
        "hum": round(random.uniform(10, 25), 1),      # humidite basse
        "wind": [round(random.uniform(20, 50), 1),    # vent fort
                 random.randint(0, 359)],
        "smoke": round(random.uniform(0.7, 1.0), 2)   # beaucoup de fumee !
    }


def main():
    # Parametres par defaut
    station_id = f"ST-{random.randint(1, 99):02d}"
    pos_x = random.randint(0, CONFIG["grid_size"] - 1)
    pos_y = random.randint(0, CONFIG["grid_size"] - 1)

    # Arguments en ligne de commande
    if len(sys.argv) >= 2:
        station_id = sys.argv[1]
    if len(sys.argv) >= 4:
        pos_x = int(sys.argv[2])
        pos_y = int(sys.argv[3])

    position = [pos_x, pos_y]
    host = CONFIG["server_host"]
    port = CONFIG["server_port"]

    print(f"[{station_id}] Station capteur a la position {position}")
    print(f"[{station_id}] Connexion au serveur {host}:{port}...")

    try:
        sock = creer_socket_client(host, port)
    except ConnectionRefusedError:
        print(f"[{station_id}] Impossible de se connecter au serveur")
        return

    # Envoyer HELLO
    envoyer_message(sock, {
        "type": "HELLO",
        "role": "station",
        "id": station_id,
        "pos": position
    })

    # Attendre le ACK
    ack = recevoir_message(sock)
    if ack:
        print(f"[{station_id}] Connecte au serveur")

    # Lancer le thread heartbeat
    stop_event = threading.Event()
    t_heartbeat = threading.Thread(target=envoyer_heartbeats,
                                    args=(sock, station_id, stop_event),
                                    daemon=True)
    t_heartbeat.start()

    # Boucle d'envoi de mesures
    print(f"[{station_id}] Envoi de mesures... (Ctrl+C pour arreter)")
    compteur = 0

    try:
        while True:
            compteur += 1

            # Generer une mesure (10% de chances de feu apres 5 mesures)
            if compteur > 5 and random.random() < 0.10:
                mesure = generer_mesure_feu(station_id, position)
                print(f"[{station_id}] ALERTE - temp={mesure['temp']}°C "
                      f"fumee={mesure['smoke']}")
            else:
                mesure = generer_mesure_normale(station_id, position)
                print(f"[{station_id}] Mesure #{compteur} - temp={mesure['temp']}°C "
                      f"fumee={mesure['smoke']}")

            envoyer_message(sock, mesure)
            time.sleep(2)  # une mesure toutes les 2 secondes

    except KeyboardInterrupt:
        print(f"\n[{station_id}] Arret...")
    except (BrokenPipeError, OSError):
        print(f"[{station_id}] Connexion perdue")

    stop_event.set()
    sock.close()
    print(f"[{station_id}] Termine")


if __name__ == "__main__":
    main()

