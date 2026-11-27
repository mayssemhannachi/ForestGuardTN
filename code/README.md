# ForestGuard TN 🌲🔥
**Plateforme distribuée de surveillance et de réponse aux feux de forêt**  
*Projet du module Systèmes Parallèles et Distribués · ISAMM · 2ème Année Ingénieur*  
*Enseignante : Dr. Mounira EBDELLI*

---

## 📌 Présentation du Projet
Ce projet répond au cahier des charges **ForestGuard TN**. Il met en pratique les concepts fondamentaux vus en cours :
1. **Multithreading (`threading`)** : Utilisé pour les tâches I/O-bound (écoute TCP réseau, réception des mesures capteurs, écriture SQLite, moniteur de heartbeat).
2. **Multiprocessing (`multiprocessing`)** : Utilisé pour les tâches CPU-bound (simulation Monte Carlo de propagation du feu) afin de contourner le **GIL (Global Interpreter Lock)** de Python et tirer parti des multiples cœurs processeur.
3. **Programmation Asynchrone (`asyncio`)** : Coroutines et Event Loop (`async def`, `await`, `asyncio.gather`) pour simuler des dizaines de stations capteurs simultanées sur un unique thread de façon coopérative et ultra-légère.
4. **Sockets TCP (`socket`)** : Communication réseau entre les stations capteurs, les brigades de pompiers et le serveur central de commandement.
5. **Synchronisation** :
   - `threading.Lock` : Protection de la section critique (vérification et réservation atomique d'un camion).
   - `queue.PriorityQueue` : Traitement prioritaire des incidents les plus graves en premier.
   - `threading.Semaphore` : Limitation du nombre de simulations simultanées.
   - `threading.BoundedSemaphore` : Contrôle de l'afflux des connexions clientes.
   - `threading.Event` : Arrêt propre des boucles de service.

---

## 📂 Organisation des Fichiers
Le code est découpé en modules simples, lisibles et commentés en français dans un style étudiant clair :

```text
code/
├── config.json              # Configuration centrale (ports, seuils, tailles de grille, etc.)
├── demo_cli.py              # Menu interactif de démonstration pour la soutenance (FR-19)
├── common/
│   ├── config.py            # Chargement de config.json
│   ├── protocol.py          # Envoi/réception de messages JSON délimités par saut de ligne (\n)
│   └── models.py            # Classes simples : Mesure, Incident, Camion, Station
├── simulation/
│   ├── fire_model.py        # Algorithme de propagation sur grille 2D
│   ├── montecarlo.py        # Modes séquentiel, multiprocessus et threads (comparaison GIL)
│   └── worker.py            # Worker distant connecté en socket TCP
├── server/
│   ├── main.py              # Serveur central démarrant tous les threads
│   ├── listener.py          # Réception des connexions TCP (un thread par client)
│   ├── detector.py          # Règle de détection de feu (température + fumée sur 2 mesures)
│   ├── scheduler.py         # File prioritaire et déclenchement des simulations
│   ├── dispatcher.py        # Affectation des camions avec ou sans Lock
│   ├── heartbeat.py         # Surveillance de l'état en ligne/hors ligne des stations
│   ├── db_writer.py         # Consommateur SQLite unique alimenté par une Queue
│   └── web.py               # Serveur Web Flask du dashboard
├── clients/
│   ├── station.py           # Client capteur simulant mesures et heartbeats
│   ├── brigade.py           # Client brigade recevant les ordres de dispatch
│   ├── station_swarm.py     # Lancement de N stations en multithreading (50 threads OS)
│   └── async_station_swarm.py # Lancement de N stations en asynchrone (1 seul thread avec asyncio)
├── web/
│   ├── templates/index.html # Dashboard web avec Canvas pour la carte
│   └── static/
│       ├── style.css        # Styles CSS
│       └── dashboard.js     # Rafraîchissement automatique par polling
├── bench/
│   ├── benchmark.py         # Benchmark Threads vs Processus et calcul du Speedup
│   └── race_demo.py         # Démonstration visuelle de la race condition
└── tests/
    └── test_all.py          # Tests unitaires avec le module standard unittest
```

---

## 🚀 Guide d'Exécution

### 1. Lancer le menu interactif de soutenance (Recommandé)
```bash
python demo_cli.py
```
Ce menu permet d'exécuter en un clic :
- Le benchmark **Threads vs Multiprocessing** (preuve de l'impact du GIL).
- La courbe de **Speedup** (1, 2, 4 cœurs).
- La démonstration de la **Race Condition** (sans Lock puis avec Lock).
- Les **tests unitaires**.

### 2. Lancer la plateforme complète
Ouvrez plusieurs terminaux :

1. **Terminal 1 - Démarrer le Serveur Central :**
   ```bash
   python -m server.main
   ```
   *Dashboard accessible sur : [http://localhost:8080](http://localhost:8080)*

2. **Terminal 2 - Démarrer une Brigade :**
   ```bash
   python -m clients.brigade BRG-01
   ```

3. **Terminal 3 - Démarrer une Station Capteur :**
   ```bash
   python -m clients.station ST-01 25 25
   ```

4. **Terminal 4 (Optionnel) - Test de Charge (50 stations) :**
   ```bash
   python -m clients.station_swarm 50
   ```

---

## 🎯 Questions de Soutenance Fréquentes & Réponses Clés

| Question du jury | Réponse concise basée sur le cours |
|---|---|
| **Pourquoi utiliser `multiprocessing` pour la simulation ?** | C'est une tâche **CPU-bound**. En Python (CPython), le **GIL** empêche l'exécution simultanée du code bytecode sur plusieurs threads. Le multiprocessing crée un espace mémoire et un interpréteur distinct par processus, utilisant pleinement les différents cœurs CPU. |
| **Pourquoi utiliser `threading` pour le serveur et les clients ?** | Ce sont des tâches **I/O-bound** (attente sur les sockets réseau ou sur le disque). Le GIL est automatiquement libéré pendant les attentes I/O. Les threads sont plus légers que les processus et partagent la mémoire de l'état du serveur. |
| **Quel est le rôle du `threading.Lock` ?** | Il protège la section critique lors de l'affectation des camions. Vérifier qu'un camion est libre puis le marquer comme réservé doit être une opération atomique pour éviter qu'un même camion ne soit attribué à deux incidents concurrents. |
| **Pourquoi une `Queue` pour SQLite ?** | SQLite supporte mal les accès concurrents en écriture depuis plusieurs threads. En utilisant le patron **Producteur/Consommateur**, les différents threads déposent leurs requêtes dans une `Queue`, et un thread unique (`DBWriter`) effectue les écritures de façon sérialisée. |

