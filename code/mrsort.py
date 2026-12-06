"""
mrsort.py - Modèle MR-Sort simple (sans veto) pour approcher le Nutri-Score
============================================================================

Projet « Transparence des algorithmes pour la décision » - Université Paris Dauphine-PSL.

Contenu :
  1. les critères (7 critères du sujet, ou les 3 critères énergie/sodium/fruits) ;
  2. l'affectation MR-Sort d'un produit (section 2 du sujet) ;
  3. MRSort_sept et MRSort_trois : lisent la base Excel, affectent chaque
     produit et écrivent un fichier Excel de résultats ;
  4. l'apprentissage des paramètres :
       - profils fixés (justifiés)  -> poids appris   (programme linéaire en nombres entiers)
       - poids fixés (justifiés)    -> profils appris (programme linéaire en nombres entiers)

Conventions :
  - Classes ordonnées C1 < C2 < C3 < C4 < C5 = E' < D' < C' < B' < A'.
  - Quatre profils limites b2, b3, b4, b5 : b5 sépare A' de B', b2 sépare D' de E'.
  - Poids en POURCENTAGES ENTIERS (somme = 100) et seuil lambda en pourcentage
    (60 ou 70). Une coalition « passe » si la somme de ses poids >= lambda.
    Avec des entiers, « < lambda » s'écrit simplement « <= lambda - 1 » :
    pas de marge epsilon à choisir, et les poids se lisent directement.
"""

import pandas as pd
import pulp

# pulp est la bibliothèque qui contient le solveur. Les versions récentes (4.x) ont changé :
# le projet a été écrit pour pulp 2.9.0.  Si besoin :  pip install pulp==2.9.0
try:
    pulp.LpVariable("essai", 0, 1, cat="Binary")
except TypeError:
    raise SystemExit("Mauvaise version de pulp. Tapez :  pip install pulp==2.9.0")


def resoudre(probleme, limite_s):
    """Résout un problème d'optimisation (HiGHS si disponible, sinon CBC) en limite_s secondes maximum."""
    if "HiGHS" in pulp.listSolvers(onlyAvailable=True):
        solveur = pulp.HiGHS(msg=False, timeLimit=limite_s)
    else:
        solveur = pulp.PULP_CBC_CMD(msg=False, timeLimit=limite_s)
    probleme.solve(solveur)

# ---------------------------------------------------------------------------
# 1. Critères et classes
# ---------------------------------------------------------------------------
CLASSES = ["E", "D", "C", "B", "A"]                  # C1 ... C5
RANG = {c: i + 1 for i, c in enumerate(CLASSES)}     # E -> 1, ..., A -> 5

# code : (colonne de la base Excel, sens)
CRITERES_7 = {
    "en": ("Énergie (kJ/100g)", "min"),
    "sa": ("Acides gras saturés (g/100g)", "min"),
    "su": ("Sucres (g/100g)", "min"),
    "so": ("Sodium (mg/100g)", "min"),
    "pr": ("Protéines (g/100g)", "max"),
    "fi": ("Fibres (g/100g)", "max"),
    "fr": ("Fruits, légumes, légumineuses, noix (%)", "max"),
}
CRITERES_3 = {k: CRITERES_7[k] for k in ["en", "so", "fr"]}

COL_LABEL = "Nutri-Score (label)"


# ---------------------------------------------------------------------------
# 2. Affectation MR-Sort
# ---------------------------------------------------------------------------
def au_moins_aussi_bon(valeur, profil, sens):
    """c_j(a, b) : 1 si le produit est au moins aussi bon que le profil sur le critère."""
    return valeur <= profil if sens == "min" else valeur >= profil


def concordance(produit, profil, criteres, poids):
    """Somme des poids (en %) des critères sur lesquels le produit vaut au moins le profil."""
    return sum(poids[c] for c, (_, sens) in criteres.items()
               if au_moins_aussi_bon(produit[c], profil[c], sens))


def affecter(produit, criteres, poids, profils, lam):
    """
    Règle du sujet : on cherche le meilleur profil franchi.
    profils = [b2, b3, b4, b5] (dictionnaires critère -> valeur).
    Franchir b5 donne A', sinon b4 donne B', ..., aucun profil franchi donne E'.
    """
    for i in range(3, -1, -1):                       # b5, b4, b3, b2
        if concordance(produit, profils[i], criteres, poids) >= lam:
            return CLASSES[i + 1]
    return "E"


def affecter_base(df, criteres, poids, profils, lam):
    """Affecte tous les produits d'un DataFrame ; renvoie la liste des classes."""
    resultat = []
    for _, ligne in df.iterrows():
        produit = {c: ligne[col] for c, (col, _) in criteres.items()}
        resultat.append(affecter(produit, criteres, poids, profils, lam))
    return resultat


def verifier_profils(profils, criteres):
    """Les profils doivent être ordonnés : b5 au moins aussi bon que b4, etc."""
    for i in range(3):
        for c, (_, sens) in criteres.items():
            if not au_moins_aussi_bon(profils[i + 1][c], profils[i][c], sens):
                raise ValueError(f"Profils non ordonnés sur le critère {c}")


# ---------------------------------------------------------------------------
# 3. Fonctions demandées par le sujet : Excel en entrée, Excel en sortie
# ---------------------------------------------------------------------------
def _mrsort_excel(criteres, fichier_entree, fichier_sortie, poids, profils, lam,
                  feuille="Base_complete", nom_modele="MR-Sort"):
    verifier_profils(profils, criteres)
    df = pd.read_excel(fichier_entree, sheet_name=feuille, dtype={"Code-barres": str})
    df["Classe MR-Sort"] = [c + "'" for c in affecter_base(df, criteres, poids, profils, lam)]
    df["Écart (classes)"] = [RANG[n] - RANG[m[0]] for n, m in zip(df[COL_LABEL], df["Classe MR-Sort"])]
    df["Identique au Nutri-Score"] = df["Écart (classes)"] == 0

    parametres = pd.DataFrame(
        [{"Critère": c, "Colonne": col, "Sens": sens, "Poids (%)": poids[c],
          "b2 (D'/E')": profils[0][c], "b3 (C'/D')": profils[1][c],
          "b4 (B'/C')": profils[2][c], "b5 (A'/B')": profils[3][c]}
         for c, (col, sens) in criteres.items()])
    parametres.loc[len(parametres)] = {"Critère": "lambda (%)", "Poids (%)": lam}

    with pd.ExcelWriter(fichier_sortie) as w:
        df.to_excel(w, sheet_name="Affectations", index=False)
        parametres.to_excel(w, sheet_name="Parametres", index=False)
        pd.crosstab(df[COL_LABEL], df["Classe MR-Sort"],
                    rownames=["Nutri-Score"], colnames=[nom_modele]).to_excel(w, sheet_name="Confusion")
    return df


def MRSort_sept(fichier_entree, fichier_sortie, poids, profils, lam, feuille="Base_complete"):
    """MR-Sort sur les 7 critères du Nutri-Score."""
    return _mrsort_excel(CRITERES_7, fichier_entree, fichier_sortie, poids, profils, lam,
                         feuille, "MR-Sort 7 critères")


def MRSort_trois(fichier_entree, fichier_sortie, poids, profils, lam, feuille="Base_complete"):
    """MR-Sort sur les 3 critères énergie, sodium, fruits/légumes."""
    return _mrsort_excel(CRITERES_3, fichier_entree, fichier_sortie, poids, profils, lam,
                         feuille, "MR-Sort 3 critères")


# ---------------------------------------------------------------------------
# 4a. Profils fixés : milieu des médianes des deux classes séparées
# ---------------------------------------------------------------------------
def _isotone(valeurs):
    """Rend une suite croissante (moyenne des valeurs qui violent l'ordre)."""
    blocs = [[v] for v in valeurs]
    i = 0
    while i < len(blocs) - 1:
        if sum(blocs[i]) / len(blocs[i]) > sum(blocs[i + 1]) / len(blocs[i + 1]):
            blocs[i] += blocs.pop(i + 1)
            i = max(i - 1, 0)
        else:
            i += 1
    return [sum(b) / len(b) for b in blocs for _ in b]


def profils_medianes(df, criteres):
    """
    Profil b_k sur un critère = milieu entre la médiane de la classe du dessous
    et la médiane de la classe du dessus (ex. b5 = milieu des médianes de A et B).
    Si l'ordre b2 <= b3 <= b4 <= b5 n'est pas respecté (critère qui ne varie pas
    dans le « bon » sens dans la base), on remplace les valeurs en conflit par
    leur moyenne : les profils restent ordonnés, comme l'exige MR-Sort.
    """
    med = df.groupby(COL_LABEL)[[col for col, _ in criteres.values()]].median()
    profils = [{} for _ in range(4)]
    for c, (col, sens) in criteres.items():
        milieux = [(med.loc[CLASSES[i], col] + med.loc[CLASSES[i + 1], col]) / 2 for i in range(4)]
        # sens « gain » : on travaille sur -valeur pour un critère à minimiser
        signe = -1 if sens == "min" else 1
        corriges = [signe * v for v in _isotone([signe * v for v in milieux])]
        for i in range(4):
            profils[i][c] = round(corriges[i], 3)
    return profils


# ---------------------------------------------------------------------------
# 4b. Poids fixés : proportionnels aux points maximum du Nutri-Score
# ---------------------------------------------------------------------------
POINTS_MAX = {"en": 10, "sa": 10, "su": 15, "so": 20, "pr": 7, "fi": 5, "fr": 5}


def poids_points_max(criteres):
    """
    Poids d'un critère = part de ses points maximum dans le Nutri-Score
    (énergie 10, AGS 10, sucres 15, sel 20, protéines 7, fibres 5, fruits 5),
    arrondie en pourcentages entiers de somme 100 (plus forts restes).
    """
    total = sum(POINTS_MAX[c] for c in criteres)
    brut = {c: 100 * POINTS_MAX[c] / total for c in criteres}
    poids = {c: int(brut[c]) for c in criteres}
    reste = 100 - sum(poids.values())
    for c in sorted(criteres, key=lambda c: brut[c] - poids[c], reverse=True)[:reste]:
        poids[c] += 1
    return poids


# ---------------------------------------------------------------------------
# 4c. Apprentissage des poids (profils fixés) - PLNE
# ---------------------------------------------------------------------------
def _performances(df, criteres):
    return [{c: ligne[col] for c, (col, _) in criteres.items()} for _, ligne in df.iterrows()]


def apprendre_poids(df, criteres, profils, lam, limite_s=60):
    """
    Maximise le nombre de produits bien classés.
    Variables : w_c entier (poids en %), z_a binaire (1 = produit a bien classé).
    Pour un produit de la classe C_k :
        - il doit franchir son profil bas  b_k     : somme des poids >= lambda
        - il ne doit pas franchir b_(k+1)          : somme des poids <= lambda - 1
    Si z_a = 0, la contrainte est désactivée (terme 100 * (1 - z_a)).
    """
    perf = _performances(df, criteres)
    rangs = [RANG[l] for l in df[COL_LABEL]]
    pb = pulp.LpProblem("poids", pulp.LpMaximize)
    w = {c: pulp.LpVariable(f"w_{c}", 0, 100, cat="Integer") for c in criteres}
    z = [pulp.LpVariable(f"z_{a}", cat="Binary") for a in range(len(perf))]
    pb += pulp.lpSum(z)
    pb += pulp.lpSum(w.values()) == 100

    def coalition(a, i):   # critères où le produit a vaut au moins le profil b_(i+2)
        return [c for c, (_, s) in criteres.items() if au_moins_aussi_bon(perf[a][c], profils[i][c], s)]

    for a, k in enumerate(rangs):
        if k >= 2:   # doit franchir b_k (indice k-2 dans la liste)
            pb += pulp.lpSum(w[c] for c in coalition(a, k - 2)) >= lam - 100 * (1 - z[a])
        if k <= 4:   # ne doit pas franchir b_(k+1) (indice k-1)
            pb += pulp.lpSum(w[c] for c in coalition(a, k - 1)) <= lam - 1 + 100 * (1 - z[a])
    resoudre(pb, limite_s)
    return {c: int(round(w[c].value())) for c in criteres}, pulp.LpStatus[pb.status]


# ---------------------------------------------------------------------------
# 4d. Apprentissage des profils (poids fixés) - PLNE
# ---------------------------------------------------------------------------
def apprendre_profils(df, criteres, poids, lam, limite_s=120):
    """
    Maximise le nombre de produits bien classés, poids et lambda fixés.
    On travaille en « sens gain » normalisé : x = valeur ramenée dans [0, 1],
    1 = meilleure valeur de la base (on inverse les critères à minimiser).
    Variables : b[i][c] dans [0 ; 1,01] (profil), d[a,i,c] binaire
    (1 = le produit a vaut au moins le profil i sur c), z_a binaire.
        d = 1  =>  x >= b        d = 0  =>  x <= b - eps
    eps = moitié du plus petit écart entre deux valeurs distinctes du critère :
    tout placement de profil entre deux valeurs reste possible (pas de perte).
    """
    perf = _performances(df, criteres)
    rangs = [RANG[l] for l in df[COL_LABEL]]
    n = len(perf)
    # normalisation en sens gain
    x, eps, bornes = {}, {}, {}
    for c, (_, s) in criteres.items():
        vals = [perf[a][c] for a in range(n)]
        lo, hi = min(vals), max(vals)
        g = [(v - lo) / (hi - lo) if s == "max" else (hi - v) / (hi - lo) for v in vals]
        for a in range(n):
            x[a, c] = g[a]
        distinctes = sorted(set(g))
        eps[c] = min(b - a for a, b in zip(distinctes, distinctes[1:])) / 2
        bornes[c] = (lo, hi, s)

    pb = pulp.LpProblem("profils", pulp.LpMaximize)
    b = [{c: pulp.LpVariable(f"b{i + 2}_{c}", 0, 1.01) for c in criteres} for i in range(4)]
    z = [pulp.LpVariable(f"z_{a}", cat="Binary") for a in range(n)]
    pb += pulp.lpSum(z)
    for i in range(3):                       # profils ordonnés
        for c in criteres:
            pb += b[i + 1][c] >= b[i][c]
    M = 1.02
    for a, k in enumerate(rangs):
        for i, doit_franchir in [(k - 2, True), (k - 1, False)]:
            if not 0 <= i <= 3:
                continue
            d = {c: pulp.LpVariable(f"d_{a}_{i}_{c}", cat="Binary") for c in criteres}
            for c in criteres:
                pb += x[a, c] - b[i][c] >= -M * (1 - d[c])
                pb += b[i][c] - x[a, c] >= eps[c] - M * d[c]
            somme = pulp.lpSum(poids[c] * d[c] for c in criteres)
            if doit_franchir:
                pb += somme >= lam - 100 * (1 - z[a])
            else:
                pb += somme <= lam - 1 + 100 * (1 - z[a])
    resoudre(pb, limite_s)
    statut = pulp.LpStatus[pb.status]
    # retour aux unités d'origine, avec une valeur « lisible » entre deux valeurs de la base
    profils = [{c: _valeur_lisible(b[i][c].value(), perf, c, bornes[c]) for c in criteres}
               for i in range(4)]
    return profils, statut


def _valeur_lisible(bn, perf, c, borne):
    """Convertit un profil normalisé en unité d'origine, arrondi sans changer les affectations."""
    lo, hi, s = borne
    valeurs = sorted(set(p[c] for p in perf))
    v = lo + bn * (hi - lo) if s == "max" else hi - bn * (hi - lo)
    tol = 1e-6 * (hi - lo)                  # tolérance numérique du solveur
    if s == "max":   # c = 1 si valeur >= profil ; produits franchissant : valeur >= v
        dessous = [u for u in valeurs if u < v - tol]
        dessus = [u for u in valeurs if u >= v - tol]
        a = dessous[-1] if dessous else lo - 1
        bb = dessus[0] if dessus else hi + 1
        ok = lambda t: a < t <= bb          # noqa: E731
    else:            # c = 1 si valeur <= profil
        dessous = [u for u in valeurs if u <= v + tol]
        dessus = [u for u in valeurs if u > v + tol]
        a = dessous[-1] if dessous else lo - 1
        bb = dessus[0] if dessus else hi + 1
        ok = lambda t: a <= t < bb          # noqa: E731
    milieu = (a + bb) / 2
    for dec in range(0, 5):
        t = round(milieu, dec) + 0.0          # + 0.0 : évite d'afficher « -0.0 »
        if ok(t):
            return t
    return milieu


# ---------------------------------------------------------------------------
# 5. Évaluation par rapport au Nutri-Score
# ---------------------------------------------------------------------------
def evaluer(vrais, predits):
    """% de classes identiques, % à une classe près, nb de produits trop optimistes / pessimistes."""
    ecarts = [RANG[p] - RANG[v] for v, p in zip(vrais, predits)]
    n = len(ecarts)
    return {
        "Identiques (%)": round(100 * sum(e == 0 for e in ecarts) / n, 1),
        "À une classe près (%)": round(100 * sum(abs(e) <= 1 for e in ecarts) / n, 1),
        "Plus favorable": sum(e > 0 for e in ecarts),
        "Moins favorable": sum(e < 0 for e in ecarts),
        "Bien classés": sum(e == 0 for e in ecarts),
    }
