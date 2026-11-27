"""
dispatcher.py - Affectation des camions aux incidents
Le dispatcher choisit les camions disponibles les plus proches
et les reserve sous Lock pour eviter les race conditions.

SECTION CRITIQUE : verifier qu'un camion est disponible ET le reserver
doit etre atomique (sous Lock), sinon deux incidents pourraient
obtenir le meme camion.
"""
import threading
import math
import time


class Dispatcher:
    """Affecte les camions aux incidents."""

    def __init__(self, etat_partage, use_lock=True):
        # Reference vers l'etat partage du serveur
        self.etat = etat_partage
        # Option pour activer/desactiver le Lock (pour la demo race condition)
        self.use_lock = use_lock

    def calculer_distance(self, pos1, pos2):
        """Distance euclidienne entre deux positions."""
        return math.sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)

    def affecter_camions(self, incident, nb_camions_requis):
        """
        Affecter nb_camions_requis camions a l'incident.
        On prend les plus proches parmi les disponibles.

        AVEC Lock : section critique protegee, chaque camion attribue UNE fois
        SANS Lock : race condition possible (pour la demo)
        """
        camions_affectes = []

        if self.use_lock:
            # ===== AVEC LOCK : section critique protegee =====
            with self.etat["lock"]:
                camions_affectes = self._choisir_camions(incident, nb_camions_requis)
        else:
            # ===== SANS LOCK : race condition possible =====
            # On ajoute un sleep pour elargir la fenetre critique (demo)
            camions_affectes = self._choisir_camions_sans_lock(incident, nb_camions_requis)

        return camions_affectes

    def _choisir_camions(self, incident, nb_requis):
        """Choisir et reserver les camions (sous Lock)."""
        # Trouver tous les camions disponibles
        disponibles = []
        conn_brigades = self.etat.get("connexions_brigades", {})
        for camion in self.etat["camions"].values():
            if camion.etat == "DISPONIBLE":
                dist = self.calculer_distance(camion.position, incident.position)
                disponibles.append((dist, camion))

        # Trier : d'abord les camions dont la brigade est connectee, puis par distance
        disponibles.sort(key=lambda x: (0 if x[1].brigade_id in conn_brigades else 1, x[0]))

        # Prendre les nb_requis premiers
        camions_affectes = []
        for i in range(min(nb_requis, len(disponibles))):
            dist, camion = disponibles[i]
            # Reserver le camion
            camion.etat = "EN_ROUTE"
            camion.incident_id = incident.id
            camions_affectes.append(camion)
            print(f"[DISPATCH] Camion {camion.id} affecte a {incident.id} "
                  f"(distance: {dist:.1f})")

        return camions_affectes

    def _choisir_camions_sans_lock(self, incident, nb_requis):
        """
        Choisir les camions SANS Lock - pour demontrer la race condition.
        On ajoute un sleep entre la lecture et l'ecriture pour
        rendre la faille visible.
        """
        disponibles = []
        for camion in self.etat["camions"].values():
            if camion.etat == "DISPONIBLE":
                dist = self.calculer_distance(camion.position, incident.position)
                disponibles.append((dist, camion))

        disponibles.sort(key=lambda x: x[0])

        camions_affectes = []
        for i in range(min(nb_requis, len(disponibles))):
            dist, camion = disponibles[i]

            # === FENETRE CRITIQUE ===
            # On lit : le camion est DISPONIBLE
            etat_lu = camion.etat

            # Pause artificielle pour elargir la fenetre
            time.sleep(0.1)

            # On ecrit : on le reserve (mais un autre thread a pu le faire aussi !)
            if etat_lu == "DISPONIBLE":
                camion.etat = "EN_ROUTE"
                camion.incident_id = incident.id
                camions_affectes.append(camion)
                print(f"[DISPATCH SANS LOCK] Camion {camion.id} affecte a {incident.id}")

        return camions_affectes

    def liberer_camions(self, incident):
        """Liberer les camions d'un incident resolu."""
        with self.etat["lock"]:
            for camion in self.etat["camions"].values():
                if camion.incident_id == incident.id:
                    camion.etat = "DISPONIBLE"
                    camion.incident_id = None
                    print(f"[DISPATCH] Camion {camion.id} libere")

