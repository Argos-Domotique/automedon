"""La liste d’achat publiée, et le calcul qui la produit."""

import csv
import io
import json
import struct
from collections import Counter
from dataclasses import replace
from pathlib import Path

import FreeCAD
import pytest

from mangeoire import chiffrage as c
from mangeoire.chiffrage import PieceSansLigne, Regle, chiffrer, csv_chiffrage
from mangeoire.commun import DOUGLAS, HORS_STRUCTURE
from mangeoire.debit import barres_necessaires, plaques_necessaires
from mangeoire.modele import construire
from mangeoire.piece import Piece, boite
from mangeoire.prix import COLONNES, lire_prix, table_versionnee
from parametres import MANGEOIRE

PUBLIES = Path(__file__).resolve().parents[2] / "docs-site" / "static" / "mangeoire"


@pytest.fixture(scope="module")
def pieces():
    return construire(MANGEOIRE).pieces


@pytest.fixture(scope="module")
def liste(pieces):
    return _lignes(csv_chiffrage(chiffrer(pieces, table_versionnee())))


def _lignes(texte):
    return list(csv.DictReader(io.StringIO(texte), delimiter=";"))


def _de(liste, *categories):
    return [l for l in liste if l["categorie"] in categories]


def _euros(texte):
    return float(texte.replace(",", "."))


def _comptees(liste, *categories):
    return [l for l in _de(liste, *categories) if l["montant_eur"] not in ("", c.SANS_PRIX)]


# --- La liste du modèle -----------------------------------------------------


def test_chaque_piece_a_construire_est_dans_la_liste_avec_sa_quantite(pieces, liste):
    attendu = Counter((p.designation, p.section, p.materiau, str(p.longueur_mm))
                      for p in pieces if p.groupe not in HORS_STRUCTURE)
    lues = {(l["designation"], l["section"], l["materiau"], l["longueur_mm"]): int(l["quantite"])
            for l in _de(liste, c.PIECES)}
    assert lues == attendu


def test_chaque_ligne_a_acheter_a_un_lien_un_prix_et_sa_date(liste):
    """Seules les fusées n’ont pas été trouvées : toute autre ligne sans prix est un oubli."""
    a_acheter = _de(liste, c.PIECES, c.QUINCAILLERIE, c.OUTILLAGE)
    assert [l["designation"] for l in a_acheter if l["signalement"]] == ["Fusée pivotante"]
    for l in a_acheter:
        if l["signalement"]:
            continue
        assert l["lien"].startswith("https://") and l["vendeur"] and l["date_releve"], l["designation"]
        assert _euros(l["prix_unitaire_eur"]) > 0
        assert bool(l["montant_eur"]) != bool(l["achete_avec"]), l["designation"]


def test_une_ligne_achetee_avec_une_autre_renvoie_a_celle_qui_porte_l_achat(liste):
    lignes = _de(liste, c.PIECES)
    for l in lignes:
        if l["achete_avec"]:
            assert any(p["designation"] == l["achete_avec"] and p["reference"] == l["reference"] and p["montant_eur"]
                       for p in lignes), l["designation"]


def test_le_total_additionne_pieces_et_quincaillerie_seulement(liste):
    def somme(*categories):
        return sum(_euros(l["montant_eur"]) for l in _comptees(liste, *categories))
    total, = _de(liste, "Total")
    assert _euros(total["montant_eur"]) == pytest.approx(somme(c.PIECES, c.QUINCAILLERIE))
    outillage = next(l for l in _de(liste, "Sous-total") if l["designation"] == c.OUTILLAGE)
    assert _euros(outillage["montant_eur"]) == pytest.approx(somme(c.OUTILLAGE))


def test_le_total_est_partiel_et_date_du_releve_le_plus_ancien(liste):
    total, = _de(liste, "Total")
    assert total["signalement"] == "partiel"
    assert total["date_releve"] == min(l["date_releve"] for l in _comptees(liste, c.PIECES, c.QUINCAILLERIE))


def test_trappes_moteurs_energie_et_boitier_sont_a_choisir_et_sans_montant(liste):
    a_choisir = _de(liste, c.A_CHOISIR)
    assert {l["designation"]: l["quantite"] for l in a_choisir} == {
        "Place de la trappe": "24", "Place du panneau solaire": "1", "Place de la batterie": "1",
        "Place du boîtier": "1", "Moteurs des trappes": ""}
    assert all(l["signalement"] == "à choisir" and not l["montant_eur"] and not l["lien"] for l in a_choisir)


def test_les_lesques_ne_s_achetent_pas(liste):
    assert "Lesque" not in {l["designation"] for l in liste}


def test_les_articles_de_la_table_servent_tous(liste):
    assert set(table_versionnee()) == {l["reference"] for l in liste if l["reference"]}


def test_chaque_piece_et_chaque_place_se_retrouve_dans_la_vue_3d():
    """La page ouvre une pièce sur ces quatre valeurs (TableauPieces.tsx)."""
    octets = (PUBLIES / "mangeoire.glb").read_bytes()
    longueur, = struct.unpack_from("<I", octets, 12)
    noeuds = {(e["designation"], e["section"], e["materiau"], str(e["longueur_mm"]))
              for n in json.loads(octets[20:20 + longueur])["nodes"]
              if "designation" in (e := n.get("extras", {}))}
    publiee = _lignes((PUBLIES / "pieces.csv").read_text("utf-8"))
    assert all(l["section"] for l in _de(publiee, c.PIECES))
    for l in publiee:
        if l["section"]:
            assert (l["designation"], l["section"], l["materiau"], l["longueur_mm"]) in noeuds


def test_moins_de_cases_demande_moins_de_cloisons():
    reduite = chiffrer(construire(replace(MANGEOIRE, cases_par_face=5)).pieces, table_versionnee())
    assert next(l for l in reduite.lignes if l.designation == "Cloison").quantite == 20


# --- Le calcul --------------------------------------------------------------

BARRE = "BOIS;Chevron;m;3;barre de 3 m;10,00;2026-12-14;V;https://e.fr/bois"
SANS_PRIX = "BOIS;Chevron;m;3;barre de 3 m;;;;"


def _piece(designation="Planche", section="60 × 80", longueur=1000) -> Piece:
    return Piece(designation, "Châssis", designation, DOUGLAS, section, longueur,
                 boite(0, 1, 0, 1, 0, 1), FreeCAD.Vector())


def _prix(*lignes):
    return lire_prix("\n".join([";".join(COLONNES), *lignes]) + "\n")


def _regle(designation="Planche"):
    return Regle(designation, "60 × 80", "BOIS", "m", lambda p: [p.longueur_mm])


def _chiffrer(pieces, prix, *regles):
    return chiffrer(pieces, prix, list(regles), [], [])


def test_une_piece_sans_ligne_est_refusee_par_son_nom():
    with pytest.raises(PieceSansLigne, match="« Inconnue »"):
        _chiffrer([_piece(), _piece("Inconnue")], _prix(BARRE), _regle())


def test_une_piece_dont_la_section_change_est_refusee():
    with pytest.raises(PieceSansLigne, match="70 × 80"):
        _chiffrer([_piece(section="70 × 80")], _prix(BARRE), _regle())


@pytest.mark.parametrize("table", [[SANS_PRIX], []], ids=["prix vide", "absent de la table"])
def test_un_article_sans_prix_est_signale_jamais_compte_a_zero(table):
    lignes = _lignes(csv_chiffrage(_chiffrer([_piece()], _prix(*table), _regle())))
    assert (lignes[0]["montant_eur"], lignes[0]["signalement"]) == ("sans prix", "sans prix")
    assert (lignes[-1]["signalement"], lignes[-1]["date_releve"]) == ("partiel", "")


def test_deux_lignes_se_partagent_les_barres_et_l_achat_ne_compte_qu_une_fois():
    pieces = [_piece("Courte", longueur=900), _piece("Longue", longueur=2000)]
    courte, longue = _chiffrer(pieces, _prix(BARRE), _regle("Courte"), _regle("Longue")).lignes[:2]
    assert (longue.quantite_achat, longue.montant) == (1, 10)
    assert (courte.achete_avec, courte.montant, courte.sans_prix) == ("Longue", None, False)


def test_une_piece_trop_longue_pour_sa_barre_est_refusee():
    with pytest.raises(c.DebitImpossible, match="BOIS : un morceau de 3100 mm"):
        _chiffrer([_piece(longueur=3100)], _prix(BARRE), _regle())


def test_les_barres_ne_se_remplissent_pas_a_la_longueur_totale():
    assert barres_necessaires([1400] * 4, 3000) == 2
    assert barres_necessaires([1600] * 3, 3000) == 3  # 4,80 m en tout, mais une par barre


def test_le_trait_de_scie_compte():
    assert barres_necessaires([1000] * 3, 3000) == 2


def test_les_plaques_ne_se_remplissent_pas_a_la_surface():
    # 2,79 m² pour une plaque de 3,05 m², mais les trois morceaux n’y tiennent pas.
    assert plaques_necessaires([(1550, 600)] * 3, (2500, 1220)) == 2


def test_un_morceau_se_tourne_pour_tenir():
    assert plaques_necessaires([(1200, 2400)], (2500, 1220)) == 1
    with pytest.raises(ValueError, match="1300 × 1300"):
        plaques_necessaires([(1300, 1300)], (2500, 1220))


@pytest.mark.parametrize("unite, quantite, accordee", [
    ("plaque de 2500 × 1220 mm", 3, "plaques de 2500 × 1220 mm"),
    ("m", 2.6, "m"),
    ("boîte de 100", 1, "boîte de 100"),
])
def test_l_unite_s_accorde(unite, quantite, accordee):
    assert c.unite_accordee(unite, quantite) == accordee
