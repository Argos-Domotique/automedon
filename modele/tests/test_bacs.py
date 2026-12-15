"""Les bacs : où le foin tombe, où le cheval mange, et ce qui le protège.

Les mesures se font sur la face 1, celle des y négatifs : x le long de la face,
y = −750 pour l’extérieur. `test_les_quatre_faces_ont_le_meme_bac` les étend
aux trois autres.
"""

from dataclasses import replace

import FreeCAD
import Part
import pytest

from mangeoire.commun import HORS_STRUCTURE
from mangeoire.cotes import cotes
from mangeoire.modele import ALUMINIUM, construire
from parametres import MANGEOIRE, Lesque

V = FreeCAD.Vector
DEHORS = -750
# L’ouverture pour la tête, face 1 : du poteau de gauche au bac voisin.
GAUCHE, DROITE, BAS, HAUT = -700, 188, 620, 1130


@pytest.fixture(scope="module")
def modele():
    return construire(MANGEOIRE)


@pytest.fixture(scope="module")
def solides(modele):
    """Tout ce qu’un cheval peut toucher : ni le foin, ni les places réservées."""
    return [p for p in modele.pieces if p.groupe not in HORS_STRUCTURE]


def _pave(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def _dans(pieces, volume):
    """Les pièces qui occupent une part de ce volume."""
    return [p for p in pieces if p.forme.BoundBox.intersect(volume.BoundBox)
            and p.forme.common(volume).Volume > 0.01]


def _tourner(forme, quarts):
    forme = forme.copy()
    forme.rotate(V(0, 0, 0), V(0, 0, 1), 90 * quarts)
    return forme


def test_le_bord_est_a_62_cm_et_l_ouverture_fait_51_cm(solides):
    tete = _pave(GAUCHE, DROITE, DEHORS, DEHORS + 50, BAS, HAUT)
    assert _dans(solides, tete) == []
    # Et rien de plus : un millimètre plus bas c’est le bord, plus haut la paroi.
    for z0, z1 in ((BAS - 1, BAS), (HAUT, HAUT + 1)):
        assert _dans(solides, _pave(GAUCHE, DROITE, DEHORS, DEHORS + 50, z0, z1)), z0
    publie = cotes(MANGEOIRE)["bac_mm"]
    assert publie["bord"] == 620 and publie["ouverture_tete"] == 510


def test_aucun_barreau_entre_le_cheval_et_le_fond(solides):
    """Du bord jusqu’au fond du bac, l’ouverture est vide sur toute sa largeur."""
    assert _dans(solides, _pave(GAUCHE, DROITE, DEHORS, -200, 770, HAUT)) == []


def test_le_fond_descend_vers_le_cheval_de_77_a_52_cm(modele):
    fond = next(p for p in modele.groupe("Bacs") if p.nom == "Fond du bac face 1 1").forme
    for y, z in ((-699.9, 520), (-450, 645), (-200.1, 770)):
        assert fond.isInside(V(-500, y, z - 1), 0.01, True) and not fond.isInside(V(-500, y, z + 1), 0.01, True), y
    publie = cotes(MANGEOIRE)["bac_mm"]
    assert (publie["fond_avant"], publie["fond_arriere"], publie["pente_degres"]) == (520, 770, 27)


def test_rien_ne_depasse_de_150_cm(solides):
    for piece in solides:
        if piece.groupe == "Timon":  # retiré une fois la mangeoire en place
            continue
        b = piece.forme.BoundBox
        assert min(b.XMin, b.YMin) >= -750.001 and max(b.XMax, b.YMax) <= 750.001, piece.nom


@pytest.mark.parametrize("changements", [
    {}, {"cases_par_face": 5}, {"cote": 1800, "cases_par_face": 8}, {"fond_arriere": 700}])
def test_une_lesque_tombee_et_posee_debout_laisse_la_trappe_se_refermer(changements):
    """Chaque lesque descendue tout droit sous la place de sa trappe ne touche
    ni le fond ni rien d’autre, même poussée contre le fond de la mangeoire."""
    p = replace(MANGEOIRE, **changements)
    m = construire(p)
    autres = [x for x in m.pieces if x.groupe != "Lesques"]
    for lesque, case in zip(m.groupe("Lesques"), m.cases):
        tombee = lesque.forme
        tombee.translate(V(0, 0, p.bas_paroi - tombee.BoundBox.ZMax))
        jeu = (p.longueur_case - p.lesque.longueur) / 2
        for pousse in (0, jeu):
            posee = tombee.copy()
            posee.translate({1: V(0, pousse), 2: V(-pousse, 0), 3: V(0, -pousse), 4: V(pousse, 0)}[case.face])
            assert _dans(autres, posee) == [], (lesque.nom, pousse)


def test_la_place_de_chaque_trappe_est_un_groupe_a_part_libre_de_toute_piece(modele):
    places = modele.groupe("Places des trappes")
    assert len(places) == len(modele.cases) == 24
    autres = [p for p in modele.pieces if p.groupe != "Places des trappes"]
    for place, case in zip(places, modele.cases):
        b = place.forme.BoundBox
        assert (b.XMin, b.XMax, b.YMin, b.YMax) == pytest.approx((case.x0, case.x1, case.y0, case.y1))
        assert (b.ZMin, b.ZMax) == pytest.approx((case.z0 - 150, case.z0))
        assert _dans(autres, place.forme) == [], place.nom


def _trous(fond):
    return [f.Surface for f in fond.Faces if isinstance(f.Surface, Part.Cylinder)]


@pytest.mark.parametrize("changements", [
    {}, {"cote": 1800, "cases_par_face": 8}, {"cote": 2200, "cases_par_face": 10}, {"longeron_largeur": 80}])
def test_l_eau_s_ecoule_au_point_bas_et_tombe_jusqu_au_sol(changements):
    p = replace(MANGEOIRE, **changements)
    m = construire(p)
    # Le timon, qui passe sous un bac, est retiré une fois la mangeoire en place.
    bacs = [x for x in m.pieces if x.groupe not in (*HORS_STRUCTURE, "Timon")]
    fond = next(x for x in bacs if x.nom == "Fond du bac face 1 1").forme
    trous = _trous(fond)
    assert len(trous) >= 4
    dehors = -p.cote / 2
    for trou in trous:
        x, y, r = trou.Center.x, trou.Center.y, trou.Radius
        # Une goutte ne rencontre rien, du bac jusqu’au sol.
        goutte = Part.makeCylinder(r - 0.5, p.bord_bac, V(x, y, 0))
        assert _dans(bacs, goutte) == [], (x, y)

        # Le trou est au point bas : la surface remonte devant comme derrière.
        def surface(y):
            rayon = Part.makeLine(V(x + 2 * r, y, 0), V(x + 2 * r, y, p.bas_paroi - 1))
            return max(rayon.common(b.forme).BoundBox.ZMax for b in bacs
                       if b.forme.BoundBox.intersect(rayon.BoundBox) and rayon.common(b.forme).Length > 0)
        au_trou = surface(y - r)
        assert all(surface(v) >= au_trou - 0.01 for v in (dehors + p.epaisseur_paroi + 1, y - r - 5, y, y + r, y + 100))


def test_ni_trou_ni_fente_ou_se_coincer(modele, solides):
    """Les trous du fond font au plus 25 mm, et le fond joint tout ce qui
    l’entoure : aucun passage sur son pourtour."""
    fond = next(p for p in modele.groupe("Bacs") if p.nom == "Fond du bac face 1 1").forme
    trous = _trous(fond)
    assert all(2 * t.Radius <= 25 for t in trous)
    xs = sorted(t.Center.x for t in trous)
    assert all(b - a > 60 for a, b in zip(xs, xs[1:]))
    b = fond.BoundBox
    assert (b.XMin, b.XMax, b.YMin, b.YMax) == pytest.approx((-700, 188, -700, -200))
    # Au ras du fond, une sonde de 2 mm à cheval sur chaque bord n’est jamais vide
    # de l’autre côté, du fond jusqu’à 10 cm au-dessus.
    cotes_du_bac = {"gauche": lambda t: (-701, -700, -700 + t * 500, 520 + t * 250),
                    "droite": lambda t: (188, 189, -700 + t * 500, 520 + t * 250)}
    for cote, ou in cotes_du_bac.items():
        for t in (0.02, 0.25, 0.5, 0.75, 0.98):
            x0, x1, y, z = ou(t)
            sonde = _pave(x0, x1, y - 1, y + 1, z - 10, z + 100)
            plein = sum(p.forme.common(sonde).Volume for p in _dans(solides, sonde))
            assert plein == pytest.approx(sonde.Volume, rel=1e-3), (cote, t)
    for nom, y0, z in (("devant", -701, 520), ("derrière", -200, 770)):
        for x in (-690, -450, -200.5, 0, 180):
            sonde = _pave(x - 1, x + 1, y0, y0 + 1, z - 10, z + 90)
            plein = sum(p.forme.common(sonde).Volume for p in _dans(solides, sonde))
            assert plein == pytest.approx(sonde.Volume, rel=1e-3), (nom, x)


# Les quatre bords de l’ouverture : une bande de 2 mm juste derrière la surface.
BORDS = {
    "bord du bac": (GAUCHE + 20, DROITE - 20, DEHORS, DEHORS + 50, BAS - 2, BAS),
    "bas de la paroi": (GAUCHE + 20, DROITE - 20, DEHORS, DEHORS + 50, HAUT, HAUT + 2),
    "poteau": (GAUCHE - 2, GAUCHE, DEHORS, DEHORS + 50, BAS + 20, HAUT - 20),
    "bac voisin": (DROITE, DROITE + 2, DEHORS, DEHORS + 50, BAS + 20, HAUT - 20),
    "coin, devant": (-750, -700, DEHORS, DEHORS + 2, 520, 1640),
    "coin, côté": (-750, -748, DEHORS, DEHORS + 50, 520, 1640),
}


@pytest.mark.parametrize("bord", BORDS)
def test_les_bords_a_ronger_sont_couverts_de_metal(solides, bord):
    touchees = _dans(solides, _pave(*BORDS[bord]))
    assert touchees and {p.materiau for p in touchees} == {ALUMINIUM}


# Une arête vive toucherait la sonde, posée sur l’angle ; un arrondi de 10 mm
# s’en écarte de 4 mm. (axe, les deux autres coordonnées de l’arête)
ARETES = {
    "bord du bac, devant": ("x", DEHORS, BAS),
    "bord du bac, derrière": ("x", DEHORS + 50, BAS),
    "bas de la paroi, devant": ("x", DEHORS, HAUT),
    "bas de la paroi, derrière": ("x", DEHORS + 50, HAUT),
    "poteau, ouverture": ("z", GAUCHE, DEHORS),
    "bac voisin, ouverture": ("z", DROITE, DEHORS),
    "coin de la mangeoire": ("z", DEHORS, DEHORS),
    "dessous du châssis, devant": ("x", DEHORS, 420),
    "dessous du châssis, côté": ("y", DEHORS, 420),
    "coin du châssis": ("chassis", DEHORS, DEHORS),
}


@pytest.mark.parametrize("arete", ARETES)
def test_les_aretes_accessibles_sont_arrondies(solides, arete):
    axe, a, b = ARETES[arete]
    r = 2.5
    sonde = {
        "x": lambda: _pave(GAUCHE + 20, DROITE - 20, a - r, a + r, b - r, b + r),
        "y": lambda: _pave(a - r, a + r, -600, 600, b - r, b + r),
        "z": lambda: _pave(a - r, a + r, b - r, b + r, BAS + 20, HAUT - 20),
        "chassis": lambda: _pave(a - r, a + r, b - r, b + r, 440, 490),
    }[axe]()
    assert _dans(solides, sonde) == []


def test_les_quatre_faces_ont_le_meme_bac(modele):
    """Le bac de chaque face est celui de la face 1 tourné d’un quart de tour."""
    par_face = [[p for p in modele.groupe("Bacs") if f"face {f} " in p.nom] for f in (1, 2, 3, 4)]
    assert sum(map(len, par_face)) == len(modele.groupe("Bacs"))
    for quarts, face in enumerate(par_face):
        assert len(face) == len(par_face[0])
        for ici, modele_1 in zip(face, par_face[0]):
            a, b = ici.forme.BoundBox, _tourner(modele_1.forme, quarts).BoundBox
            assert (a.XMin, a.XMax, a.YMin, a.YMax, a.ZMin, a.ZMax) == pytest.approx(
                (b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax), abs=0.01), ici.nom


def test_une_lesque_plus_basse_permet_un_fond_plus_haut():
    p = replace(MANGEOIRE, lesque=Lesque(hauteur=330), fond_arriere=800)
    assert cotes(p)["bac_mm"]["fond_arriere"] == 800
