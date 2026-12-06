# Nutri-Score, MR-Sort et SuperNutri-Score

**Un modèle transparent pour noter les aliments**, testé sur 147 plats préparés réels issus d'Open Food Facts.

> Projet de groupe – M2 MIAGE, Université Paris Dauphine-PSL
> Cours : *Transparence des algorithmes pour la décision*

---

## 🎯 Objectif

Le Nutri-Score classe les aliments de A à E. Ce projet répond à trois questions :

1. **Peut-on recalculer exactement le Nutri-Score** à partir des valeurs nutritionnelles ?
2. **Peut-on le reproduire avec MR-Sort**, une méthode d'aide à la décision multicritère plus lisible ?
3. **Peut-on proposer notre propre modèle**, le *SuperNutri-Score*, et mesurer sa stabilité ?

## 🧰 Stack

`Python` · `pandas` · `openpyxl` · `PuLP` + solveur `HiGHS` (programmation linéaire en nombres entiers) · `HTML/JavaScript` (interface)

## 📊 Données

- **188 plats préparés** collectés sur [Open Food Facts](https://world.openfoodfacts.org/)
- **41 plats retirés**, la raison étant notée pour chacun : 32 avaient une donnée manquante, et 9 avaient un score calculé différent de celui d'Open Food Facts
- **Base finale : 147 plats**, soit 20 A, 20 B, 45 C, 39 D et 23 E

Fichier : [`donnees/base_produits.xlsx`](donnees/base_produits.xlsx), avec les feuilles `Base_complete`, `Base_initiale`, `Plats_exclus` et `Notes`.

## ✅ Résultats principaux

| Étape | Résultat |
|---|---|
| **Partie 1 – Nutri-Score recalculé** | **147 / 147** scores et lettres identiques à Open Food Facts |
| **MR-Sort, 7 critères** | 128 / 147 plats bien classés (**87,1 %**), 99,3 % à une classe près |
| **MR-Sort, 3 critères** | 115 / 147 plats bien classés (**78,2 %**), 99,3 % à une classe près |
| **Un MR-Sort exact existe-t-il ?** | **Non**, ce qui est prouvé par le solveur (voir `resultats/existence_modele_exact.xlsx`) |
| **SuperNutri-Score** | 54,4 % de lettres identiques au Nutri-Score, 97,3 % à une classe près (différent par choix) |
| **Sensibilité** | Stable pour de petites variations de poids (±5 %), sensible aux gros changements |

## 🗂️ Structure

```
├── code/
│   ├── nutriscore.py            # Partie 1 : algorithme du Nutri-Score et vérification
│   ├── mrsort.py                # MR-Sort à 7 et 3 critères, apprentissage des paramètres
│   ├── existence.py             # Existe-t-il un MR-Sort qui reproduit exactement le Nutri-Score ?
│   ├── supernutriscore.py       # Notre modèle et ses analyses de sensibilité
│   ├── validation_croisee.py    # Le modèle appris fonctionne-t-il sur des plats jamais vus ?
│   ├── construire_interface.py  # Génère la page web
│   ├── lancer_tout.py           # Lance tout le projet en une commande
│   └── tester.py                # Tests rapides
├── donnees/                     # Base de 147 plats (Open Food Facts)
├── resultats/                   # Fichiers Excel et JSON produits
├── interface/                   # Interface web (aucune installation nécessaire)
└── requirements.txt
```

## ▶️ Lancer le projet

```bash
pip install -r requirements.txt
cd code
python tester.py                         # tests rapides
python lancer_tout.py --sans-existence   # tout relancer (~1 min)
python lancer_tout.py                    # avec le test d'existence (quelques minutes)
```

**Interface :** ouvrir `interface/interface_nutriscore.html` dans un navigateur, sans aucune installation.

## 👥 Équipe

Projet réalisé en groupe :
- **Nizar Hafid** : Partie 1 (algorithme du Nutri-Score et vérification sur la base)
- *[Prénom Nom]* : …
- *[Prénom Nom]* : …

## 📄 Licence des données

Les données proviennent d'Open Food Facts et sont sous licence [ODbL](https://opendatacommons.org/licenses/odbl/1-0/).
