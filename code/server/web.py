"""
web.py - Dashboard web simple avec Flask
Affiche l'etat du systeme : stations, incidents, camions, et les
resultats de simulation.

L'interface reste simple : l'evaluation porte sur la partie parallele.
Mise a jour par interrogation du serveur toutes les secondes (polling).
"""
import threading
import json
import time

try:
    from flask import Flask, render_template, jsonify
    FLASK_DISPONIBLE = True
except ImportError:
    FLASK_DISPONIBLE = False
    print("[WEB] Flask n'est pas installe. Dashboard desactive.")
    print("[WEB] Installer avec : pip install flask")

from common.config import CONFIG


class DashboardWeb:
    """Serveur web pour le dashboard."""

    def __init__(self, etat_partage):
        self.etat = etat_partage
        self.port = CONFIG["web_port"]
        self.thread = None

        if FLASK_DISPONIBLE:
            import os
            template_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                                         "web", "templates")
            static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                                       "web", "static")
            self.app = Flask(__name__,
                            template_folder=template_dir,
                            static_folder=static_dir)
            self._configurer_routes()

    def _configurer_routes(self):
        """Configurer les routes Flask."""

        @self.app.route("/")
        def index():
            return render_template("index.html")

        @self.app.route("/api/etat")
        def api_etat():
            """API JSON pour l'etat du systeme."""
            with self.etat["lock"]:
                # Stations
                stations = []
                for s in self.etat["stations"].values():
                    stations.append(s.to_dict())

                # Incidents
                incidents = []
                for inc in self.etat["incidents_actifs"]:
                    incidents.append(inc.to_dict())

                # Camions
                camions = []
                for c in self.etat["camions"].values():
                    camions.append(c.to_dict())

                # Derniere simulation
                sim = self.etat.get("derniere_simulation")

                # Journal
                journal = list(self.etat.get("journal", []))[-20:]

            return jsonify({
                "stations": stations,
                "incidents": incidents,
                "camions": camions,
                "simulation": sim,
                "journal": journal,
                "timestamp": time.time()
            })

        @self.app.route("/api/performance")
        def api_performance():
            """API pour les donnees de performance."""
            with self.etat["lock"]:
                perfs = self.etat.get("performances", {})
            return jsonify(perfs)

    def demarrer(self):
        """Demarrer le serveur web dans un thread daemon."""
        if not FLASK_DISPONIBLE:
            print("[WEB] Dashboard non disponible (Flask manquant)")
            return

        def run_flask():
            # Desactiver les logs Flask pour ne pas polluer la console
            import logging
            log = logging.getLogger('werkzeug')
            log.setLevel(logging.ERROR)
            self.app.run(host="0.0.0.0", port=self.port,
                        debug=False, use_reloader=False)

        self.thread = threading.Thread(target=run_flask,
                                        name="DashboardWeb", daemon=True)
        self.thread.start()
        print(f"[WEB] Dashboard accessible sur http://localhost:{self.port}")

