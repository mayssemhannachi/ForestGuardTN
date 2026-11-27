"""
heartbeat.py - Moniteur de heartbeat
Un thread qui verifie periodiquement si les stations envoient
toujours des heartbeats. Si une station est silencieuse pendant
trop longtemps, elle passe HORS_LIGNE.
"""
import threading
import time
from common.config import CONFIG


class MoniteurHeartbeat:
    """Surveille les heartbeats des stations."""

    def __init__(self, etat_partage, db_writer=None):
        self.etat = etat_partage
        self.db_writer = db_writer
        self.timeout = CONFIG["heartbeat_timeout"]
        self.stop_event = threading.Event()
        self.thread = None

    def demarrer(self):
        """Demarrer le thread de surveillance."""
        self.thread = threading.Thread(target=self._boucle_surveillance,
                                        name="HeartbeatMonitor", daemon=True)
        self.thread.start()
        print("[HEARTBEAT] Moniteur demarre")

    def _boucle_surveillance(self):
        """Boucle principale : verifier les heartbeats toutes les secondes."""
        while not self.stop_event.is_set():
            maintenant = time.time()

            with self.etat["lock"]:
                for station_id, station in self.etat["stations"].items():
                    if station.statut == "EN_LIGNE":
                        # Verifier si le heartbeat est trop vieux
                        delai = maintenant - station.dernier_heartbeat
                        if delai > self.timeout:
                            station.statut = "HORS_LIGNE"
                            print(f"[HEARTBEAT] ALERTE : Station {station_id} "
                                  f"HORS LIGNE (pas de heartbeat depuis {delai:.0f}s)")

                            # Logger dans la base
                            if self.db_writer:
                                self.db_writer.enregistrer_log(
                                    "ALERTE", "HEARTBEAT",
                                    f"Station {station_id} hors ligne"
                                )

            # Verifier toutes les 2 secondes
            time.sleep(2)

    def arreter(self):
        """Arreter le moniteur."""
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=5)

