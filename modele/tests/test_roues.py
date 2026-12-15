"""Le train roulant : diriger la mangeoire sans rien heurter ni dépasser, et
l’immobiliser. L’avant est du côté de la face 1 (y négatifs)."""

from dataclasses import replace

import FreeCAD
import Part
import pytest

from mangeoire.commun import HORS_STRUCTURE
from mangeoire.cotes import cotes
from mangeoire.modele import construire
from parametres import MANGEOIRE

V = FreeCAD.Vector
# La direction, de butée à butée.
COURSES = (-1, -0.5, 0, 0.5, 1)
TAILLES = [{}, {"cote": 1800, "cases_par_face": 8}, {"braquage": 20}, {"braquage": 35}]


@pytest.fixture(scope="module")
def modele():
    return construire(MANGEOIRE)


def _touche(a, b):
    return a.BoundBox.intersect(b.BoundBox) and a.common(b).Volume > 0.01


def _pieces(modele, designation):
    return [p for p in modele.pieces if p.designation == designation]


def _dirigees(modele):
    """Ce qui tourne avec la direction."""
    return [p for p in modele.pieces if p.mouvement and not p.face]


def test_quatre_roues_de_40_cm_posees_au_sol_sous_le_chassis(modele):
    pneus = _pieces(modele, "Pneu")
    assert len(pneus) == 4
    for pneu in pneus:
        b = pneu.forme.optimalBoundingBox()  # BoundBox est trop large autour d’un arrondi
        assert (b.ZMin, b.ZMax) == pytest.approx((0, 400), abs=0.01)
    assert min(p.forme.optimalBoundingBox().ZMin for p in modele.groupe("Roues")) == pytest.approx(0, abs=0.01)
    publie = cotes(MANGEOIRE)["roues"]
    assert publie["diametre_mm"] == 400


def test_l_angle_de_braquage_publie_est_celui_des_roues_avant(modele):
    assert cotes(MANGEOIRE)["roues"]["braquage_degres"] == 30
    avant = [p for p in _pieces(modele, "Jante") if p.mouvement]
    assert len(avant) == 2
    for jante in avant:
        assert jante.forme.BoundBox.YMax < 0
        for course in (-1, 1):
            axe = jante.pose(course).Rotation.multVec(V(1, 0, 0))
            assert axe.getAngle(V(1, 0, 0)) == pytest.approx(0.5236, abs=1e-3)  # 30°


@pytest.mark.parametrize("changements", TAILLES)
def test_la_direction_ne_heurte_ni_le_chassis_ni_les_bacs_ni_rien_d_autre(changements):
    m = construire(replace(MANGEOIRE, **changements))
    fixes = [(p.nom, p.forme, None) for p in m.pieces if not p.mouvement]
    for course in COURSES:
        # Deux pièces au même mouvement ne bougent pas l’une par rapport à l’autre.
        mobiles = [(p.nom, p.forme_a(course), p.mouvement[-1].centre if len(p.mouvement) == 1 else "barre")
                   for p in _dirigees(m)]
        for i, (nom, forme, axe) in enumerate(mobiles):
            for autre, obstacle, autre_axe in fixes + mobiles[i + 1:]:
                assert axe == autre_axe or not _touche(forme, obstacle), (course, nom, autre)


def test_les_pneus_gardent_un_centimetre_de_jeu_autour_d_eux(modele):
    """De quoi laisser passer un peu de terre."""
    proches = {"Jante", "Cale", "Pneu"}
    autres = [p.forme for p in modele.pieces if not p.mouvement and p.designation not in proches]
    for pneu in _pieces(modele, "Pneu"):
        for course in (COURSES if pneu.mouvement else (0,)):
            forme = pneu.forme_a(course)
            autour = forme.optimalBoundingBox()
            autour.enlarge(10)
            proches_de_lui = [a for a in autres if autour.intersect(a.BoundBox)]
            assert all(forme.distToShape(a)[0] >= 10 for a in proches_de_lui), (course, pneu.nom)


@pytest.mark.parametrize("sens", [-1, 1])
def test_une_butee_arrete_la_direction_a_l_angle_publie(modele, sens):
    palonnier, = _pieces(modele, "Palonnier")
    butees = [p.forme for p in _pieces(modele, "Butée de direction")]
    assert not any(_touche(palonnier.forme_a(sens), b) for b in butees)
    assert any(_touche(palonnier.forme_a(sens * 1.02), b) for b in butees)


@pytest.mark.parametrize("changements", TAILLES)
def test_roues_braquees_et_timon_retire_rien_ne_depasse_du_carre(changements):
    p = replace(MANGEOIRE, **changements)
    demi = p.cote / 2 + 0.001
    for piece in construire(p).pieces:
        if piece.groupe == "Timon":
            continue
        for course in (COURSES if piece.mouvement and not piece.face else (0,)):
            b = piece.forme_a(course).optimalBoundingBox()
            assert min(b.XMin, b.YMin) >= -demi and max(b.XMax, b.YMax) <= demi, (course, piece.nom)


def _boulon(depart, axe, longueur):
    """Un M10 dans son trou, et de chaque côté la place de sa tête ou de son écrou."""
    tige = Part.makeCylinder(5, longueur, depart, axe)
    bouts = [depart - axe * 7, depart + axe * longueur]
    return tige, [Part.makeCylinder(9.5, 7, bout, axe) for bout in bouts]


def test_les_trous_des_boulons_se_font_face_et_rien_ne_gene_tetes_ni_ecrous(modele):
    X, Z = V(1, 0, 0), V(0, 0, 1)
    f, k, a, z = 405, 500, 450, 200  # flanc d’une jambe, pivot, essieu, axe des roues
    boulons = []
    for y in (-a, a):
        vers = -1 if y > 0 else 1
        for h in (440, 480):
            boulons.append((V(f - 60, y, h), X, 110, {"Traverse", "Jambe"}))
        boulons.append((V(f - 5, y + 15 * vers, z + 90), X, 55, {"Contrevent", "Jambe"}))
    boulons += [
        (V(f, -a, z + 25), X, k - 37 - f, {"Jambe", "Chape de fusée"}),
        (V(f - 5, -a, z - 20), X, k - 37 - f + 5, {"Équerre", "Jambe", "Chape de fusée"}),
        (V(f - 32, -a, z + 5), Z, 55, {"Équerre", "Traverse de direction"}),
        *((V(x, -a, z + 4), Z, 56, {"Platine de direction", "Traverse de direction"}) for x in (60, 95)),
        *((V(0, -a - 150 + y, z - 4), Z, 12, {"Palonnier", "Chape de timon"}) for y in (-13, 13)),
    ]
    pieces = [p for p in modele.pieces if p.groupe in ("Châssis", "Roues", "Timon", "Centre fixe")]
    for depart, axe, longueur, attendues in boulons:
        tige, bouts = _boulon(depart, axe, longueur)
        large = Part.makeCylinder(6, longueur, depart, axe)
        assert {p.designation for p in pieces if _touche(large, p.forme)} == attendues, depart
        for p in pieces:
            for course in (COURSES if p.mouvement else (0,)):
                if p.mouvement and "Palonnier" in attendues and course:
                    continue  # ces boulons tournent avec le palonnier
                forme = p.forme_a(course)
                assert not _touche(tige, forme), (depart, p.nom, course)
                assert not any(_touche(b, forme) for b in bouts), (depart, p.nom, course)


def test_le_timon_se_retire_par_une_broche(modele):
    """Il dépasse devant, monte à hauteur de main, et ne tient qu’au palonnier."""
    timon = modele.groupe("Timon")
    assert {p.designation for p in timon} == {"Timon", "Poignée de timon", "Broche de timon"}
    assert min(p.forme.BoundBox.YMin for p in timon) < -1500
    poignee, = _pieces(modele, "Poignée de timon")
    assert 800 < poignee.forme.BoundBox.Center.z < 1100
    touches = {p.designation for p in modele.pieces if p.groupe != "Timon" and any(
        p.forme.BoundBox.intersect(t.forme.BoundBox) and p.forme.distToShape(t.forme)[0] < 0.01 for t in timon)}
    assert touches == {"Chape de timon"}


def test_des_cales_bloquent_les_roues_arriere_dans_les_deux_sens(modele):
    arriere = [p for p in _pieces(modele, "Pneu") if not p.mouvement]
    cales = [p.forme for p in _pieces(modele, "Cale")]
    assert len(arriere) == 2 and len(cales) == 4
    for pneu in arriere:
        for sens in (-1, 1):
            roule = pneu.forme
            roule.translate(V(0, 2 * sens, 0))
            assert sum(_touche(roule, c) for c in cales) == 1
            assert not any(_touche(pneu.forme, c) for c in cales)
    for cale in cales:
        assert cale.BoundBox.ZMin == pytest.approx(0)


def test_l_eau_des_bacs_ne_tombe_pas_sur_les_roues(modele):
    roues = [p.forme for p in modele.groupe("Roues")]
    for fond in _pieces(modele, "Fond du bac"):
        for face in fond.forme.Faces:
            if isinstance(face.Surface, Part.Cylinder):
                c = face.Surface.Center
                goutte = Part.makeCylinder(9, 400, V(c.x, c.y, 0))
                assert not any(_touche(goutte, r) for r in roues), (c.x, c.y)


def test_le_timon_et_les_roues_se_masquent_mais_sont_des_pieces_a_construire(modele):
    assert "Roues" in modele.groupes() and "Timon" in modele.groupes()
    assert not {"Roues", "Timon"} & set(HORS_STRUCTURE)
