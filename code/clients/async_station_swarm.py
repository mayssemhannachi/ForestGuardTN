"""
async_station_swarm.py - Essaim de stations capteurs avec programmation asynchrone (asyncio)
Chapitre 3 du cours : Programmation asynchrone en Python (module asyncio).

Contrairement a station_swarm.py qui utilise 50 vrais threads OS (threading.Thread),
ce script execute 50 (ou 100+) stations virtuelles concurrentes sur un SEUL thread
grace aux coroutines (async def / await) et a la boucle d'evenements (Event Loop).

Avantages pedagogiques :
  1. Concurrence cooperative : pas de bascule de contexte couteuse par l'OS.
  2. Empreinte memoire minime : une coroutine ne cree pas de pile d'execution OS (stack).
  3. asyncio.gather() orchestre toutes les coroutines en simultane.

Usage : python -m clients.async_station_swarm [nb_stations] [duree]
"""
import sys
import os
import json
import random
import time
import asyncio

# Ajouter la racine du projet au sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from common.config import CONFIG


async def station_coroutine(station_id, position, host, port, duree=20):
    """
    Coroutine asynchrone simulant une station capteur.
    S'execute sur la boucle d'evenements sans creer de thread systeme !
    """
    try:
        # Connexion TCP asynchrone (non-bloquante)
        reader, writer = await asyncio.open_connection(host, port)
    except (ConnectionRefusedError, OSError):
        print(f"[{station_id}] Connexion refusee par le serveur")
        return

    # Message HELLO
    hello_msg = json.dumps({
        "type": "HELLO",
        "role": "station",
        "id": station_id,
        "pos": position
    }) + "\n"
    writer.write(hello_msg.encode("utf-8"))
    await writer.drain()  # Attente non-bloquante que le tampon soit vide

    # Attente de la reponse ACK du serveur
    try:
        ack_line = await asyncio.wait_for(reader.readline(), timeout=3.0)
        if not ack_line:
            print(f"[{station_id}] Connexion fermee par le serveur")
            writer.close()
            await writer.wait_closed()
            return
    except asyncio.TimeoutError:
        print(f"[{station_id}] Timeout attente ACK")
        writer.close()
        await writer.wait_closed()
        return

    print(f"[{station_id}] Connecte avec succes (Coroutine asyncio)")

    debut = time.time()
    compteur = 0

    while time.time() - debut < duree:
        compteur += 1

        # Mesure simulee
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

        # Heartbeat
        heartbeat = {
            "type": "HEARTBEAT",
            "id": station_id,
            "ts": time.time()
        }

        try:
            # Envoi des donnees
            ligne_mesure = json.dumps(mesure) + "\n"
            ligne_hb = json.dumps(heartbeat) + "\n"
            writer.write(ligne_mesure.encode("utf-8"))
            writer.write(ligne_hb.encode("utf-8"))
            await writer.drain()
        except (BrokenPipeError, ConnectionResetError, OSError):
            break

        # PAUSE ASYNCHRONE : donne la main a l'Event Loop pour les autres stations !
        # Contrairement a time.sleep(), asyncio.sleep() NE BLOQUE PAS le thread !
        await asyncio.sleep(1.0)

    # Fermeture propre de la connexion TCP
    try:
        writer.close()
        await writer.wait_closed()
    except Exception:
        pass

    print(f"[{station_id}] Termine ({compteur} mesures en {duree}s)")


async def async_main(nb_stations=30, duree=15):
    """
    Fonction asynchrone principale : cree et lance toutes les coroutines en simultane
    grace a asyncio.gather().
    """
    host = CONFIG["server_host"]
    port = CONFIG["server_port"]
    taille_grille = CONFIG["grid_size"]

    print("=" * 65)
    print(f"  [ASYNCIO] Lancement de {nb_stations} stations capteurs concurrentes")
    print("  -> Un SEUL thread utilise avec l'Event Loop Python !")
    print("=" * 65)

    debut_global = time.time()

    # Creer la liste de toutes les coroutines
    coroutines = []
    for i in range(1, nb_stations + 1):
        station_id = f"ST-ASYNC-{i:02d}"
        position = [random.randint(0, taille_grille - 1),
                    random.randint(0, taille_grille - 1)]

        coro = station_coroutine(station_id, position, host, port, duree)
        coroutines.append(coro)

    # Lancement concurrent de toutes les coroutines sur la meme boucle d'evenements
    await asyncio.gather(*coroutines)

    duree_totale = time.time() - debut_global
    print("-" * 65)
    print(f"[ASYNCIO] {nb_stations} stations traitees en {duree_totale:.2f}s !")
    print("=" * 65)


def main():
    nb = 30
    duree = 15

    if len(sys.argv) >= 2:
        nb = int(sys.argv[1])
    if len(sys.argv) >= 3:
        duree = int(sys.argv[2])

    # Point d'entree asyncio : demarre la boucle d'evenements (Event Loop)
    asyncio.run(async_main(nb, duree))


if __name__ == "__main__":
    main()

