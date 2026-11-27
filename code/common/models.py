"""
models.py - Classes simples pour representer les donnees du systeme
Pas de frameworks, juste des classes Python basiques.
"""
import time


class Mesure:
    """Une mesure envoyee par une station capteur."""
    def __init__(self, station_id, position, temperature, humidite,
                 vent_vitesse, vent_direction, fumee):
        self.station_id = station_id
        self.position = position          # (x, y) sur la grille
        self.temperature = temperature
        self.humidite = humidite
        self.vent_vitesse = vent_vitesse
        self.vent_direction = vent_direction  # angle en degres
        self.fumee = fumee                # indice de 0 a 1
        self.timestamp = time.time()

    def to_dict(self):
        return {
            "type": "READING",
            "station": self.station_id,
            "ts": self.timestamp,
            "pos": self.position,
            "temp": self.temperature,
            "hum": self.humidite,
            "wind": [self.vent_vitesse, self.vent_direction],
            "smoke": self.fumee
        }


class Incident:
    """Un incident de feu detecte."""
    _compteur = 0

    def __init__(self, station_id, position, priorite):
        Incident._compteur += 1
        self.id = f"INC-{Incident._compteur:03d}"
        self.station_id = station_id
        self.position = position
        self.priorite = priorite      # plus le nombre est grand, plus c'est grave
        self.statut = "DETECTE"       # DETECTE -> EN_COURS -> RESOLU
        self.date_creation = time.time()
        self.date_cloture = None
        self.camions_affectes = []

    def __lt__(self, other):
        """Pour la PriorityQueue : on veut le plus prioritaire en premier.
        PriorityQueue est un min-heap, donc on inverse."""
        return self.priorite > other.priorite

    def to_dict(self):
        return {
            "id": self.id,
            "station": self.station_id,
            "pos": self.position,
            "priorite": self.priorite,
            "statut": self.statut,
            "date_creation": self.date_creation,
            "camions": self.camions_affectes
        }


class Camion:
    """Un camion de pompiers appartenant a une brigade."""
    def __init__(self, camion_id, brigade_id, position):
        self.id = camion_id
        self.brigade_id = brigade_id
        self.position = position
        self.etat = "DISPONIBLE"  # DISPONIBLE, EN_ROUTE, SUR_PLACE
        self.incident_id = None

    def to_dict(self):
        return {
            "id": self.id,
            "brigade": self.brigade_id,
            "pos": self.position,
            "etat": self.etat,
            "incident": self.incident_id
        }


class Station:
    """Informations sur une station capteur cote serveur."""
    def __init__(self, station_id, position):
        self.id = station_id
        self.position = position
        self.statut = "EN_LIGNE"
        self.dernier_heartbeat = time.time()
        self.derniere_mesure = None
        # Pour la detection : on garde les 2 dernieres mesures
        self.historique_mesures = []

    def to_dict(self):
        return {
            "id": self.id,
            "pos": self.position,
            "statut": self.statut,
            "dernier_hb": self.dernier_heartbeat
        }

