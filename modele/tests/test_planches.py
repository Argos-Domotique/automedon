"""Les plans A3 cotés, relus dans les PDF : ce qu’ils disent de chaque pièce, et
si on peut les lire."""

import re
from dataclasses import replace

import pytest

from lecture_pdf import formats, lire_planche, textes, verifier_structure
from mangeoire.chiffrage import a_faconner
from mangeoire.dessin import mm
from mangeoire.modele import construire
from mangeoire.planches import PLANCHES, planches
from parametres import MANGEOIRE

TITRES = ["Ensemble", "Structure", "Cases et cloisons", "Bacs", "Toit", "Ferrures du toit", "Châssis et roues",
          "Direction et timon"]


@pytest.fixture(scope="module")
def modele():
    return construire(MANGEOIRE)


@pytest.fixture(scope="module")
def pdf(modele):
    return {cle: planche.octets() for cle, planche in planches(modele).items()}


@pytest.fixture(scope="module")
def fiches(pdf):
    """Titre de la fiche → (quantité, matière), lus sur les planches."""
    lues = {}
    for octets in pdf.values():
        t = textes(octets)
        for titre, suite in zip(t, t[1:]):
            lu = re.fullmatch(r"Quantité : (\d+)\. (.*)\.", suite)
            if lu:
                assert titre not in lues, titre
                lues[titre] = int(lu[1]), lu[2]
    return lues


def test_huit_planches_a3_paysage(pdf):
    assert list(pdf) == list(PLANCHES) and len(pdf) == 8
    for octets in pdf.values():
        verifier_structure(octets)
        assert formats(octets) == [pytest.approx((1190.55, 841.89), abs=0.01)]


def test_chaque_planche_porte_son_titre_son_numero_son_unite_et_l_echelle_de_chaque_vue(pdf):
    for i, (titre, octets) in enumerate(zip(TITRES, pdf.values()), 1):
        t = textes(octets)
        assert titre in t and f"{i}/8" in t
        assert "Cotes en millimètres. L’échelle est sous chaque vue." in t
        assert any(re.search(r" — 1:\d+$", ligne) for ligne in t)


def test_l_ensemble_montre_la_face_le_dessus_et_une_coupe_avec_leurs_cotes(pdf):
    t = textes(pdf["1-ensemble"])
    for vue in ("Face", "Dessus, toit fermé", "Coupe au milieu d’une case"):
        assert any(ligne.startswith(f"{vue} — 1:") for ligne in t), vue
    # Encombrement, bord de recharge, bord du bac, ouverture.
    for cote in ("1500", "1800", "1650", "620", "510"):
        assert cote in t, cote
    for repere in ("bord de recharge", "bord du bac", "ouverture pour la tête"):
        assert repere in t, repere


def _fiches_de(fiches, designation):
    """Une fiche peut couvrir deux pièces pareilles, ou une variante d’une pièce."""
    def couvre(titre):
        noms = [n.lower() for n in titre.split(", ")]
        d = designation.lower()
        return any(n == d or re.fullmatch(re.escape(d) + r" (au droit des roues|sous le centre|de rive|avant|arrière"
                                          r"|côté ouverture|côté coin)", n) for n in noms)
    return {titre: lu for titre, lu in fiches.items() if couvre(titre)}


def test_chaque_piece_a_decouper_est_sur_une_planche_avec_sa_quantite_et_son_materiau(modele, fiches):
    pieces = [x for x in modele.pieces if a_faconner(x)]
    vues = set()
    for designation in {x.designation for x in pieces}:
        siennes = _fiches_de(fiches, designation)
        assert siennes, designation
        vues |= set(siennes)
        for _, matiere in siennes.values():
            assert next(x for x in pieces if x.designation == designation).materiau in matiere, designation
    assert vues == set(fiches)
    assert sum(quantite for quantite, _ in fiches.values()) == len(pieces)


@pytest.mark.parametrize("titre, quantite, matiere", [
    ("Poteau", 4, "Douglas, 46 × 48"),
    ("Cloison", 24, "Contreplaqué extérieur, épaisseur 12 mm"),
    ("Peau extérieure, peau intérieure", 8, "Contreplaqué extérieur, épaisseur 10 mm"),
    ("Fond du bac", 4, "Contreplaqué extérieur, épaisseur 15 mm"),
    ("Tôle de volet", 4, "Aluminium, épaisseur 2 mm"),
    ("Jambe avant", 2, "Acier galvanisé, tube 50 × 50 × 3"),
])
def test_une_fiche_dit_combien_et_dans_quoi(fiches, titre, quantite, matiere):
    assert fiches[titre] == (quantite, matiere)


def test_la_longueur_de_chaque_piece_est_cotee(modele, pdf):
    cotes = {t for octets in pdf.values() for t in textes(octets)}
    manquent = {(x.designation, x.longueur_mm) for x in modele.pieces
                if a_faconner(x) and mm(x.longueur_mm) not in cotes}
    # Le contrevent est plié : sa légende le dit. Le raidisseur est coupé en biais : ses bouts sont cotés.
    assert manquent == {("Contrevent", 310), ("Raidisseur", 432)}
    assert {"Longueur à couper, avant de plier : 310 mm.", "414,2", "17,9", "450"} <= cotes


def test_les_percages_sont_cotes(pdf):
    chassis, direction, bacs = (textes(pdf[cle]) for cle in ("7-chassis", "8-direction", "4-bacs"))
    for trou in ("5 × Ø 10,5", "3 × Ø 10,5", "Ø 20", "Ø 6,5"):
        assert trou in chassis, trou
    for trou in ("6 × Ø 10,5", "4 × Ø 10,5", "3 × Ø 16", "3 × Ø 10"):
        assert trou in direction, trou
    assert "5 × Ø 20" in bacs


# Les planches restent lisibles avec d’autres cases, un autre côté, un autre angle de roue.
@pytest.mark.parametrize("change", [
    {}, {"cases_par_face": 5}, {"cote": 1800, "cases_par_face": 8}, {"braquage": 20},
    {"bord_recharge": 1700, "sommet": 1850},
])
def test_aucun_texte_n_en_chevauche_un_autre_ni_un_trait(modele, change):
    autre = construire(replace(MANGEOIRE, **change)) if change else modele
    for cle, planche in planches(autre).items():
        boites, segments = lire_planche(planche.octets())
        assert len(boites) > 20 and len(segments) > 100
        for i, (texte, a) in enumerate(boites):
            for b_texte, b in boites[i + 1:]:
                assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (cle, texte, b_texte)
            for p, q in segments:
                assert not _coupe(a, p, q), (cle, texte, p, q)


def _coupe(boite, p, q):
    """Vrai si un point du segment, pris tous les quarts de point, est dans la boîte."""
    x0, y0, x1, y1 = boite
    if max(p[0], q[0]) <= x0 or min(p[0], q[0]) >= x1 or max(p[1], q[1]) <= y0 or min(p[1], q[1]) >= y1:
        return False
    n = int(max(abs(q[0] - p[0]), abs(q[1] - p[1])) * 4) + 1
    return any(x0 < p[0] + (q[0] - p[0]) * k / n < x1 and y0 < p[1] + (q[1] - p[1]) * k / n < y1
               for k in range(n + 1))
