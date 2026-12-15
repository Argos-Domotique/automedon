"""Le catalogue de quincaillerie publié : une fiche et un modèle 3D par article
de la liste d’achat."""

import csv
import io
import json

import pytest

from lecture_glb import lire
from mangeoire import catalogue
from mangeoire.chiffrage import QUINCAILLERIE, RegleQuincaillerie, chiffrer
from mangeoire.livrables import ecrire_livrables
from mangeoire.prix import table_versionnee


@pytest.fixture(scope="module")
def dossier(tmp_path_factory):
    sortie = tmp_path_factory.mktemp("livrables")
    ecrire_livrables(sortie)
    return sortie


@pytest.fixture(scope="module")
def fiches(dossier):
    return json.loads((dossier / "catalogue.json").read_text("utf-8"))


def _quincaillerie(dossier) -> list[str]:
    lignes = csv.DictReader(io.StringIO((dossier / "pieces.csv").read_text("utf-8")), delimiter=";")
    return [l["reference"] for l in lignes if l["categorie"] == QUINCAILLERIE]


def test_chaque_article_de_quincaillerie_de_la_liste_a_une_fiche_et_une_seule(dossier, fiches):
    references = [f["reference"] for f in fiches]
    assert references == _quincaillerie(dossier)
    assert len(references) == len(set(references)) > 10


def test_une_fiche_donne_cotes_matiere_et_de_quoi_chercher_l_article_ailleurs(fiches):
    prix = table_versionnee()
    for f in fiches:
        for cle in ("designation", "matiere", "recherche"):
            assert f[cle], (f["reference"], cle)
        assert f["cotes"] and all(c["cote"] and c["valeur"] for c in f["cotes"])
        article = prix[f["reference"]]
        assert (f["article"], f["vendeur"], f["lien"]) == (article.article, article.vendeur, article.lien)
        assert article.vendeur not in f["recherche"]


@pytest.mark.parametrize("reference, norme", [
    ("BOULON-M10x140", "ISO 4014"), ("BOULON-M10x80", "DIN 931"), ("VIS-M10x30", "DIN 933"),
    ("ECROU-FREIN-M10", "DIN 985"), ("ECROU-FREIN-M16", "DIN 985"), ("RONDELLE-M10", "NF E 25-513"),
    ("RONDELLE-M16", "NF E 25-513"), ("ECROU-OREILLES-M10", "DIN 315"), ("GOUPILLE-BETA-2,5", "DIN 11024"),
    ("RIVET-4,8x10", "ISO 15983"),
])
def test_un_article_normalise_cite_sa_norme(fiches, reference, norme):
    fiche, = (f for f in fiches if f["reference"] == reference)
    assert norme in fiche["norme"]


def test_un_article_sans_norme_le_laisse_vide(fiches):
    assert {f["reference"] for f in fiches if not f["norme"]} == {
        "VIS-6x100", "VIS-5x80", "VIS-4x40", "VIS-4x30", "MASTIC-COLLE", "CLE-CARRE-7", "AEROSOL-GALVA",
        "HUILE-DE-LIN"}


# --- Les modèles 3D ---------------------------------------------------------


@pytest.fixture(scope="module")
def modeles(dossier):
    """Par article, l’étendue de son modèle (mm, y vers le haut) et son nombre de triangles."""
    document, _ = lire((dossier / "catalogue.glb").read_bytes())
    resultat = {}
    for n in document["scenes"][document["scene"]]["nodes"]:
        noeud = document["nodes"][n]
        mesh = document["meshes"][noeud["mesh"]]
        positions = document["accessors"][mesh["primitives"][0]["attributes"]["POSITION"]]
        etendue = [(b - a) * 1000 for a, b in zip(positions["min"], positions["max"])]
        resultat[noeud["extras"]["reference"]] = etendue, positions["count"] // 3
    return resultat


def test_chaque_fiche_a_son_modele_3d_plus_qu_une_boite(fiches, modeles):
    assert list(modeles) == [f["reference"] for f in fiches]
    assert all(triangles > 40 for _, triangles in modeles.values())


@pytest.mark.parametrize("reference, hauteur, largeur", [
    ("VIS-6x100", 100, 12),  # une tête fraisée compte dans la longueur
    ("VIS-4x30", 30, 8),
    ("VIS-M10x30", 36.4, 17),  # une tête hexagonale, non
    ("BOULON-M10x140", 146.4, 16),
    ("BOULON-M10x80", 86.4, 16),
    ("ECROU-FREIN-M10", 10, 17),
    ("ECROU-FREIN-M16", 16, 24),
    ("RONDELLE-M10", 2, 22),
    ("RONDELLE-M16", 3, 32),
    ("GOUPILLE-BETA-2,5", 53, 2.5),
    ("CLE-CARRE-7", 73, 13),
])
def test_un_modele_3d_est_aux_cotes_du_commerce(modeles, reference, hauteur, largeur):
    """Cotes relevées sur les pages des vendeurs, debout : hauteur, et plus petite largeur."""
    (x, y, z), _ = modeles[reference]
    assert (y, min(x, z)) == pytest.approx((hauteur, largeur), abs=0.3)


def test_un_article_absent_de_la_table_de_prix_garde_sa_fiche():
    """La liste le signale sans prix : le catalogue le décrit quand même, sans vendeur."""
    liste = chiffrer([], {}, [], [RegleQuincaillerie("Serrage", "ECROU-FREIN-M10", lambda pieces: 1)], [])
    fiche, = json.loads(catalogue.json_catalogue(catalogue.fiches(liste)))
    assert (fiche["reference"], fiche["vendeur"], fiche["lien"]) == ("ECROU-FREIN-M10", "", "")
    assert fiche["cotes"]
