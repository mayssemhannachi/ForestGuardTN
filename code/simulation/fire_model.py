"""
fire_model.py - Modele simplifie de propagation du feu sur une grille
La grille est une matrice 2D. Chaque cellule peut etre :
  0 = non inflammable (eau, route)
  0.1 a 1.0 = vegetation avec une densite
  -1 = en feu
  -2 = brulee

Le modele est pedagogique, pas scientifique.
La simulation est en Python pur (boucles) pour montrer le GIL.
"""
import random
import math


def creer_grille(taille, position_feu):
    """
    Creer une grille de vegetation.
    La plupart des cellules ont une densite aleatoire.
    Quelques cellules sont non inflammables (eau = 0).
    Le feu demarre a position_feu.
    """
    grille = []
    for i in range(taille):
        ligne = []
        for j in range(taille):
            # 10% de chances d'etre non inflammable (eau/route)
            if random.random() < 0.10:
                ligne.append(0.0)
            else:
                # Densite de vegetation entre 0.3 et 1.0
                ligne.append(round(random.uniform(0.3, 1.0), 2))
        grille.append(ligne)

    # Placer le feu au point de depart
    fx, fy = position_feu
    if 0 <= fx < taille and 0 <= fy < taille:
        grille[fx][fy] = -1  # en feu

    return grille


def simuler_propagation(grille, taille, nb_etapes, vent_vitesse, vent_direction,
                         humidite, p_base, seed):
    """
    Simuler la propagation du feu pendant nb_etapes.
    Retourne une grille de compteurs : 1 si la cellule a brule, 0 sinon.
    C'est UN run de Monte Carlo.
    """
    random.seed(seed)

    # Copier la grille pour ne pas modifier l'originale
    etat = []
    for i in range(taille):
        ligne = []
        for j in range(taille):
            ligne.append(grille[i][j])
        etat.append(ligne)

    # Marquer si chaque cellule a brule (1) ou non (0)
    brulee = []
    for i in range(taille):
        ligne = []
        for j in range(taille):
            ligne.append(0)
        brulee.append(ligne)

    # Duree de combustion de chaque cellule en feu
    duree_feu = []
    for i in range(taille):
        ligne = []
        for j in range(taille):
            ligne.append(0)
        duree_feu.append(ligne)

    # Marquer les cellules deja en feu
    for i in range(taille):
        for j in range(taille):
            if etat[i][j] == -1:
                brulee[i][j] = 1
                duree_feu[i][j] = random.randint(1, 3)

    # Les 8 voisins (N, NE, E, SE, S, SO, O, NO)
    directions = [(-1, 0), (-1, 1), (0, 1), (1, 1),
                  (1, 0), (1, -1), (0, -1), (-1, -1)]
    # Angles correspondants en degres
    angles_dir = [0, 45, 90, 135, 180, 225, 270, 315]

    # Convertir la direction du vent en radians
    vent_rad = math.radians(vent_direction)

    # Facteur d'humidite : plus c'est humide, moins ca se propage
    facteur_humidite = max(0.1, 1.0 - humidite / 100.0)

    for etape in range(nb_etapes):
        nouvelles_flammes = []

        for i in range(taille):
            for j in range(taille):
                if etat[i][j] != -1:
                    continue  # pas en feu, on passe

                # Cette cellule est en feu -> peut propager aux voisins
                for idx, (di, dj) in enumerate(directions):
                    ni, nj = i + di, j + dj

                    # Verifier les limites de la grille
                    if ni < 0 or ni >= taille or nj < 0 or nj >= taille:
                        continue

                    # Le voisin doit etre de la vegetation (densite > 0)
                    densite = etat[ni][nj]
                    if densite <= 0:
                        continue  # eau, en feu ou deja brulee

                    # Calculer le facteur vent
                    angle_voisin = math.radians(angles_dir[idx])
                    diff_angle = abs(vent_rad - angle_voisin)
                    # Le vent aide si la direction correspond
                    facteur_vent = 1.0 + (vent_vitesse / 50.0) * math.cos(diff_angle)
                    facteur_vent = max(0.1, facteur_vent)

                    # Probabilite de propagation
                    p = p_base * densite * facteur_vent * facteur_humidite
                    p = min(p, 1.0)

                    if random.random() < p:
                        nouvelles_flammes.append((ni, nj))

        # Appliquer les nouvelles flammes
        for ni, nj in nouvelles_flammes:
            if etat[ni][nj] > 0:  # encore vegetation
                etat[ni][nj] = -1
                brulee[ni][nj] = 1
                duree_feu[ni][nj] = random.randint(1, 3)

        # Les cellules en feu depuis assez longtemps deviennent brulees
        for i in range(taille):
            for j in range(taille):
                if etat[i][j] == -1:
                    duree_feu[i][j] -= 1
                    if duree_feu[i][j] <= 0:
                        etat[i][j] = -2  # brulee

    return brulee


def fusionner_resultats(liste_resultats, taille):
    """
    Fusionner les resultats de plusieurs runs Monte Carlo.
    Pour chaque cellule, compter dans combien de runs elle a brule.
    """
    compteurs = []
    for i in range(taille):
        ligne = []
        for j in range(taille):
            ligne.append(0)
        compteurs.append(ligne)

    for resultat in liste_resultats:
        for i in range(taille):
            for j in range(taille):
                compteurs[i][j] += resultat[i][j]

    return compteurs


def calculer_probabilites(compteurs, taille, nb_runs):
    """
    Transformer les compteurs en probabilites (0 a 1).
    probabilite = compteur / nb_runs
    """
    probas = []
    for i in range(taille):
        ligne = []
        for j in range(taille):
            if nb_runs > 0:
                ligne.append(round(compteurs[i][j] / nb_runs, 3))
            else:
                ligne.append(0.0)
        probas.append(ligne)
    return probas


def calculer_surface_touchee(probas, taille, seuil):
    """
    Compter le nombre de cellules dont la probabilite depasse le seuil.
    """
    surface = 0
    for i in range(taille):
        for j in range(taille):
            if probas[i][j] >= seuil:
                surface += 1
    return surface

