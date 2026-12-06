"""
construire_interface.py  -  Fabrique la page web interface/interface_nutriscore.html
=====================================================================================

La page est UN SEUL fichier HTML : on double-clique dessus, elle s'ouvre dans le navigateur.
Ce programme prend le modèle de page (code/interface_modele.html) et y colle :
  - la liste des produits de la base (pour les choisir dans une liste),
  - les paramètres des modèles MR-Sort retenus (poids, profils, lambda),
  - les paramètres du SuperNutri-Score et leurs justifications.

Lancer seul :  python construire_interface.py     (utilise les résultats déjà calculés)
"""

import os
import json

import nutriscore as NS
import mrsort as M
import supernutriscore as SUPER

DOSSIER = os.path.dirname(os.path.abspath(__file__))

# Unités et noms affichés pour chaque critère
NOMS_AFFICHES = {
    "en": ("Énergie", "kJ"), "sa": ("Graisses saturées", "g"), "su": ("Sucres", "g"),
    "pr": ("Protéines", "g"), "fi": ("Fibres", "g"), "fr": ("Fruits, légumes, légumineuses, noix", "%"),
}


def description_modele(criteres, poids, profils, lam, sel_au_lieu_du_sodium=False, proteines_en_energie=False):
    """Prépare un modèle MR-Sort pour la page web (liste des critères + paramètres)."""
    liste = []
    for code, (_, sens) in criteres.items():
        if code == "so":
            nom, unite = ("Sel", "g") if sel_au_lieu_du_sodium else ("Sodium", "mg")
        elif code == "pe":
            nom, unite = "Protéines (en % de l'énergie)", "%"
        else:
            nom, unite = NOMS_AFFICHES[code]
        liste.append({"code": code, "nom": nom, "unite": unite, "sens": sens})
    return {"criteres": liste, "poids": dict(poids), "profils": [dict(p) for p in profils], "lam": lam}


def construire(fichier_base, modeles, meilleurs, fichier_sortie):
    """
    modeles   : dictionnaire des modèles appris (voir lancer_tout.py)
    meilleurs : {"7": nom du meilleur modèle à 7 critères, "3": idem pour 3 critères}
    """
    df = NS.lire_base(fichier_base)

    produits = []
    for _, r in df.iterrows():
        produits.append({
            "nom": r["Produit"], "marque": "" if str(r["Marque"]) == "nan" else r["Marque"],
            "label": r[NS.COL_LABEL],
            "energie": float(r[NS.COL_ENERGIE]), "gras": float(r[NS.COL_GRAS]),
            "sucres": float(r[NS.COL_SUCRES]), "sel": float(r[NS.COL_SEL]),
            "proteines": float(r[NS.COL_PROTEINES]), "fibres": float(r[NS.COL_FIBRES]),
            "fruits": float(r[NS.COL_FRUITS])})

    m7 = modeles[meilleurs["7"]]
    m3 = modeles[meilleurs["3"]]
    donnees = {
        "produits": produits,
        "modeles": {
            "m7": description_modele(M.CRITERES_7, m7["poids"], m7["profils"], m7["lambda"]),
            "m3": description_modele(M.CRITERES_3, m3["poids"], m3["profils"], m3["lambda"]),
            "super": description_modele(SUPER.CRITERES_SUPER, SUPER.POIDS, SUPER.PROFILS, SUPER.LAMBDA,
                                        sel_au_lieu_du_sodium=True),
        },
        "raisons": SUPER.RAISONS,
        "noms_modeles": {"m7": meilleurs["7"], "m3": meilleurs["3"]},
    }

    with open(os.path.join(DOSSIER, "interface_modele.html"), encoding="utf-8") as f:
        page = f.read()
    page = page.replace("/*DONNEES*/", "var DONNEES = " + json.dumps(donnees, ensure_ascii=False) + ";")
    os.makedirs(os.path.dirname(fichier_sortie), exist_ok=True)
    with open(fichier_sortie, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"  Page écrite : {os.path.relpath(fichier_sortie)}  ({len(produits)} produits)")


if __name__ == "__main__":
    # Reprend les paramètres appris et choisit les meilleurs modèles (comme lancer_tout.py)
    import pandas as pd
    chemin = os.path.join(DOSSIER, "..", "resultats")
    with open(os.path.join(chemin, "parametres_appris.json"), encoding="utf-8") as f:
        tous = json.load(f)
    synthese = pd.read_excel(os.path.join(chemin, "comparaison_modeles.xlsx"), sheet_name="Synthese")
    choix = {}
    for nom in ("7", "3"):
        sous = synthese[synthese["Critères"].astype(str) == nom].sort_values(
            ["Identiques (%)", "À une classe près (%)"], ascending=False)
        choix[nom] = sous.iloc[0]["Modèle"]
    construire(os.path.join(DOSSIER, "..", "donnees", "base_produits.xlsx"), tous, choix,
               os.path.join(DOSSIER, "..", "interface", "interface_nutriscore.html"))
