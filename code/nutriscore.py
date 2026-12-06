"""
nutriscore.py  -  PARTIE 1 : l'algorithme du Nutri-Score (version de mars 2025)
================================================================================

Ce fichier fait deux choses :
  1. calculer le score et la lettre (A à E) d'un aliment à partir de 7 valeurs ;
  2. vérifier, sur notre base Excel, que l'on retrouve bien le score d'Open Food Facts.

Pour le lancer seul :
    python nutriscore.py

--------------------------------------------------------------------------------
COMMENT ÇA MARCHE (en 4 étapes)
--------------------------------------------------------------------------------
  Étape 1. Chaque nutriment reçoit des points grâce à des seuils (tables du sujet).
  Étape 2. On additionne les points "mauvais"  -> N  (énergie, graisses saturées, sucres, sel)
           On additionne les points "bons"     -> P  (protéines, fibres, fruits et légumes)
  Étape 3. Score = N - P.     Plus le score est petit, meilleur est l'aliment.
  Étape 4. Le score donne la lettre :
              A : score <= 0      B : 1 à 2     C : 3 à 10     D : 11 à 18     E : 19 et plus

  Petite règle en plus : si N >= 11 et que l'aliment contient 80 % de fruits/légumes
  ou moins, les points de protéines ne sont PAS comptés.
"""

import os
import pandas as pd

# =============================================================================
# 1. LES TABLES DE POINTS (figures 2 et 3 du sujet)
# =============================================================================
# Règle de lecture : on gagne 1 point par seuil DÉPASSÉ (strictement).
# Exemple pour l'énergie : 300 kJ -> 0 point ; 400 kJ -> 1 point ; 700 kJ -> 2 points...

SEUILS_ENERGIE_KJ = [335, 670, 1005, 1340, 1675, 2010, 2345, 2680, 3015, 3350]    # 0 à 10 points
SEUILS_GRAS_SATURES_G = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]                             # 0 à 10 points
SEUILS_SUCRES_G = [3.4, 6.8, 10, 14, 17, 20, 24, 27, 31, 34, 37, 41, 44, 48, 51]    # 0 à 15 points
SEUILS_SEL_G = [0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0,
                2.2, 2.4, 2.6, 2.8, 3.0, 3.2, 3.4, 3.6, 3.8, 4.0]                   # 0 à 20 points
SEUILS_PROTEINES_G = [2.4, 4.8, 7.2, 9.6, 12, 14, 17]                               # 0 à 7 points
SEUILS_FIBRES_G = [3.0, 4.1, 5.2, 6.3, 7.4]                                         # 0 à 5 points

# Les fruits et légumes ont une table à part : 0, 1, 2 ou 5 points.
# Les bornes des 5 lettres : (score maximum, lettre)
BORNES_LETTRES = [(0, "A"), (2, "B"), (10, "C"), (18, "D")]    # au-delà de 18 : E


def compter_points(valeur, seuils):
    """Combien de seuils la valeur dépasse-t-elle ? C'est le nombre de points."""
    return sum(1 for seuil in seuils if valeur > seuil)


def points_fruits_legumes(pourcentage):
    """Points pour la part de fruits, légumes, légumineuses et noix (en %)."""
    if pourcentage > 80:
        return 5
    if pourcentage > 60:
        return 2
    if pourcentage > 40:
        return 1
    return 0


def lettre_depuis_score(score):
    """Transforme le score en lettre A, B, C, D ou E."""
    for score_max, lettre in BORNES_LETTRES:
        if score <= score_max:
            return lettre
    return "E"


# =============================================================================
# 2. LE CALCUL COMPLET POUR UN ALIMENT
# =============================================================================
def calculer_nutriscore(energie_kj, gras_satures_g, sucres_g, sel_g,
                        proteines_g, fibres_g, fruits_legumes_pct):
    """
    Calcule le Nutri-Score d'UN aliment (toutes les valeurs sont pour 100 g).

    Renvoie un dictionnaire avec le détail :
        les points de chaque nutriment, N, P, le score et la lettre.
    """
    # Étape 1 : les points de chaque nutriment
    pts_energie = compter_points(energie_kj, SEUILS_ENERGIE_KJ)
    pts_gras = compter_points(gras_satures_g, SEUILS_GRAS_SATURES_G)
    pts_sucres = compter_points(sucres_g, SEUILS_SUCRES_G)
    pts_sel = compter_points(sel_g, SEUILS_SEL_G)
    pts_proteines = compter_points(proteines_g, SEUILS_PROTEINES_G)
    pts_fibres = compter_points(fibres_g, SEUILS_FIBRES_G)
    pts_fruits = points_fruits_legumes(fruits_legumes_pct)

    # Étape 2 : N (les points "mauvais") et P (les points "bons")
    N = pts_energie + pts_gras + pts_sucres + pts_sel
    P = pts_fibres + pts_fruits

    # Petite règle : les protéines ne comptent pas si N >= 11 et fruits/légumes <= 80 %
    proteines_comptees = not (N >= 11 and fruits_legumes_pct <= 80)
    if proteines_comptees:
        P += pts_proteines

    # Étapes 3 et 4 : score puis lettre
    score = N - P
    return {
        "pts_energie": pts_energie, "pts_gras_satures": pts_gras,
        "pts_sucres": pts_sucres, "pts_sel": pts_sel,
        "pts_proteines": pts_proteines, "pts_fibres": pts_fibres,
        "pts_fruits": pts_fruits,
        "N": N, "P": P, "proteines_comptees": proteines_comptees,
        "score": score, "lettre": lettre_depuis_score(score),
    }


# =============================================================================
# 3. VÉRIFICATION SUR NOTRE BASE EXCEL
# =============================================================================
# Noms des colonnes de la base (ils sont utilisés par tous les fichiers du projet)
COL_ENERGIE = "Énergie (kJ/100g)"
COL_GRAS = "Acides gras saturés (g/100g)"
COL_SUCRES = "Sucres (g/100g)"
COL_SEL = "Sel (g/100g)"
COL_PROTEINES = "Protéines (g/100g)"
COL_FIBRES = "Fibres (g/100g)"
COL_FRUITS = "Fruits, légumes, légumineuses, noix (%)"
COL_LABEL = "Nutri-Score (label)"
COL_SCORE = "Nutri-Score (score)"


def lire_base(fichier_excel, feuille="Base_complete"):
    """Lit la base Excel (le code-barres est gardé en texte pour ne pas perdre de zéros)."""
    return pd.read_excel(fichier_excel, sheet_name=feuille, dtype={"Code-barres": str})


def verifier_base(df):
    """
    Recalcule le Nutri-Score de chaque produit et le compare à celui d'Open Food Facts.
    Renvoie la base avec les colonnes en plus : score recalculé, lettre recalculée, identique ou non.
    """
    resultats = []
    for _, produit in df.iterrows():
        resultats.append(calculer_nutriscore(
            produit[COL_ENERGIE], produit[COL_GRAS], produit[COL_SUCRES], produit[COL_SEL],
            produit[COL_PROTEINES], produit[COL_FIBRES], produit[COL_FRUITS]))
    calcul = pd.DataFrame(resultats, index=df.index)

    sortie = df.copy()
    for colonne in ["pts_energie", "pts_gras_satures", "pts_sucres", "pts_sel",
                    "pts_proteines", "pts_fibres", "pts_fruits", "N", "P"]:
        sortie[colonne] = calcul[colonne]
    sortie["Protéines comptées"] = calcul["proteines_comptees"].map({True: "oui", False: "non"})
    sortie["Score recalculé"] = calcul["score"]
    sortie["Lettre recalculée"] = calcul["lettre"]
    sortie["Score identique"] = sortie["Score recalculé"] == sortie[COL_SCORE]
    sortie["Lettre identique"] = sortie["Lettre recalculée"] == sortie[COL_LABEL]
    return sortie


def lancer_verification(fichier_base, dossier_resultats):
    """Vérifie la base, écrit un fichier Excel et affiche le résumé."""
    os.makedirs(dossier_resultats, exist_ok=True)
    verification = verifier_base(lire_base(fichier_base))
    n = len(verification)
    scores_ok = int(verification["Score identique"].sum())
    lettres_ok = int(verification["Lettre identique"].sum())

    resume = pd.DataFrame([{
        "Produits": n,
        "Scores identiques": scores_ok, "% scores": round(100 * scores_ok / n, 1),
        "Lettres identiques": lettres_ok, "% lettres": round(100 * lettres_ok / n, 1)}])
    with pd.ExcelWriter(os.path.join(dossier_resultats, "verification_nutriscore.xlsx")) as w:
        resume.to_excel(w, sheet_name="Resume", index=False)
        verification.to_excel(w, sheet_name="Detail", index=False)
    print(resume.to_string(index=False))
    return verification


if __name__ == "__main__":
    dossier = os.path.dirname(os.path.abspath(__file__))
    lancer_verification(os.path.join(dossier, "..", "donnees", "base_produits.xlsx"),
                        os.path.join(dossier, "..", "resultats"))
