"""
race_demo.py - Demonstration de la race condition sur les camions
Montre le probleme quand deux threads essayent de reserver le meme
camion SANS Lock, puis la solution AVEC Lock.

Usage : python -m bench.race_demo
"""
import sys
import os
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from common.models import Camion, Incident
from server.dispatcher import Dispatcher


def demo_sans_lock():
    """
    SANS LOCK : deux incidents se disputent le meme camion.
    Le camion peut etre attribue DEUX fois !
    """
    print("=" * 60)
    print("  DEMO : Race condition SANS Lock")
    print("=" * 60)
    print()

    # Creer un etat partage avec UN SEUL camion disponible
    etat = {
        "lock": threading.Lock(),
        "camions": {
            "T-01-01": Camion("T-01-01", "BRG-01", [25, 25])
        }
    }

    # Dispatcher SANS lock
    dispatcher = Dispatcher(etat, use_lock=False)

    # Creer deux incidents
    incident1 = Incident("ST-01", [20, 20], priorite=5.0)
    incident2 = Incident("ST-02", [30, 30], priorite=4.0)

    resultats = {"inc1": [], "inc2": []}

    def thread_incident1():
        camions = dispatcher.affecter_camions(incident1, 1)
        resultats["inc1"] = [c.id for c in camions]

    def thread_incident2():
        camions = dispatcher.affecter_camions(incident2, 1)
        resultats["inc2"] = [c.id for c in camions]

    # Lancer les deux threads en meme temps
    t1 = threading.Thread(target=thread_incident1)
    t2 = threading.Thread(target=thread_incident2)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    print()
    print(f"Incident 1 a obtenu : {resultats['inc1']}")
    print(f"Incident 2 a obtenu : {resultats['inc2']}")

    if resultats["inc1"] and resultats["inc2"]:
        if resultats["inc1"][0] == resultats["inc2"][0]:
            print("=> PROBLEME : Le meme camion a ete attribue DEUX fois !")
    print()


def demo_avec_lock():
    """
    AVEC LOCK : la section critique est protegee.
    Chaque camion est attribue UNE seule fois.
    """
    print("=" * 60)
    print("  DEMO : Section critique AVEC Lock")
    print("=" * 60)
    print()

    # Creer un etat partage avec UN SEUL camion disponible
    etat = {
        "lock": threading.Lock(),
        "camions": {
            "T-01-01": Camion("T-01-01", "BRG-01", [25, 25])
        }
    }

    # Dispatcher AVEC lock
    dispatcher = Dispatcher(etat, use_lock=True)

    # Creer deux incidents
    incident1 = Incident("ST-01", [20, 20], priorite=5.0)
    incident2 = Incident("ST-02", [30, 30], priorite=4.0)

    resultats = {"inc1": [], "inc2": []}

    def thread_incident1():
        camions = dispatcher.affecter_camions(incident1, 1)
        resultats["inc1"] = [c.id for c in camions]

    def thread_incident2():
        camions = dispatcher.affecter_camions(incident2, 1)
        resultats["inc2"] = [c.id for c in camions]

    # Lancer les deux threads en meme temps
    t1 = threading.Thread(target=thread_incident1)
    t2 = threading.Thread(target=thread_incident2)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    print()
    print(f"Incident 1 a obtenu : {resultats['inc1']}")
    print(f"Incident 2 a obtenu : {resultats['inc2']}")

    # Verifier qu'aucun camion n'est attribue deux fois
    tous = resultats["inc1"] + resultats["inc2"]
    if len(tous) == len(set(tous)):
        print("=> OK : Aucun camion attribue deux fois (Lock fonctionne)")
    else:
        print("=> ERREUR : un camion a ete attribue deux fois")
    print()


def main():
    print()
    print("*" * 60)
    print("*  ForestGuard TN - Demo Race Condition")
    print("*  threading.Lock : section critique atomique")
    print("*" * 60)
    print()

    demo_sans_lock()
    demo_avec_lock()

    print("Demo terminee !")


if __name__ == "__main__":
    main()

