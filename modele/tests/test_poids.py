"""Le poids à vide et chargé, et ce que les roues peuvent porter."""

import json
from dataclasses import replace

import pytest

from mangeoire.commun import HORS_STRUCTURE
from mangeoire.livrables import ecrire_livrables
from mangeoire.modele import construire
from mangeoire.poids import peser
from parametres import MANGEOIRE, ParametresIncoherents


@pytest.fixture(scope="module")
def modele():
    return construire(MANGEOIRE)


@pytest.fixture(scope="module")
def poids(modele):
    return peser(modele).publie()


def test_chargee_elle_ne_depasse_pas_350_kg(poids):
    assert poids["charge"] <= 350
    assert poids["maxi"] == 350


def test_le_poids_compte_tout(poids):
    """Matériaux, pièces du commerce, réserve : à vide ; et le foin en plus."""
    assert poids["charge"] == pytest.approx(poids["vide"] + poids["foin"], abs=1)
    parts = poids["materiaux"] + poids["commerce"] + poids["reserve"]
    assert poids["vide"] == pytest.approx(parts, abs=2)
    # 24 lesques de 46 × 36 × 10 cm à 120 kg/m³ : 24 × 0,01656 × 120.
    assert poids["foin"] == 48
    # 24 trappes d’un kilo, et 10 kg de panneau, batterie et boîtier.
    assert poids["reserve"] == 34
    # 4 roues de 4 kg et 10 kg de quincaillerie non dessinée.
    assert poids["commerce"] == 26


def test_chaque_piece_a_construire_pese(modele):
    """Retirer n’importe quelle pièce allège la mangeoire, sauf un pneu,
    compté avec sa jante, et les places réservées, comptées à part."""
    tout = peser(modele).charge
    for designation in {p.designation: p for p in modele.pieces}:
        pieces = [p for p in modele.pieces if p.designation == designation]
        reste = replace(modele, pieces=[p for p in modele.pieces if p.designation != designation])
        sans = peser(reste).charge
        if designation == "Pneu" or (pieces[0].groupe in HORS_STRUCTURE and pieces[0].groupe != "Lesques"):
            assert sans == pytest.approx(tout), designation
        else:
            assert sans < tout - 0.001, designation


def test_les_roues_portent_le_poids_avec_une_marge(poids):
    assert poids["roues_admissible"] == 4 * MANGEOIRE.charge_roue
    marge = poids["roues_admissible"] / poids["charge"] - 1
    assert poids["roues_marge_pourcent"] == pytest.approx(100 * marge, abs=1)
    assert poids["roues_marge_pourcent"] >= 50


@pytest.mark.parametrize("changements, attendus", [
    ({"cote": 2200, "cases_par_face": 10}, ("350 kg", "cote")),
    ({"reserve_energie": 60}, ("350 kg", "reserve_energie")),
    ({"charge_roue": 100}, ("charge_roue à au moins",)),
])
def test_trop_lourde_la_generation_est_refusee_sans_rien_ecrire(tmp_path, changements, attendus):
    with pytest.raises(ParametresIncoherents) as erreur:
        ecrire_livrables(tmp_path / "sortie", replace(MANGEOIRE, **changements))
    for attendu in attendus:
        assert attendu in str(erreur.value), erreur.value
    assert not (tmp_path / "sortie").exists()


def test_le_poids_est_publie(tmp_path, poids):
    ecrire_livrables(tmp_path)
    publie = json.loads((tmp_path / "cotes.json").read_text("utf-8"))["poids_kg"]
    assert publie == poids
