"""Des cotes qui ne tiennent pas ensemble sont refusées, avec ce qu’il faut
corriger."""

from dataclasses import replace

import pytest

from parametres import MANGEOIRE, Lesque, ParametresIncoherents


def _refus(**changements) -> str:
    with pytest.raises(ParametresIncoherents) as erreur:
        replace(MANGEOIRE, **changements)
    return str(erreur.value)


def test_les_cotes_de_depart_sont_celles_de_la_spec():
    p = MANGEOIRE
    assert (p.lesque.longueur, p.lesque.hauteur, p.lesque.epaisseur) == (460, 360, 100)
    assert p.lesque.a_mesurer
    assert (p.cote, p.epaisseur_paroi, p.cases_par_face) == (1500, 50, 6)
    assert (p.longueur_case, p.pas_case, p.hauteur_case) == (500, 150, 370)
    assert (p.bord_recharge, p.place_trappe) == (1650, 150)


def test_des_cases_trop_larges_pour_le_cote_sont_refusees():
    message = _refus(cases_par_face=7)
    assert "7 cases de 150 mm" in message
    # 7 × 150 + 500 + 2 × 50 = 1650 ; (1500 − 100 − 500) / 150 = 6 ; 900 / 7 = 128,5.
    for correction in ("au moins 1650 mm", "au plus 6", "au plus 128 mm"):
        assert correction in message, correction


def test_une_lesque_trop_epaisse_pour_la_case_est_refusee():
    message = _refus(lesque=Lesque(epaisseur=140))
    assert "140 mm" in message and "138 mm" in message
    # Il faut 140 + 10 de jeu + 12 de cloison = 162 : 900 / 162 = 5 cases.
    for correction in ("pas_case", "162 mm", "cases_par_face", "au plus 5"):
        assert correction in message, correction


def test_les_corrections_proposees_suffisent():
    assert replace(MANGEOIRE, cases_par_face=7, cote=1650).cases_par_face == 7
    assert replace(MANGEOIRE, cases_par_face=7, pas_case=128,
                   lesque=Lesque(epaisseur=90)).cases_par_face == 7
    assert replace(MANGEOIRE, lesque=Lesque(epaisseur=140), cases_par_face=5,
                   pas_case=162).cases_par_face == 5


@pytest.mark.parametrize("lesque, parametre, mini", [
    (Lesque(longueur=495), "longueur_case", "505 mm"),
    (Lesque(hauteur=365), "hauteur_case", "375 mm"),
])
def test_une_lesque_trop_longue_ou_trop_haute_est_refusee(lesque, parametre, mini):
    message = _refus(lesque=lesque)
    assert parametre in message and mini in message


def test_un_centre_fixe_trop_petit_est_refuse():
    message = _refus(longueur_case=660, pas_case=120, lesque=Lesque(epaisseur=90))
    assert "centre fixe" in message and "longueur_case" in message and "cote" in message


def test_une_mangeoire_trop_basse_pour_ses_cases_est_refusee():
    message = _refus(bord_recharge=1000)
    assert "bord_recharge" in message and "1020 mm" in message


def test_une_paroi_trop_mince_pour_ses_deux_peaux_est_refusee():
    message = _refus(epaisseur_paroi=25)
    assert "epaisseur_paroi" in message and "40 mm" in message


@pytest.mark.parametrize("nom", ["cote", "cases_par_face", "pas_case", "cloison", "jeu_mini"])
@pytest.mark.parametrize("valeur", [0, -5, 12.5])
def test_une_cote_nulle_negative_ou_non_entiere_est_refusee(nom, valeur):
    message = _refus(**{nom: valeur})
    assert nom in message and "entier" in message


def test_une_lesque_sans_epaisseur_est_refusee():
    with pytest.raises(ParametresIncoherents, match="epaisseur"):
        Lesque(epaisseur=0)


def test_les_cotes_du_bac_sont_celles_de_la_spec():
    p = MANGEOIRE
    assert (p.bord_bac, p.fond_avant, p.fond_arriere) == (620, 520, 770)
    assert p.bas_paroi - p.bord_bac == 510


def test_une_lesque_tombee_qui_bloquerait_la_trappe_est_refusee():
    message = _refus(fond_arriere=780)
    # 780 + 360 = 1140, la trappe commence à 1130.
    for attendu in ("trappe", "1140 mm", "fond_arriere à au plus 770 mm", "bord_recharge à au moins 1660 mm"):
        assert attendu in message, attendu
    assert replace(MANGEOIRE, fond_arriere=780, bord_recharge=1660).fond_arriere == 780


def test_une_lesque_plus_haute_doit_aussi_passer_sous_la_trappe():
    message = _refus(lesque=Lesque(hauteur=380), hauteur_case=390)
    assert "trappe" in message and "fond_arriere à au plus 730 mm" in message


@pytest.mark.parametrize("changements, attendus", [
    ({"fond_arriere": 600}, ("pente", "fond_arriere à au moins 645 mm")),
    ({"fond_avant": 510}, ("châssis", "fond_avant à au moins")),
    ({"bord_bac": 540}, ("bord du bac", "bord_bac à au moins 560 mm")),
    ({"bord_bac": 720}, ("ouverture", "410 mm", "bord_bac à au plus 719 mm")),
    ({"percage_fond": 40}, ("percage_fond", "25 mm")),
    ({"arrondi": 2}, ("arrondi", "3 mm")),
    ({"arrondi": 25}, ("arrondi", "24 mm")),
])
def test_un_bac_impossible_ou_dangereux_est_refuse(changements, attendus):
    message = _refus(**changements)
    for attendu in attendus:
        assert attendu in message, message


@pytest.mark.parametrize("changements, attendus", [
    ({"panneau_volet": 9}, ("cloison", "volet de 11 mm", "cloison à au moins 15 mm")),
    ({"sommet": 1760}, ("trop plat", "sommet à au moins")),
    ({"sommet": 1900}, ("trop pointu", "sommet à au plus")),
    ({"energie_longueur": 300}, ("batterie", "cote à au moins 1510 mm")),
    ({"energie_largeur": 200}, ("boîtier", "cote à au moins 1530 mm")),
    ({"energie_hauteur": 1200}, ("energie_hauteur à au plus 1120 mm",)),
])
def test_un_toit_impossible_est_refuse(changements, attendus):
    message = _refus(**changements)
    for attendu in attendus:
        assert attendu in message, message


@pytest.mark.parametrize("trop, sens", [(1760, 1), (1900, -1)])
def test_le_sommet_propose_suffit(trop, sens):
    propose = int(_refus(sommet=trop).rsplit(" mm", 1)[0].rsplit(" ", 1)[1])
    assert replace(MANGEOIRE, sommet=propose).sommet == propose
    _refus(sommet=propose - sens)


@pytest.mark.parametrize("changements, attendus", [
    ({"dessous_chassis": 410}, ("roues de 400 mm", "dessous_chassis à au moins 415 mm")),
    ({"diametre_roue": 410}, ("diametre_roue à au plus 405 mm",)),
    ({"braquage": 45}, ("braquage entre 15 et 35 degrés",)),
    ({"braquage": 5}, ("braquage entre 15 et 35 degrés",)),
])
def test_un_train_roulant_impossible_est_refuse(changements, attendus):
    message = _refus(**changements)
    for attendu in attendus:
        assert attendu in message, message
