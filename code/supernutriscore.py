"""
supernutriscore.py  -  PARTIE 2 : le SuperNutri-Score (section 3.4 du sujet)
============================================================================

Ici on ne cherche PLUS à copier le Nutri-Score : on propose NOTRE modèle MR-Sort,
avec des choix que l'on peut expliquer.  Il peut donc donner des lettres différentes.

Ce fichier contient :
  1. les paramètres du modèle et les raisons de chaque choix ;
  2. le calcul de la classe (A' à E') pour chaque produit ;
  3. la comparaison avec le Nutri-Score ;
  4. les deux analyses de sensibilité demandées (poids, puis profils) ;
  5. un test sur la base d'un autre groupe.

--------------------------------------------------------------------------------
L'IDÉE EN DEUX PHRASES
--------------------------------------------------------------------------------
  On compare chaque produit à 4 "produits de référence" (les profils b2 à b5).
  Un produit passe un profil si, sur des critères qui pèsent au moins 57,5 % du total,
  il est au moins aussi bon que ce profil. Ce modèle est "non compensatoire" :
  un très bon score en fibres ne peut pas cacher un excès de sel.

--------------------------------------------------------------------------------
LES 7 CRITÈRES (pour 100 g)
--------------------------------------------------------------------------------
  énergie (kJ), graisses saturées (g), sucres (g), sel (g)      -> à MINIMISER
  protéines (en % de l'énergie), fibres (g), fruits/légumes (%) -> à MAXIMISER
  (Les protéines sont exprimées en % de l'énergie, comme les allégations européennes.)

--------------------------------------------------------------------------------
LES CLASSES
--------------------------------------------------------------------------------
  A' très bon choix    B' bon choix    C' correct, avec modération
  D' peu favorable     E' à limiter
"""

import os
import random
import pandas as pd

import mrsort as M
from nutriscore import (COL_ENERGIE, COL_GRAS, COL_SUCRES, COL_SEL, COL_PROTEINES,
                        COL_FIBRES, COL_FRUITS, COL_LABEL, lire_base)

# =============================================================================
# 1. LES PARAMÈTRES DU MODÈLE
# =============================================================================
COL_PROT_ENERGIE = "Protéines (% énergie)"
KJ_PAR_GRAMME_DE_PROTEINES = 17            # 1 g de protéines = 17 kJ (règlement européen)

# code : (colonne de la base, sens)
CRITERES_SUPER = {
    "en": (COL_ENERGIE, "min"),
    "sa": (COL_GRAS, "min"),
    "su": (COL_SUCRES, "min"),
    "so": (COL_SEL, "min"),
    "pe": (COL_PROT_ENERGIE, "max"),
    "fi": (COL_FIBRES, "max"),
    "fr": (COL_FRUITS, "max"),
}
NOMS = {"en": "énergie", "sa": "graisses saturées", "su": "sucres", "so": "sel",
        "pe": "protéines", "fi": "fibres", "fr": "fruits/légumes"}

# Poids en % (leur somme fait 100)
POIDS = {"en": 10, "sa": 15, "su": 15, "so": 20, "pe": 10, "fi": 15, "fr": 15}

# Les 4 profils [b2, b3, b4, b5] : b5 sépare A' de B', b2 sépare D' de E'
PROFILS = [
    {"en": 1150, "sa": 5.0, "su": 22.5, "so": 1.5, "pe": 4,  "fi": 0.75, "fr": 20},   # b2
    {"en": 940,  "sa": 3.5, "su": 17.0, "so": 1.1, "pe": 8,  "fi": 1.5,  "fr": 40},   # b3
    {"en": 670,  "sa": 2.5, "su": 11.0, "so": 0.7, "pe": 12, "fi": 3.0,  "fr": 60},   # b4
    {"en": 335,  "sa": 1.5, "su": 5.0,  "so": 0.3, "pe": 20, "fi": 6.0,  "fr": 80},   # b5
]

# Seuil majoritaire en %. 57,5 % = "au moins 60 % du poids" mais sans produit pile sur le seuil
# (les poids sont des multiples de 5, donc les sommes aussi : aucune somme ne vaut 57,5).
LAMBDA = 57.5

RAISONS = {
    "Poids": "Le sel pèse le plus (20 %) : l'excès de sel est un enjeu majeur de santé publique. "
             "Graisses saturées, sucres, fibres et fruits/légumes : 15 % chacun. "
             "Énergie et protéines : 10 % (l'énergie est déjà reflétée par les autres critères). "
             "Les critères à limiter pèsent 60 %, les critères favorables 40 %.",
    "Seuil lambda": "On veut une majorité forte : aucun critère seul (20 % au plus) ne peut décider. "
                    "57,5 % revient à exiger 60 % du poids, sans cas limite.",
    "Sel": "b5 = 0,3 g (allégation européenne « faible en sodium ») ; b2 = 1,5 g (seuil rouge britannique) ; "
           "b4 et b3 en interpolant.",
    "Graisses saturées": "b5 = 1,5 g (« faible en graisses saturées ») ; b2 = 5 g (seuil rouge britannique).",
    "Sucres": "b5 = 5 g (« faible en sucres ») ; b2 = 22,5 g (seuil rouge britannique) ; b4 et b3 en interpolant.",
    "Énergie": "b3 = 940 kJ et b2 = 1150 kJ : fourchette « aliment très énergétique » du Code européen contre le cancer ; "
               "b4 = 670 et b5 = 335 kJ reprennent des paliers du Nutri-Score.",
    "Protéines": "En % de l'énergie : b5 = 20 % (« riche en protéines »), b4 = 12 % (« source de protéines »), "
                 "b3 = 8 % et b2 = 4 %.",
    "Fibres": "b5 = 6 g (« riche en fibres »), b4 = 3 g (« source de fibres »), b3 et b2 : on divise par 2.",
    "Fruits/légumes": "b5 = 80 %, b4 = 60 %, b3 = 40 % : paliers du Nutri-Score ; b2 = 20 %.",
}


# =============================================================================
# 2. LE CALCUL
# =============================================================================
def preparer(df):
    """Ajoute la colonne « Protéines (% énergie) » (= protéines x 17 kJ / énergie x 100)."""
    df = df.copy()
    df[COL_PROT_ENERGIE] = df[COL_PROTEINES] * KJ_PAR_GRAMME_DE_PROTEINES / df[COL_ENERGIE] * 100
    return df


def classer(df, poids=None, profils=None, lam=None):
    """Renvoie la liste des lettres (A à E) du SuperNutri-Score pour chaque produit."""
    poids = POIDS if poids is None else poids
    profils = PROFILS if profils is None else profils
    lam = LAMBDA if lam is None else lam
    return M.affecter_base(preparer(df), CRITERES_SUPER, poids, profils, lam)


def expliquer(produit, poids=None, profils=None, lam=None):
    """
    Phrase qui explique la classe d'UN produit (produit = ligne de la base préparée).
    Exemple : « franchit b4 (poids 75 % >= 57,5 %), ne franchit pas b5 (poids 45 %) ».
    """
    poids = POIDS if poids is None else poids
    profils = PROFILS if profils is None else profils
    lam = LAMBDA if lam is None else lam
    valeurs = {c: produit[col] for c, (col, _) in CRITERES_SUPER.items()}
    morceaux = []
    for i in (3, 2, 1, 0):                                  # b5, b4, b3, b2
        total = M.concordance(valeurs, profils[i], CRITERES_SUPER, poids)
        if total >= lam:
            morceaux.append(f"franchit b{i + 2} (poids {total:g} % >= {lam:g} %)")
            break
        morceaux.append(f"ne franchit pas b{i + 2} (poids {total:g} % < {lam:g} %)")
    return ", ".join(morceaux)


def appliquer(df, fichier_sortie=None):
    """Classe tous les produits, compare au Nutri-Score et écrit un fichier Excel."""
    base = preparer(df)
    classes = M.affecter_base(base, CRITERES_SUPER, POIDS, PROFILS, LAMBDA)
    sortie = df[["Produit", "Marque", COL_LABEL]].copy()
    sortie["Classe SuperNutri-Score"] = [c + "'" for c in classes]
    sortie["Écart (classes)"] = [M.RANG[c] - M.RANG[v] for c, v in zip(classes, df[COL_LABEL])]
    sortie["Explication"] = [expliquer(ligne) for _, ligne in base.iterrows()]
    if fichier_sortie:
        sortie.to_excel(fichier_sortie, index=False)
    return sortie


# =============================================================================
# 3. COMPARAISON AVEC LE NUTRI-SCORE
# =============================================================================
def comparer_au_nutriscore(df):
    """Renvoie (indicateurs, matrice de confusion, produits qui s'écartent d'au moins 2 classes)."""
    classes = classer(df)
    indicateurs = M.evaluer(df[COL_LABEL], classes)
    confusion = pd.crosstab(df[COL_LABEL], pd.Series([c + "'" for c in classes], index=df.index),
                            rownames=["Nutri-Score"], colnames=["SuperNutri-Score"])
    gros = df[["Produit", COL_LABEL]].copy()
    gros["SuperNutri-Score"] = [c + "'" for c in classes]
    gros["Écart"] = [M.RANG[c] - M.RANG[v] for c, v in zip(classes, df[COL_LABEL])]
    gros = gros[gros["Écart"].abs() >= 2].sort_values("Écart")
    return indicateurs, confusion, gros


# =============================================================================
# 4. ANALYSES DE SENSIBILITÉ (section 3.4 du sujet)
# =============================================================================
def sensibilite_poids(df, amplitudes=(5, 10, 20, 30), tirages=500, graine=2026):
    """
    On change légèrement les poids au hasard (de +-5 %, +-10 %... de leur valeur),
    puis on les remet à somme 100 (les poids restent donc >= 0 et leur somme reste 100).
    On mesure le % de produits qui changent de catégorie.
    """
    base = preparer(df)
    reference = M.affecter_base(base, CRITERES_SUPER, POIDS, PROFILS, LAMBDA)
    hasard = random.Random(graine)
    lignes = []
    for amplitude in amplitudes:
        pourcentages = []
        for _ in range(tirages):
            nouveaux = {c: p * (1 + hasard.uniform(-amplitude, amplitude) / 100) for c, p in POIDS.items()}
            total = sum(nouveaux.values())
            nouveaux = {c: 100 * p / total for c, p in nouveaux.items()}
            classes = M.affecter_base(base, CRITERES_SUPER, nouveaux, PROFILS, LAMBDA)
            changes = sum(a != b for a, b in zip(classes, reference))
            pourcentages.append(100 * changes / len(df))
        pourcentages.sort()
        lignes.append({"Variation des poids": f"± {amplitude} %", "Tirages": tirages,
                       "% moyen de produits qui changent": round(sum(pourcentages) / tirages, 2),
                       "% au pire (95e centile)": round(pourcentages[int(0.95 * tirages) - 1], 2),
                       "% maximum": round(pourcentages[-1], 2)})
    return pd.DataFrame(lignes)


def sensibilite_un_poids(df, deplacement=5):
    """
    Effet critère par critère : on augmente ou on diminue le poids d'UN critère de 5 points,
    les autres poids sont réduits (ou augmentés) proportionnellement pour garder une somme de 100.
    """
    base = preparer(df)
    reference = M.affecter_base(base, CRITERES_SUPER, POIDS, PROFILS, LAMBDA)
    lignes = []
    for critere in CRITERES_SUPER:
        for signe in (-1, +1):
            nouveaux = dict(POIDS)
            nouveaux[critere] = POIDS[critere] + signe * deplacement
            autres_total = sum(p for c, p in POIDS.items() if c != critere)
            for c in POIDS:
                if c != critere:
                    nouveaux[c] = POIDS[c] - signe * deplacement * POIDS[c] / autres_total
            classes = M.affecter_base(base, CRITERES_SUPER, nouveaux, PROFILS, LAMBDA)
            changes = sum(a != b for a, b in zip(classes, reference))
            lignes.append({"Critère modifié": NOMS[critere],
                           "Variation de son poids": f"{signe * deplacement:+d} points",
                           "Produits qui changent": changes,
                           "% de produits qui changent": round(100 * changes / len(df), 2)})
    return pd.DataFrame(lignes)


def decaler_profils(profils, decalage_pct):
    """
    Rend les profils plus exigeants (décalage > 0) ou plus souples (< 0) de X %.
    Pour un critère à minimiser, "plus exigeant" = une valeur plus basse.
    Tous les profils bougent du même pourcentage : leur ORDRE est donc préservé.
    """
    facteur = decalage_pct / 100
    nouveaux = []
    for profil in profils:
        nouveau = {}
        for c, valeur in profil.items():
            sens = CRITERES_SUPER[c][1]
            nouveau[c] = valeur * (1 - facteur) if sens == "min" else valeur * (1 + facteur)
        nouveaux.append(nouveau)
    return nouveaux


def sensibilite_profils(df, decalages=(-10, -5, 5, 10)):
    """
    On décale les valeurs des profils (plus exigeants / plus souples) et on regarde
    quels produits changent de classe. Renvoie (résumé, liste des produits concernés).
    """
    base = preparer(df)
    reference = M.affecter_base(base, CRITERES_SUPER, POIDS, PROFILS, LAMBDA)
    resume, details = [], []
    for decalage in decalages:
        classes = M.affecter_base(base, CRITERES_SUPER, POIDS, decaler_profils(PROFILS, decalage), LAMBDA)
        for i, (avant, apres) in enumerate(zip(reference, classes)):
            if avant != apres:
                details.append({"Décalage des profils": f"{decalage:+d} %", "Produit": df["Produit"].iloc[i],
                                "Classe de référence": avant + "'", "Nouvelle classe": apres + "'"})
        changes = sum(a != b for a, b in zip(classes, reference))
        resume.append({"Décalage des profils": f"{decalage:+d} % ({'plus exigeant' if decalage > 0 else 'plus souple'})",
                       "Produits qui changent": changes,
                       "% de produits qui changent": round(100 * changes / len(df), 2)})
    return pd.DataFrame(resume), pd.DataFrame(details)


# =============================================================================
# 5. TEST SUR LA BASE D'UN AUTRE GROUPE
# =============================================================================
def tester_autre_base(fichier_autre_groupe, feuille="Base_complete", fichier_sortie=None):
    """
    Applique notre SuperNutri-Score (paramètres INCHANGÉS) à la base d'un autre groupe.
    Le fichier doit avoir les mêmes colonnes que notre base. Renvoie (résultats, indicateurs).
    """
    autre = lire_base(fichier_autre_groupe, feuille)
    resultats = appliquer(autre, fichier_sortie)
    indicateurs = M.evaluer(autre[COL_LABEL], classer(autre))
    return resultats, indicateurs


# =============================================================================
# 6. TOUT LANCER
# =============================================================================
def lancer(fichier_base, dossier_resultats):
    """Calcule tout le SuperNutri-Score et écrit les fichiers Excel."""
    os.makedirs(dossier_resultats, exist_ok=True)
    df = lire_base(fichier_base)

    produits = appliquer(df)
    indicateurs, confusion, gros_ecarts = comparer_au_nutriscore(df)
    s_poids = sensibilite_poids(df)
    s_un_poids = sensibilite_un_poids(df)
    s_profils, s_profils_detail = sensibilite_profils(df)

    parametres = pd.DataFrame(
        [{"Critère": NOMS[c], "Sens": CRITERES_SUPER[c][1], "Poids (%)": POIDS[c],
          "b2 (D'/E')": PROFILS[0][c], "b3 (C'/D')": PROFILS[1][c],
          "b4 (B'/C')": PROFILS[2][c], "b5 (A'/B')": PROFILS[3][c],
          "Raison": RAISONS[{"en": "Énergie", "sa": "Graisses saturées", "su": "Sucres", "so": "Sel",
                             "pe": "Protéines", "fi": "Fibres", "fr": "Fruits/légumes"}[c]]}
         for c in CRITERES_SUPER] +
        [{"Critère": "lambda (seuil majoritaire, %)", "Poids (%)": LAMBDA, "Raison": RAISONS["Seuil lambda"]},
         {"Critère": "Poids : explication", "Raison": RAISONS["Poids"]}])

    with pd.ExcelWriter(os.path.join(dossier_resultats, "SuperNutriScore.xlsx")) as w:
        produits.to_excel(w, sheet_name="Produits", index=False)
        parametres.to_excel(w, sheet_name="Parametres", index=False)
        confusion.to_excel(w, sheet_name="Confusion_vs_NutriScore")
        pd.DataFrame([indicateurs]).to_excel(w, sheet_name="Indicateurs", index=False)
        gros_ecarts.to_excel(w, sheet_name="Gros_ecarts", index=False)
    with pd.ExcelWriter(os.path.join(dossier_resultats, "SuperNutriScore_sensibilite.xlsx")) as w:
        s_poids.to_excel(w, sheet_name="Poids_hasard", index=False)
        s_un_poids.to_excel(w, sheet_name="Un_poids_a_la_fois", index=False)
        s_profils.to_excel(w, sheet_name="Profils_resume", index=False)
        s_profils_detail.to_excel(w, sheet_name="Profils_produits", index=False)

    print("SuperNutri-Score contre Nutri-Score :", indicateurs)
    print(confusion)
    print(s_poids.to_string(index=False))
    print(s_profils.to_string(index=False))
    return {"indicateurs": indicateurs, "confusion": confusion, "poids": s_poids, "profils": s_profils}


if __name__ == "__main__":
    dossier = os.path.dirname(os.path.abspath(__file__))
    lancer(os.path.join(dossier, "..", "donnees", "base_produits.xlsx"),
           os.path.join(dossier, "..", "resultats"))
