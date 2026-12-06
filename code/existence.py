"""
existence.py - Existe-t-il un modèle MR-Sort reproduisant EXACTEMENT le Nutri-Score ?
=====================================================================================

Questions 1 (7 critères) et 2 (3 critères) de la section 3.3 du sujet.

Deux outils :

1. Contradictions de dominance (argument simple, sans solveur).
   Si le produit a est au moins aussi bon que b sur TOUS les critères, tout
   modèle MR-Sort classe a au moins aussi haut que b (sa concordance avec
   chaque profil est au moins aussi grande). Si le Nutri-Score classe a plus
   bas que b, aucun MR-Sort ne peut reproduire les deux produits à la fois.
   -> une seule paire contradictoire suffit à répondre « non ».
   On en déduit aussi une borne : le plus grand ensemble de produits sans
   paire contradictoire majore le nombre de produits bien classés par
   n'importe quel MR-Sort.

2. Test de séparation par PLNE (quand il n'y a pas de contradiction).
   Un MR-Sort à 5 classes contient, pour chaque frontière (ex. A contre
   B, C, D, E), un MR-Sort à 2 classes avec les mêmes poids, le même lambda
   et le profil de cette frontière. Si AUCUN couple (poids, lambda, profil)
   ne sépare parfaitement les deux groupes d'une frontière, il n'existe pas
   de modèle exact. Poids et lambda réels (lambda entre 0,5 et 1),
   inégalité stricte écrite avec une marge eps documentée (annexe B.7).

Utilisation :
    python existence.py
"""

import sys
import os
import pandas as pd
import pulp

from mrsort import CRITERES_7, CRITERES_3, RANG, COL_LABEL, au_moins_aussi_bon, resoudre


# ---------------------------------------------------------------------------
# 1. Contradictions de dominance
# ---------------------------------------------------------------------------
def domine(pa, pb, criteres):
    """True si le produit pa est au moins aussi bon que pb sur tous les critères."""
    return all(au_moins_aussi_bon(pa[c], pb[c], s) for c, (_, s) in criteres.items())


def contradictions_dominance(df, criteres):
    """Paires (a, b) : a domine b mais le Nutri-Score classe a strictement plus bas que b."""
    perf = [{c: r[col] for c, (col, _) in criteres.items()} for _, r in df.iterrows()]
    rang = [RANG[l] for l in df[COL_LABEL]]
    paires = []
    for a in range(len(perf)):
        for b in range(len(perf)):
            if a != b and rang[a] < rang[b] and domine(perf[a], perf[b], criteres):
                paires.append((a, b))
    return paires


def borne_superieure(n, paires):
    """Plus grand nombre de produits gardés sans garder les deux produits d'une paire contradictoire."""
    if not paires:
        return n
    pb = pulp.LpProblem("borne", pulp.LpMaximize)
    garde = [pulp.LpVariable(f"g_{a}", cat="Binary") for a in range(n)]
    pb += pulp.lpSum(garde)
    for a, b in paires:
        pb += garde[a] + garde[b] <= 1
    resoudre(pb, 120)
    return int(round(pulp.value(pb.objective)))


# ---------------------------------------------------------------------------
# 2. Test de séparation d'une frontière (PLNE)
# ---------------------------------------------------------------------------
def separation_possible(df, criteres, k, eps=1e-3, limite_s=180, labels=None):
    """
    Frontière k : produits de rang >= k (« haut ») contre rang < k (« bas »),
    avec k = 5 pour A contre le reste, ..., k = 2 pour E contre le reste.
    Cherche w >= 0 (somme 1), lambda dans [0,5 ; 1] et un profil b tels que :
        tout produit « haut » franchit b : somme des w_j où il vaut au moins b_j >= lambda
        tout produit « bas » ne franchit pas : cette somme <= lambda - eps
    Renvoie (statut, nb_haut, nb_bas). « Infeasible » = aucune séparation : pas de modèle exact.
    """
    labels = list(df[COL_LABEL]) if labels is None else list(labels)
    n = len(df)
    haut = [RANG[l] >= k for l in labels]
    # performances normalisées en sens gain (1 = meilleure valeur de la base)
    x, ecart = {}, {}
    for c, (col, s) in criteres.items():
        v = list(df[col])
        lo, hi = min(v), max(v)
        g = [(u - lo) / (hi - lo) if s == "max" else (hi - u) / (hi - lo) for u in v]
        for a in range(n):
            x[a, c] = g[a]
        dist = sorted(set(g))
        ecart[c] = min(q - p for p, q in zip(dist, dist[1:])) / 2

    pb = pulp.LpProblem("separation", pulp.LpMinimize)
    w = {c: pulp.LpVariable(f"w_{c}", 0, 1) for c in criteres}
    lam = pulp.LpVariable("lam", 0.5, 1)
    b = {c: pulp.LpVariable(f"b_{c}", 0, 1.01) for c in criteres}
    pb += pulp.lpSum([])                      # simple test de faisabilité
    pb += pulp.lpSum(w.values()) == 1
    for a in range(n):
        d = {c: pulp.LpVariable(f"d_{a}_{c}", cat="Binary") for c in criteres}   # a vaut au moins b sur c
        cw = {c: pulp.LpVariable(f"cw_{a}_{c}", 0, 1) for c in criteres}       # = w_c * d_c
        for c in criteres:
            pb += x[a, c] - b[c] >= -1.02 * (1 - d[c])
            pb += b[c] - x[a, c] >= ecart[c] - 1.02 * d[c]
            pb += cw[c] <= w[c]
            pb += cw[c] <= d[c]
            pb += cw[c] >= w[c] - (1 - d[c])
        if haut[a]:
            pb += pulp.lpSum(cw.values()) >= lam
        else:
            pb += pulp.lpSum(cw.values()) <= lam - eps
    resoudre(pb, limite_s)
    return pulp.LpStatus[pb.status], sum(haut), n - sum(haut)


FRONTIERES = {5: "A | B C D E", 4: "A B | C D E", 3: "A B C | D E", 2: "A B C D | E"}


def lancer(base, sortie):
    """Lance les deux tests (dominance puis séparation) et écrit le fichier Excel."""
    os.makedirs(sortie, exist_ok=True)
    df = pd.read_excel(base, sheet_name="Base_complete", dtype={"Code-barres": str})

    lignes, details = [], []
    for nom, crit in [("7 critères", CRITERES_7), ("3 critères (en, so, fr)", CRITERES_3)]:
        paires = contradictions_dominance(df, crit)
        borne = borne_superieure(len(df), paires)
        lignes.append({"Modèle": nom, "Paires contradictoires": len(paires),
                       "Produits concernés": len({p for pr in paires for p in pr}),
                       "Max. bien classés (tout MR-Sort)": borne,
                       "Max. (%)": round(100 * borne / len(df), 1)})
        for a, b in paires:
            details.append({"Modèle": nom,
                            "Produit meilleur ou égal partout": df.loc[a, "Produit"],
                            "Son label": df.loc[a, COL_LABEL],
                            "Produit dominé": df.loc[b, "Produit"],
                            "Label du dominé": df.loc[b, COL_LABEL]})
        print(lignes[-1])

    # Test de séparation (PLNE) sur la base finale, pour chaque frontière entre deux classes
    separations = []
    for k in FRONTIERES:
        for eps in (1e-3,):
            statut, nh, nb = separation_possible(df, CRITERES_7, k, eps)
            separations.append({"Frontière": FRONTIERES[k], "eps": eps,
                                "Produits haut": nh, "Produits bas": nb, "Résultat PLNE": statut,
                                "Séparation parfaite possible": "oui" if statut == "Optimal" else
                                ("non" if statut == "Infeasible" else "indéterminé")})
            print(separations[-1])

    with pd.ExcelWriter(os.path.join(sortie, "existence_modele_exact.xlsx")) as w:
        pd.DataFrame(lignes).to_excel(w, sheet_name="Dominance", index=False)
        pd.DataFrame(details).to_excel(w, sheet_name="Paires_contradictoires", index=False)
        pd.DataFrame(separations).to_excel(w, sheet_name="Separation_7_criteres", index=False)


if __name__ == "__main__":
    dossier = os.path.dirname(os.path.abspath(__file__))
    lancer(os.path.join(dossier, "..", "donnees", "base_produits.xlsx"), os.path.join(dossier, "..", "resultats"))
