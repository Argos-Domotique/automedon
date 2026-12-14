"""La vue 3D publiée sur le site."""

from dataclasses import replace

import pytest

from lecture_glb import lire
from mangeoire.cotes import cotes
from mangeoire.export import glb
from mangeoire.modele import construire
from parametres import MANGEOIRE, Lesque


@pytest.fixture(scope="module")
def modele():
    return construire(MANGEOIRE)


@pytest.fixture(scope="module")
def document(modele):
    return lire(glb(modele))[0]


def test_un_noeud_par_groupe_et_par_piece(modele, document):
    scene = document["scenes"][document["scene"]]
    racines = [document["nodes"][i] for i in scene["nodes"]]
    assert [n["name"] for n in racines] == ["Châssis", "Parois", "Centre fixe", "Cases", "Lesques"]
    for racine in racines:
        enfants = [document["nodes"][i]["name"] for i in racine["children"]]
        assert enfants == [p.nom for p in modele.groupe(racine["name"])]


def test_chaque_piece_porte_ses_donnees(document):
    cloison = next(n for n in document["nodes"] if n["name"] == "Cloison face 1 1")
    assert cloison["extras"] == {"designation": "Cloison", "section": "Contreplaqué 12 mm, 500 × 370",
                                 "materiau": "Contreplaqué extérieur", "longueur_mm": 500}


def test_en_metres_y_vers_le_haut(document):
    hauts = [document["accessors"][document["meshes"][n["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
             ["max"][1] + n["translation"][1] for n in document["nodes"] if "mesh" in n]
    assert max(hauts) == pytest.approx(1.65, abs=1e-4)


def test_la_scene_publie_les_cotes(document):
    assert document["scenes"][0]["extras"] == cotes(MANGEOIRE)


def test_un_materiau_sans_rendu_est_refuse(modele):
    piece = replace(modele.pieces[0], materiau="Bois flotté")
    with pytest.raises(KeyError, match="MATERIAUX"):
        glb(replace(modele, pieces=[piece, *modele.pieces[1:]]))


@pytest.mark.parametrize("changements, lesques", [
    ({"cases_par_face": 5}, 20), ({"lesque": Lesque(epaisseur=120)}, 24)])
def test_changer_un_seul_parametre_change_la_vue_3d(modele, changements, lesques):
    octets = glb(construire(replace(MANGEOIRE, **changements)))
    assert octets != glb(modele)
    noeuds = lire(octets)[0]["nodes"]
    assert sum(n.get("extras", {}).get("designation") == "Lesque" for n in noeuds) == lesques
