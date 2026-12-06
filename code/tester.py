"""
tester.py  -  Petits tests rapides (quelques secondes)
======================================================
    python tester.py

Vérifie trois choses :
  1. les deux exemples de calcul du sujet (figures 6 et 7) ;
  2. que les 147 plats de la base retrouvent le score d'Open Food Facts ;
  3. que les classes MR-Sort respectent l'ordre des profils.
"""
import os
import nutriscore as NS
import mrsort as M

DOSSIER = os.path.dirname(os.path.abspath(__file__))


def test_exemples_du_sujet():
    # Figure 6 : cruesly mélange de noix Quaker -> score 1, lettre B
    quaker = NS.calculer_nutriscore(1913, 2, 12, 0, 8.5, 10, 10.7)
    assert (quaker["N"], quaker["P"], quaker["score"], quaker["lettre"]) == (9, 8, 1, "B"), quaker
    # Figure 7 : Sésame Gerblé -> score 9, lettre C (protéines non comptées)
    gerble = NS.calculer_nutriscore(1961, 2, 17, 0.38, 10, 4.6, 0)
    assert (gerble["N"], gerble["P"], gerble["score"], gerble["lettre"]) == (11, 2, 9, "C"), gerble
    print("OK  exemples du sujet (Quaker : B, Gerblé : C)")


def test_base():
    df = NS.lire_base(os.path.join(DOSSIER, "..", "donnees", "base_produits.xlsx"))
    v = NS.verifier_base(df)
    assert v["Score identique"].all() and v["Lettre identique"].all()
    effectifs = df[NS.COL_LABEL].value_counts()
    assert len(df) >= 100 and all(effectifs[l] >= 20 for l in "ABCDE"), effectifs.to_dict()
    print(f"OK  base : {len(df)} plats, scores identiques à Open Food Facts, au moins 20 plats par lettre")


def test_ordre_des_profils():
    profils = [{"x": 1}, {"x": 2}, {"x": 3}, {"x": 4}]
    crit = {"x": ("x", "max")}
    poids = {"x": 100}
    classes = [M.affecter({"x": v}, crit, poids, profils, 60) for v in (0, 1, 2, 3, 4)]
    assert classes == ["E", "D", "C", "B", "A"], classes
    print("OK  MR-Sort : plus la valeur est haute, meilleure est la classe")


if __name__ == "__main__":
    test_exemples_du_sujet()
    test_base()
    test_ordre_des_profils()
    print("Tous les tests sont passés.")
