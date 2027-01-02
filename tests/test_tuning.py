import pytest

from mlops_projet.models.pipeline import MODELES, build_pipeline
from mlops_projet.models.tuning import GRILLES, rechercher


@pytest.mark.parametrize("model", MODELES)
def test_noms_de_la_grille(model):
    premiers = {nom: valeurs[0] for nom, valeurs in GRILLES[model].items()}
    build_pipeline(model).set_params(**premiers)  # échoue si un nom est faux


def test_meilleur_reglage_dans_la_grille(jeu):
    X, y = jeu
    recherche = rechercher("logreg", "standard", X, y)
    assert recherche.best_params_["modele__C"] in GRILLES["logreg"]["modele__C"]
