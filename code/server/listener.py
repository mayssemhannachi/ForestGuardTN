"""
listener.py - Thread d'ecoute des connexions TCP
Le serveur accepte les connexions des stations, brigades et workers.
Pour chaque connexion, un thread dedie est cree pour lire les messages.

C'est le pattern "un thread par client" : chaque client a son propre
thread de lecture. Les threads sont legers et adaptes aux taches d'attente
(I/O-bound) comme la lecture sur une socket.
"""
import threading
import time
from common.protocol import (creer_socket_serveur, envoyer_message,
                               recevoir_message)
from common.config import CONFIG
from common.models import Station


class Listener:
    """Accepte les connexions TCP et cree un thread par client."""

    def __init__(self, etat_partage, detecteur, planificateur, db_writer=None):
        self.etat = etat_partage
        self.detecteur = detecteur
        self.planificateur = planificateur
        self.db_writer = db_writer
        # BoundedSemaphore : limiter le nombre de connexions
        self.semaphore_connexions = threading.BoundedSemaphore(
            CONFIG["max_connections"]
        )
        self.stop_event = threading.Event()
        self.server_socket = None

    def demarrer(self):
        """Demarrer le thread d'ecoute."""
        host = CONFIG["server_host"]
        port = CONFIG["server_port"]
        self.server_socket = creer_socket_serveur(host, port)
        self.server_socket.settimeout(1.0)  # pour pouvoir arreter proprement

        thread = threading.Thread(target=self._boucle_accept,
                                   name="Listener", daemon=True)
        thread.start()
        print(f"[LISTENER] Serveur TCP en ecoute sur {host}:{port}")

    def _boucle_accept(self):
        """Boucle principale : accepter les nouvelles connexions."""
        while not self.stop_event.is_set():
            try:
                client_socket, adresse = self.server_socket.accept()

                # Verifier qu'on n'a pas trop de connexions
                if not self.semaphore_connexions.acquire(blocking=False):
                    print(f"[LISTENER] Trop de connexions, refus de {adresse}")
                    client_socket.close()
                    continue

                print(f"[LISTENER] Nouvelle connexion depuis {adresse}")

                # Creer un thread pour ce client
                t = threading.Thread(target=self._gerer_client,
                                      args=(client_socket, adresse),
                                      daemon=True)
                t.start()

            except TimeoutError:
                continue  # timeout normal, on reboucle
            except OSError:
                break

    def _gerer_client(self, client_socket, adresse):
        """
        Thread dedie a un client. Lit les messages et les traite.
        Un thread par client = pattern classique pour les taches I/O-bound.
        """
        client_id = None
        client_role = None

        try:
            # Attendre le message HELLO
            hello = recevoir_message(client_socket)
            if hello is None or hello.get("type") != "HELLO":
                print(f"[LISTENER] Client {adresse} : pas de HELLO, deconnexion")
                client_socket.close()
                self.semaphore_connexions.release()
                return

            client_id = hello["id"]
            client_role = hello["role"]
            print(f"[LISTENER] {client_role} {client_id} connecte depuis {adresse}")

            # Enregistrer selon le role
            if client_role == "station":
                position = hello.get("pos", [0, 0])
                with self.etat["lock"]:
                    self.etat["stations"][client_id] = Station(client_id, position)
                    self.etat["connexions_stations"][client_id] = client_socket

            elif client_role == "brigade":
                with self.etat["lock"]:
                    self.etat["connexions_brigades"][client_id] = client_socket

            elif client_role == "worker":
                with self.etat["lock"]:
                    self.etat["connexions_workers"][client_id] = client_socket

            # Envoyer un ACK
            envoyer_message(client_socket, {"type": "ACK", "message": "Bienvenue"})

            # Boucle de lecture des messages
            while not self.stop_event.is_set():
                msg = recevoir_message(client_socket)
                if msg is None:
                    print(f"[LISTENER] {client_role} {client_id} deconnecte")
                    break

                self._traiter_message(msg, client_id, client_role, client_socket)

        except Exception as e:
            print(f"[LISTENER] Erreur avec {client_id}: {e}")

        finally:
            # Nettoyage a la deconnexion
            if client_id:
                with self.etat["lock"]:
                    if client_role == "station":
                        if client_id in self.etat["stations"]:
                            self.etat["stations"][client_id].statut = "DECONNECTE"
                        self.etat["connexions_stations"].pop(client_id, None)
                    elif client_role == "brigade":
                        self.etat["connexions_brigades"].pop(client_id, None)
                    elif client_role == "worker":
                        self.etat["connexions_workers"].pop(client_id, None)

            try:
                client_socket.close()
            except Exception:
                pass
            self.semaphore_connexions.release()

    def _traiter_message(self, msg, client_id, client_role, client_socket):
        """Traiter un message recu d'un client."""
        msg_type = msg.get("type")

        if msg_type == "READING":
            # Mesure d'une station
            # Enregistrer dans la base
            if self.db_writer:
                self.db_writer.enregistrer_mesure(
                    msg["station"], msg["ts"], msg["temp"],
                    msg["hum"], msg["wind"][0], msg["wind"][1], msg["smoke"]
                )

            # Mettre a jour la derniere mesure
            with self.etat["lock"]:
                station = self.etat["stations"].get(client_id)
                if station:
                    station.derniere_mesure = msg

            # Verifier si c'est un depart de feu
            incident = self.detecteur.verifier_mesure(client_id, msg)
            if incident:
                # Ajouter a la file prioritaire du planificateur
                self.planificateur.ajouter_incident(incident)

                # Enregistrer dans la base
                if self.db_writer:
                    self.db_writer.enregistrer_incident(incident)
                    self.db_writer.enregistrer_log(
                        "ALERTE", "DETECTEUR",
                        f"Feu detecte a la station {client_id} - {incident.id}"
                    )

        elif msg_type == "HEARTBEAT":
            # Mise a jour du heartbeat
            with self.etat["lock"]:
                station = self.etat["stations"].get(client_id)
                if station:
                    station.dernier_heartbeat = time.time()
                    if station.statut == "HORS_LIGNE":
                        station.statut = "EN_LIGNE"
                        print(f"[LISTENER] Station {client_id} de retour EN LIGNE")

        elif msg_type == "TRUCK_STATUS":
            # Mise a jour du statut d'un camion par une brigade
            with self.etat["lock"]:
                camion_id = msg["camion_id"]
                nouvel_etat = msg["etat"]
                if camion_id in self.etat["camions"]:
                    self.etat["camions"][camion_id].etat = nouvel_etat
                    print(f"[LISTENER] Camion {camion_id} -> {nouvel_etat}")

    def arreter(self):
        """Arreter le listener proprement."""
        self.stop_event.set()
        if self.server_socket:
            try:
                self.server_socket.close()
            except Exception:
                pass

