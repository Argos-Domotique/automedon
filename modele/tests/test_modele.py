"""Ce que le modèle construit et les cotes qu’il publie."""

from dataclasses import replace
from itertools import combinations

import pytest

from mangeoire.commun import HORS_STRUCTURE
from mangeoire.cotes import cotes
from mangeoire.modele import construire
from parametres import MANGEOIRE, Lesque


@pytest.fixture(scope="module")
def modele():
    return construire(MANGEOIRE)


def _bornes(piece):
    b = piece.forme.BoundBox
    return tuple(round(v, 3) for v in (b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax))


def _tourner(bornes):
    """Un quart de tour autour de l’axe de la mangeoire."""
    x0, x1, y0, y1, z0, z1 = bornes
    return (-y1, -y0, x0, x1, z0, z1)


def _chevauchements(pieces):
    posees = [(p.nom, p.forme, p.forme.BoundBox) for p in pieces]
    return [(a, b) for (a, forme_a, boite_a), (b, forme_b, boite_b) in combinations(posees, 2)
            if boite_a.intersect(boite_b) and forme_a.common(forme_b).Volume > 1]


def test_24_cases_6_par_face_avec_chacune_sa_lesque(modele):
    assert len(modele.cases) == 24
    assert [sum(c.face == f for c in modele.cases) for f in (1, 2, 3, 4)] == [6, 6, 6, 6]
    lesques = modele.groupe("Lesques")
    assert len(lesques) == 24
    for case, lesque in zip(modele.cases, lesques):
        x0, x1, y0, y1, z0, z1 = _bornes(lesque)
        assert case.x0 < x0 and x1 < case.x1 and case.y0 < y0 and y1 < case.y1
        assert z0 == case.z0 == 1280 and z1 < case.z1 == 1650
        assert sorted((x1 - x0, y1 - y0, z1 - z0)) == [100, 360, 460]


def test_les_cases_sont_vides_de_toute_piece_sauf_leur_lesque(modele):
    """Le volume de chaque case, cloison déduite, est libre : rien n’y
    accroche la lesque qui tombe, ni dans la place de la trappe dessous."""
    import FreeCAD
    import Part

    autres = [(p.nom, p.forme) for p in modele.pieces if p.groupe not in HORS_STRUCTURE]
    for c in modele.cases:
        bas = c.z0 - MANGEOIRE.place_trappe
        libre = Part.makeBox(c.x1 - c.x0, c.y1 - c.y0, c.z1 - bas, FreeCAD.Vector(c.x0, c.y0, bas))
        for nom, forme in autres:
            if libre.BoundBox.intersect(forme.BoundBox):
                assert libre.common(forme).Volume < 1, (c, nom)


def test_les_rangees_sont_en_moulinet(modele):
    """Chaque face est la précédente tournée d’un quart de tour."""
    for face in (1, 2, 3):
        ici = [(c.x0, c.x1, c.y0, c.y1, c.z0, c.z1) for c in modele.cases if c.face == face]
        suivante = [(c.x0, c.x1, c.y0, c.y1, c.z0, c.z1) for c in modele.cases if c.face == face + 1]
        assert [_tourner(b) for b in ici] == suivante


def test_le_centre_fixe_fait_40_par_40(modele):
    bornes = [_bornes(p) for p in modele.groupe("Centre fixe")]
    assert (min(b[0] for b in bornes), max(b[1] for b in bornes)) == (-200, 200)
    assert (min(b[2] for b in bornes), max(b[3] for b in bornes)) == (-200, 200)
    assert cotes(MANGEOIRE)["centre_mm"] == 400


def test_aucune_piece_n_en_chevauche_une_autre(modele):
    assert _chevauchements(modele.pieces) == []


def test_tout_tient_dans_150_cm_et_le_bord_de_recharge_est_a_165_cm(modele):
    """Le timon se retire une fois la mangeoire en place."""
    b = modele.boite_englobante(sans=("Timon",))
    assert (b.XMin, b.XMax, b.YMin, b.YMax) == pytest.approx((-750, 750, -750, 750))
    for groupe in ("Parois", "Cases", "Centre fixe"):
        assert max(_bornes(p)[5] for p in modele.groupe(groupe)) == 1650, groupe


def test_les_parois_descendent_jusqu_a_la_place_de_la_trappe(modele):
    """Sous 113 cm, la paroi laisse place à l’ouverture pour la tête."""
    assert min(_bornes(p)[4] for p in modele.groupe("Parois")) == 1130


def test_chaque_piece_tient_a_une_autre(modele):
    """Aucune pièce ne flotte : hors foin et places réservées, toutes se touchent de proche en
    proche depuis le châssis."""
    restent = {p.nom: p.forme for p in modele.pieces if p.groupe not in HORS_STRUCTURE}
    a_voir = [restent.pop("Longeron 1")]
    while a_voir:
        a = a_voir.pop()
        for nom in [n for n, b in restent.items()
                    if a.BoundBox.intersect(b.BoundBox) and a.distToShape(b)[0] < 0.01]:
            a_voir.append(restent.pop(nom))
    assert list(restent) == []


def test_le_jeu_reel_autour_de_la_lesque_est_publie(modele):
    publie = cotes(MANGEOIRE)
    # 150 − 12 de cloison − 100 ; 500 − 460 ; 370 − 360.
    assert publie["jeu_mm"] == {"epaisseur": 38, "longueur": 40, "hauteur": 10}
    assert publie["lesque_mm"] == {"longueur": 460, "hauteur": 360, "epaisseur": 100}
    assert publie["lesque_a_mesurer"] is True
    assert publie["cases_par_face"] == 6 and publie["cases"] == 24
    assert publie["bord_recharge_mm"] == 1650 and publie["cote_mm"] == 1500
    # Et c’est bien celui des pièces dessinées.
    case, lesque = modele.cases[0], modele.groupe("Lesques")[0].forme.BoundBox
    assert (case.x1 - case.x0) - lesque.XLength == pytest.approx(38)
    assert (case.y1 - case.y0) - lesque.YLength == pytest.approx(40)
    assert (case.z1 - case.z0) - lesque.ZLength == pytest.approx(10)


@pytest.mark.parametrize("changements, nombre, pas", [
    ({"cases_par_face": 5}, 20, 180),  # la place rendue est partagée entre les cases
    ({"cases_par_face": 4}, 16, 225),
    ({"cases_par_face": 5, "lesque": Lesque(epaisseur=140)}, 20, 180),
    ({"lesque": Lesque(longueur=400, hauteur=300, epaisseur=80)}, 24, 150),
    ({"cote": 1800, "cases_par_face": 8}, 32, 150),
    ({"cote": 2200, "cases_par_face": 10}, 40, 160),
])
def test_d_autres_parametres_donnent_une_mangeoire_aussi_juste(changements, nombre, pas):
    p = replace(MANGEOIRE, **changements)
    m = construire(p)
    assert len(m.cases) == len(m.groupe("Lesques")) == nombre
    assert cotes(p)["pas_case_mm"] == pas
    assert _chevauchements(m.pieces) == []
    b = m.boite_englobante(sans=("Timon",))
    assert (b.XLength, b.YLength) == pytest.approx((p.cote, p.cote))
