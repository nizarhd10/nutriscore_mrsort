"""
lancer_tout.py  -  Lance TOUT le projet en une seule commande
==============================================================

    python lancer_tout.py                  # rapide : réutilise les paramètres déjà appris
    python lancer_tout.py --apprendre 240  # réapprend tout (240 s maximum par modèle, ~15 min)

Ce que fait ce fichier, dans l'ordre :
  1. PARTIE 1  : vérifie que notre Nutri-Score reproduit celui d'Open Food Facts
  2. PARTIE 2a : construit les modèles MR-Sort à 7 et 3 critères (lambda = 0,6 et 0,7),
                 compare leurs résultats au Nutri-Score
  3. PARTIE 2b : cherche s'il existe un MR-Sort qui reproduit EXACTEMENT le Nutri-Score
  4. PARTIE 2c : SuperNutri-Score et analyses de sensibilité
  5. INTERFACE : construit la page interface/interface_nutriscore.html

Tous les résultats sont écrits dans le dossier resultats/.
"""

import os
import sys
import json
import pandas as pd

import nutriscore
import mrsort as M
import supernutriscore
import construire_interface

DOSSIER = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(DOSSIER, "..", "donnees", "base_produits.xlsx")
RESULTATS = os.path.join(DOSSIER, "..", "resultats")
FICHIER_PARAMETRES = os.path.join(RESULTATS, "parametres_appris.json")

LAMBDAS = [60, 70]                                    # les deux seuils demandés (en %)
FAMILLES = {"7": M.CRITERES_7, "3": M.CRITERES_3}     # modèle à 7 critères / à 3 critères


# -----------------------------------------------------------------------------
# Apprentissage : 3 versions du modèle pour chaque famille et chaque lambda
# -----------------------------------------------------------------------------
def apprendre_tout(df, limite_profils):
    """
    Pour chaque famille (7 ou 3 critères) et chaque lambda, on construit 3 modèles :
      - "reference"      : profils = médianes, poids = points max du Nutri-Score (rien n'est appris)
      - "poids_appris"   : profils fixés (médianes), les POIDS sont appris
      - "profils_appris" : poids fixés (points max), les PROFILS sont appris
    """
    modeles = {}
    for nom, criteres in FAMILLES.items():
        profils_fixes = M.profils_medianes(df, criteres)
        poids_fixes = M.poids_points_max(criteres)
        for lam in LAMBDAS:
            modeles[f"{nom}_reference_{lam}"] = {
                "criteres": nom, "lambda": lam, "apprentissage": "aucun (référence)",
                "poids": poids_fixes, "profils": profils_fixes, "statut": "-"}

            poids, statut = M.apprendre_poids(df, criteres, profils_fixes, lam)
            modeles[f"{nom}_poids_appris_{lam}"] = {
                "criteres": nom, "lambda": lam, "apprentissage": "profils fixés, poids appris",
                "poids": poids, "profils": profils_fixes, "statut": statut}

            profils, statut = M.apprendre_profils(df, criteres, poids_fixes, lam, limite_s=limite_profils)
            modeles[f"{nom}_profils_appris_{lam}"] = {
                "criteres": nom, "lambda": lam, "apprentissage": "poids fixés, profils appris",
                "poids": poids_fixes, "profils": profils, "statut": statut}
            print(f"  appris : {nom} critères, lambda = {lam} %")
    return json.loads(json.dumps(modeles, default=float))     # numpy -> nombres simples


def evaluer_tout(df, modeles):
    """Applique chaque modèle à la base et le compare au Nutri-Score."""
    lignes = []
    affectations = df[["N°", "Produit", "Marque", M.COL_LABEL]].copy()
    for nom_modele, m in modeles.items():
        criteres = FAMILLES[m["criteres"]]
        classes = M.affecter_base(df, criteres, m["poids"], m["profils"], m["lambda"])
        affectations[nom_modele] = [c + "'" for c in classes]
        lignes.append({"Modèle": nom_modele, "Critères": m["criteres"],
                       "Apprentissage": m["apprentissage"], "lambda": m["lambda"] / 100,
                       **M.evaluer(df[M.COL_LABEL], classes), "Statut solveur": m["statut"]})
    return pd.DataFrame(lignes), affectations


def tableau_parametres(modeles):
    """Un tableau lisible avec les poids et les profils de chaque modèle."""
    lignes = []
    for nom_modele, m in modeles.items():
        for c in FAMILLES[m["criteres"]]:
            lignes.append({"Modèle": nom_modele, "Critère": c, "Poids (%)": m["poids"][c],
                           "b2 (D'/E')": m["profils"][0][c], "b3 (C'/D')": m["profils"][1][c],
                           "b4 (B'/C')": m["profils"][2][c], "b5 (A'/B')": m["profils"][3][c]})
    return pd.DataFrame(lignes)


def main():
    os.makedirs(RESULTATS, exist_ok=True)

    print("\n=== PARTIE 1 : vérification du Nutri-Score ===")
    nutriscore.lancer_verification(BASE, RESULTATS)

    print("\n=== PARTIE 2a : modèles MR-Sort à 7 et 3 critères ===")
    df = nutriscore.lire_base(BASE)
    if "--apprendre" in sys.argv:
        limite = int(sys.argv[sys.argv.index("--apprendre") + 1])
        modeles = apprendre_tout(df, limite)
        with open(FICHIER_PARAMETRES, "w", encoding="utf-8") as f:
            json.dump(modeles, f, ensure_ascii=False, indent=1)
    else:
        with open(FICHIER_PARAMETRES, encoding="utf-8") as f:
            modeles = json.load(f)

    comparaison, affectations = evaluer_tout(df, modeles)
    print(comparaison.drop(columns=["Statut solveur"]).to_string(index=False))
    with pd.ExcelWriter(os.path.join(RESULTATS, "comparaison_modeles.xlsx")) as w:
        comparaison.to_excel(w, sheet_name="Synthese", index=False)
        tableau_parametres(modeles).to_excel(w, sheet_name="Parametres", index=False)
        affectations.to_excel(w, sheet_name="Affectations", index=False)

    # On garde, pour chaque famille, le modèle qui reproduit le plus de labels.
    # Les fonctions MRSort_sept et MRSort_trois écrivent un fichier Excel avec les classes.
    meilleurs = {}
    for nom, fonction, fichier in [("7", M.MRSort_sept, "MRSort_sept_resultats.xlsx"),
                                   ("3", M.MRSort_trois, "MRSort_trois_resultats.xlsx")]:
        sous_tableau = comparaison[comparaison["Critères"] == nom].sort_values(
            ["Identiques (%)", "À une classe près (%)"], ascending=False)
        meilleur = sous_tableau.iloc[0]["Modèle"]
        m = modeles[meilleur]
        fonction(BASE, os.path.join(RESULTATS, fichier), m["poids"], m["profils"], m["lambda"])
        meilleurs[nom] = meilleur
        print(f"  Meilleur modèle à {nom} critères : {meilleur}  ->  {fichier}")

    print("\n=== PARTIE 2b : existe-t-il un MR-Sort exact ? (quelques minutes) ===")
    if "--sans-existence" not in sys.argv:
        import existence
        existence.lancer(BASE, RESULTATS)
    else:
        print("  (ignoré)")

    print("\n=== PARTIE 2c : SuperNutri-Score ===")
    supernutriscore.lancer(BASE, RESULTATS)

    print("\n=== INTERFACE ===")
    construire_interface.construire(BASE, modeles, meilleurs,
                                    os.path.join(DOSSIER, "..", "interface", "interface_nutriscore.html"))
    print("\nTerminé. Ouvrez interface/interface_nutriscore.html dans votre navigateur.")


if __name__ == "__main__":
    main()
