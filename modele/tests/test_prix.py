"""La table de prix tenue à la main : ce qu’elle accepte et ce qu’elle refuse."""

import datetime

import pytest

from mangeoire.prix import COLONNES, TablePrixInvalide, lire_prix

ENTETE = ";".join(COLONNES) + "\n"
VIS = "VIS;Vis inox;u;100;boîte de 100;9,18;2026-12-14;Vis Express;https://exemple.fr/vis"


def _lire(*lignes):
    return lire_prix(ENTETE + "\n".join(lignes) + "\n")


def test_un_article_a_son_prix_sa_date_et_son_lien():
    vis = _lire(VIS)["VIS"]
    assert (vis.prix_unitaire, vis.contenu, vis.date_releve, vis.lien) == (
        9.18, 100, datetime.date(2026, 12, 14), "https://exemple.fr/vis")


def test_une_plaque_a_ses_deux_cotes():
    assert _lire("CP;Panneau;plaque;2500x1220;plaque;78,93;2026-12-14;V;https://e.fr/cp")["CP"].plaque_mm == (2500, 1220)


def test_un_article_introuvable_se_garde_sans_prix():
    assert _lire("FUSEE;Fusée;u;1;pièce;;;;")["FUSEE"].prix_unitaire is None


@pytest.mark.parametrize("avant, apres, dit", [
    ("9,18", "0", "prix « 0 » invalide"),
    ("9,18", "", "prix «  » invalide"),
    ("2026-12-14", "", "date «  » invalide"),
    ("2026-12-14", "14/12/2026", "date « 14/12/2026 » invalide"),
    ("https://exemple.fr/vis", "", "lien «  » invalide"),
    ("https://", "http://", "lien « http://exemple.fr/vis » invalide"),
    ("Vis Express", "", "vendeur vide"),
    (";u;", ";kg;", "mesure « kg » inconnue"),
    (";100;", ";0;", "contenu « 0 » invalide"),
    (";u;100;", ";plaque;100;", "contenu « 100 » invalide"),
])
def test_une_ligne_incomplete_ou_fausse_est_refusee_en_disant_laquelle(avant, apres, dit):
    with pytest.raises(TablePrixInvalide, match=r"ligne 2 \(VIS\)") as refus:
        _lire(VIS.replace(avant, apres, 1))
    assert dit in str(refus.value)


def test_une_reference_en_double_est_refusee():
    with pytest.raises(TablePrixInvalide, match="VIS en double"):
        _lire(VIS, VIS)


def test_une_colonne_manquante_est_refusee():
    with pytest.raises(TablePrixInvalide, match="colonnes attendues"):
        lire_prix("reference;article\nA;b\n")
