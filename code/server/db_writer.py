"""
db_writer.py - Thread ecrivain SQLite
Un seul thread ecrit dans la base de donnees, alimente par une Queue.
Cela evite les conflits d'acces concurrents a SQLite.

C'est le pattern producteur-consommateur :
  - Les autres threads mettent des donnees dans la Queue (producteurs)
  - Ce thread les lit et les ecrit en base (consommateur)
"""
import threading
import queue
import sqlite3
import time
import os


class DBWriter:
    """Thread ecrivain unique pour SQLite."""

    def __init__(self, db_path="forestguard.db"):
        self.db_path = db_path
        # Queue thread-safe pour recevoir les donnees a ecrire
        self.file_ecriture = queue.Queue()
        self.thread = None
        self.stop_event = threading.Event()

    def demarrer(self):
        """Creer la base et demarrer le thread ecrivain."""
        self._creer_tables()
        self.thread = threading.Thread(target=self._boucle_ecriture,
                                        name="DBWriter", daemon=True)
        self.thread.start()
        print("[DB] Thread ecrivain demarre")

    def _creer_tables(self):
        """Creer les tables si elles n'existent pas."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Table des stations
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stations (
                id TEXT PRIMARY KEY,
                pos_x INTEGER,
                pos_y INTEGER,
                statut TEXT,
                dernier_heartbeat REAL
            )
        """)

        # Table des mesures
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                station_id TEXT,
                timestamp REAL,
                temperature REAL,
                humidite REAL,
                vent_vitesse REAL,
                vent_direction REAL,
                fumee REAL
            )
        """)

        # Table des incidents
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS incidents (
                id TEXT PRIMARY KEY,
                station_id TEXT,
                pos_x INTEGER,
                pos_y INTEGER,
                priorite REAL,
                statut TEXT,
                date_creation REAL,
                date_cloture REAL
            )
        """)

        # Table des simulations
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS simulations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id TEXT,
                mode TEXT,
                nb_runs INTEGER,
                nb_workers INTEGER,
                duree REAL
            )
        """)

        # Table des camions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trucks (
                id TEXT PRIMARY KEY,
                brigade_id TEXT,
                pos_x INTEGER,
                pos_y INTEGER,
                etat TEXT,
                incident_id TEXT
            )
        """)

        # Table des dispatches
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS dispatches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id TEXT,
                camion_id TEXT,
                timestamp REAL
            )
        """)

        # Table du journal
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS events_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL,
                niveau TEXT,
                composant TEXT,
                message TEXT
            )
        """)

        conn.commit()
        conn.close()

    def _boucle_ecriture(self):
        """Boucle principale du thread ecrivain.
        Lit les taches de la Queue et les execute."""
        conn = sqlite3.connect(self.db_path)

        while not self.stop_event.is_set():
            try:
                # Attendre une tache dans la Queue (timeout 1 seconde)
                tache = self.file_ecriture.get(timeout=1.0)

                if tache is None:
                    # Signal d'arret
                    break

                requete, params = tache
                try:
                    conn.execute(requete, params)
                    conn.commit()
                except sqlite3.Error as e:
                    print(f"[DB] Erreur SQL : {e}")

                self.file_ecriture.task_done()
            except queue.Empty:
                continue

        conn.close()
        print("[DB] Thread ecrivain arrete")

    def ecrire(self, requete, params=()):
        """Ajouter une requete SQL dans la Queue (appele par les autres threads)."""
        self.file_ecriture.put((requete, params))

    def enregistrer_mesure(self, station_id, timestamp, temp, hum,
                            vent_v, vent_d, fumee):
        """Enregistrer une mesure dans la base."""
        self.ecrire(
            "INSERT INTO readings (station_id, timestamp, temperature, humidite, "
            "vent_vitesse, vent_direction, fumee) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (station_id, timestamp, temp, hum, vent_v, vent_d, fumee)
        )

    def enregistrer_incident(self, incident):
        """Enregistrer un incident dans la base."""
        self.ecrire(
            "INSERT OR REPLACE INTO incidents (id, station_id, pos_x, pos_y, "
            "priorite, statut, date_creation, date_cloture) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (incident.id, incident.station_id, incident.position[0],
             incident.position[1], incident.priorite, incident.statut,
             incident.date_creation, incident.date_cloture)
        )

    def enregistrer_log(self, niveau, composant, message):
        """Enregistrer un evenement dans le journal."""
        self.ecrire(
            "INSERT INTO events_log (timestamp, niveau, composant, message) "
            "VALUES (?, ?, ?, ?)",
            (time.time(), niveau, composant, message)
        )

    def arreter(self):
        """Arreter proprement le thread ecrivain."""
        self.stop_event.set()
        self.file_ecriture.put(None)  # signal d'arret
        if self.thread:
            self.thread.join(timeout=5)

