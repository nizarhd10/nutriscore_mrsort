"""
validation_croisee.py - Le modèle appris se généralise-t-il à des produits non vus ?
====================================================================================

Initiative supplémentaire (section 3.6 du sujet). Validation croisée à 5 blocs,
stratifiée par label : on apprend sur 4/5 des produits, on mesure le taux de
classes identiques sur le 1/5 restant, et on recommence 5 fois.

    python validation_croisee.py 120     # 120 s max par PLNE de profils
"""

import sys
import random
import pandas as pd

import mrsort as M

import os
DOSSIER = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(DOSSIER, "..", "donnees", "base_produits.xlsx")


def blocs_stratifies(df, k=5, graine=2026):
    """Répartit les produits en k blocs, chaque label étant réparti équitablement."""
    rng = random.Random(graine)
    blocs = [[] for _ in range(k)]
    for label in M.CLASSES:
        idx = list(df.index[df[M.COL_LABEL] == label])
        rng.shuffle(idx)
        for i, j in enumerate(idx):
            blocs[i % k].append(j)
    return blocs


def valider(df, criteres, methode, lam, limite_s):
    blocs = blocs_stratifies(df)
    bien_test, n_test, bien_app, n_app = 0, 0, 0, 0
    for t in range(len(blocs)):
        test = df.loc[blocs[t]]
        app = df.drop(index=blocs[t])
        if methode == "poids_appris":
            profils = M.profils_medianes(app, criteres)
            poids, _ = M.apprendre_poids(app, criteres, profils, lam)
        else:
            poids = M.poids_points_max(criteres)
            profils, _ = M.apprendre_profils(app, criteres, poids, lam, limite_s=limite_s)
        for d, compteur in [(test, "test"), (app, "app")]:
            pred = M.affecter_base(d, criteres, poids, profils, lam)
            bien = sum(p == v for p, v in zip(pred, d[M.COL_LABEL]))
            if compteur == "test":
                bien_test, n_test = bien_test + bien, n_test + len(d)
            else:
                bien_app, n_app = bien_app + bien, n_app + len(d)
    return round(100 * bien_app / n_app, 1), round(100 * bien_test / n_test, 1)


if __name__ == "__main__":
    limite = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    df = pd.read_excel(BASE, sheet_name="Base_complete", dtype={"Code-barres": str})
    lignes = []
    for nom, crit in [("7", M.CRITERES_7), ("3", M.CRITERES_3)]:
        for methode in ["poids_appris", "profils_appris"]:
            for lam in [60, 70]:
                app, test = valider(df, crit, methode, lam, limite)
                lignes.append({"Critères": nom, "Méthode": methode, "lambda": lam / 100,
                               "Identiques apprentissage (%)": app, "Identiques test (%)": test})
                print(lignes[-1], flush=True)
    pd.DataFrame(lignes).to_excel(os.path.join(DOSSIER, "..", "resultats", "validation_croisee.xlsx"), index=False)
