"""Le toit : recharger une rangée sans rien heurter, tenir au vent, garder le
foin au sec, et laisser leur place au panneau, à la batterie et au boîtier.

Comme pour les bacs, les mesures se font sur la face 1 (y négatifs) ;
`test_les_quatre_faces_ont_le_meme_volet` les étend aux autres.
"""

from dataclasses import replace
from itertools import product

import FreeCAD
import Part
import pytest

from mangeoire.commun import ALUMINIUM, HORS_STRUCTURE
from mangeoire.cotes import cotes
from mangeoire.modele import construire
from parametres import MANGEOIRE

V = FreeCAD.Vector
FACES = (1, 2, 3, 4)
# La rangée de la face 1, d’une paroi à sa dernière cloison.
RANGEE = (-700, 188, -700, -200)


@pytest.fixture(scope="module")
def modele():
    return construire(MANGEOIRE)


def _pave(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def _touche(a, b):
    return a.BoundBox.intersect(b.BoundBox) and a.common(b).Volume > 0.01


def _milieu(forme):
    solide, = forme.Solids
    return solide.CenterOfMass


def _piece(modele, nom):
    return next(p for p in modele.pieces if p.nom == nom)


def _mobiles(modele, face):
    return [p for p in modele.pieces if p.face == face]


def _fixes(modele):
    return [p for p in modele.pieces if not p.face]


@pytest.mark.parametrize("changements", [{}, {"cote": 1800, "cases_par_face": 8}, {"sommet": 1820}])
def test_un_volet_ouvert_degage_les_cases_de_sa_rangee_quoi_que_fassent_les_autres(changements):
    """Au-dessus de chaque case, toute sa largeur est libre jusqu’en haut du
    toit ouvert : on y descend une lesque tout droit."""
    p = replace(MANGEOIRE, **changements)
    m = construire(p)
    fixes = [x.forme for x in _fixes(m) if x.groupe != "Lesques"]
    poses = {(f, e): [x.forme_a(e) for x in _mobiles(m, f)] for f in FACES for e in (0, 1)}
    for face in FACES:
        for c in (c for c in m.cases if c.face == face):
            libre = _pave(c.x0, c.x1, c.y0, c.y1, c.z0, p.sommet_ouvert + 100)
            genent = [*fixes, *poses[face, 1]] + [x for (f, _), v in poses.items() if f != face for x in v]
            assert not any(_touche(x, libre) for x in genent), c


def test_aucun_volet_n_en_heurte_un_autre_ouvert_ferme_ou_en_chemin(modele):
    for a, b in product(FACES, FACES):
        if a == b:
            continue
        autres = [x.forme_a(e) for x in _mobiles(modele, b) for e in (0, 1)]
        for ouverture in (0, 0.05, 0.25, 0.5, 0.75, 0.95, 1):
            for x in _mobiles(modele, a):
                forme = x.forme_a(ouverture)
                assert not any(_touche(forme, y) for y in autres), (a, b, ouverture, x.nom)


def test_un_volet_s_ouvre_sans_rien_heurter(modele):
    """Verrou ouvert : c’est lui, fermé, que la gâche retient."""
    fixes = [(p.nom, p.forme) for p in _fixes(modele)]
    for ouverture in (0, 0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 1):
        for x in _mobiles(modele, 1):
            forme = x.forme_a(ouverture)
            for nom, fixe in fixes:
                if x.designation == "Verrou" and nom.startswith("Gâche"):
                    continue
                assert not _touche(forme, fixe), (ouverture, x.nom, nom)


def test_ouvert_le_volet_est_debout(modele):
    b = _piece(modele, "Tôle de volet face 1 1").forme_a(1).optimalBoundingBox()
    assert b.YLength == pytest.approx(8, abs=0.1) and b.ZMin >= 1745
    assert b.ZMax == pytest.approx(cotes(MANGEOIRE)["toit_mm"]["ouvert"], abs=1.5)


@pytest.mark.parametrize("face", FACES)
def test_un_verrou_tient_chaque_volet_ferme(modele, face):
    verrou, gache = (_piece(modele, f"{n} face {face} 1") for n in ("Verrou", "Gâche"))
    assert not _touche(verrou.forme, gache.forme)
    assert _touche(verrou.forme_a(0.005), gache.forme)  # un demi-degré, et il bute


@pytest.mark.parametrize("face", FACES)
def test_une_bequille_bloque_chaque_volet_ouvert(modele, face):
    """Percée à ses deux bouts, elle relie le volet au sabot : ni le vent qui
    ferme ni celui qui rabat ne peuvent changer cette longueur."""
    attache, goupille = (_piece(modele, f"{n} de béquille face {face} 1") for n in ("Axe", "Goupille"))
    bequille = _piece(modele, f"Béquille face {face} 1").forme_a(1)

    def longueur(ouverture):
        return (_milieu(attache.forme_a(ouverture)) - _milieu(goupille.forme)).Length

    assert longueur(1) == pytest.approx(MANGEOIRE.longueur_bequille, abs=0.01)
    assert longueur(0.95) < longueur(1) - 5 and longueur(1.05) > longueur(1) + 5
    for axe in (attache.forme_a(1), goupille.forme):
        assert bequille.distToShape(axe)[0] < 0.01 and not _touche(bequille, axe)
    # La goupille traverse la béquille et les deux joues du sabot.
    sabot = _piece(modele, f"Sabot de béquille face {face} 1").forme
    assert sabot.distToShape(goupille.forme)[0] < 0.01
    assert goupille.forme.BoundBox.DiagonalLength > sabot.BoundBox.DiagonalLength / 2


def test_toit_ferme_le_sommet_est_a_180_cm(modele):
    assert modele.boite_englobante().ZMax == pytest.approx(1800)
    publie = cotes(MANGEOIRE)["toit_mm"]
    assert publie == {"sommet": 1800, "ouvert": 2314, "pente_degres": 10}


def _dessus(formes, x, y):
    """Hauteur où une goutte tombée en (x, y) rencontre la première pièce."""
    rayon = Part.makeLine(V(x, y, 1500), V(x, y, 1900))
    hauts = [r.BoundBox.ZMax for f in formes if f.BoundBox.intersect(rayon.BoundBox)
             for r in [rayon.common(f)] if r.Length > 0]
    return max(hauts, default=None)


def test_la_pluie_ne_trouve_aucun_joint_au_dessus_d_une_case(modele):
    """Toute goutte tombe sur la tôle ou la charnière du volet, jusqu’à un quart de
    millimètre des bords de la rangée, et d’autant plus bas qu’elle est dehors."""
    couvre = [p.forme for p in modele.pieces if p.nom.startswith(
        ("Tôle de volet face 1", "Patte de charnière face 1"))]
    x0, x1, y0, y1 = RANGEE
    ys = [y0 + 0.25, -600, -450, -300, -210, y1 - 0.25]
    xs = [x0 + 0.25, *range(-695, 186, 10), x1 - 0.25]
    for x in xs:
        hauteurs = [_dessus(couvre, x, y) for y in ys]
        assert None not in hauteurs, (x, hauteurs)
        assert hauteurs == sorted(hauteurs) and hauteurs[0] < hauteurs[-1] - 80, x
    for y in range(y0 + 5, y1, 10):
        for x in (x0 + 0.25, x1 - 0.25):
            assert _dessus(couvre, x, y) is not None, (x, y)


def test_l_eau_du_joint_entre_deux_volets_s_en_va_dehors(modele):
    """Entre le bout du volet 4 et le pignon 1, une goutte tombe sur
    l’épaulement du pignon, au-dessus de la cloison, qui descend vers dehors."""
    solides = [p.forme for p in modele.pieces if p.groupe == "Toit"]
    pignon = [_piece(modele, "Pignon face 1 1").forme]
    xs = (-725, -600, -500, -350, -250, -205)
    au_fond = [_dessus(solides, x, -190.5) for x in xs]
    assert au_fond == [_dessus(pignon, x, -190.5) for x in xs]
    assert au_fond == sorted(au_fond) and au_fond[0] < 1660
    # Et celle du chapeau y arrive : la rigole est au niveau où l’épaulement commence.
    assert _dessus(solides, 0, -190.5) == pytest.approx(_dessus(pignon, -200.4, -190.5), abs=0.5)
    chapeau = [_piece(modele, "Chapeau 1").forme]
    assert _dessus(chapeau, 0, -20) > _dessus(chapeau, 0, -170) > _dessus(chapeau, 0, -185)


def test_les_places_de_l_energie_sont_un_groupe_a_part_libre_de_toute_piece(modele):
    places = modele.groupe("Places de l’énergie")
    assert [p.designation for p in places] == ["Place du panneau solaire", "Place de la batterie", "Place du boîtier"]
    autres = [p for p in modele.pieces if p.groupe != "Places de l’énergie"]
    for place in places:
        for autre in autres:
            for ouverture in ((0, 0.5, 1) if autre.face else (0,)):
                assert not _touche(place.forme, autre.forme_a(ouverture)), (place.nom, autre.nom)
    publie = cotes(MANGEOIRE)["places_energie_mm"]
    for place, nom in zip(places, ("panneau", "batterie", "boitier")):
        b = place.forme.BoundBox
        assert (b.XLength, b.YLength, b.ZLength) == pytest.approx(tuple(publie[nom].values()))


def test_la_batterie_et_le_boitier_sont_hors_de_portee_le_panneau_sur_le_toit(modele):
    panneau, *caisson = (p.forme.BoundBox for p in modele.groupe("Places de l’énergie"))
    assert panneau.ZMin > _piece(modele, "Chapeau 1").forme.BoundBox.ZMax
    for b in caisson:
        assert b.ZMin >= 1400 and b.ZMax <= 1650
    # Tout autour, les panneaux du centre ; dessous la tablette, dessus le chapeau.
    solides = [p.forme for p in modele.pieces if p.groupe not in HORS_STRUCTURE]
    for x, y, z in product((-135, 0, 135), (-180, -10, 10, 180), (1430, 1640)):
        for vers in (V(1, 0, 0), V(-1, 0, 0), V(0, 1, 0), V(0, -1, 0), V(0, 0, 1), V(0, 0, -1)):
            rayon = Part.makeLine(V(x, y, z), V(x, y, z) + vers * 400)
            assert any(f.BoundBox.intersect(rayon.BoundBox) and rayon.common(f).Length > 0 for f in solides), (x, y, vers)


@pytest.mark.parametrize("bord", [
    (-735, 180, -750, -749.2, 1652, 1656),  # le bas du volet, à hauteur de tête
    (-750, -749, -700, -230, 1760, 1600),  # son bout
    (-750, -749, -199, -193, 1690, 1740),  # le bout du pignon, au-dessus du volet voisin
])
def test_les_bords_du_toit_a_ronger_sont_en_metal(modele, bord):
    x0, x1, y0, y1, z0, z1 = bord
    if z0 > z1:  # le bout du volet suit la pente : une tranche de sa tôle seule
        volet = _piece(modele, "Panneau de volet face 1 1").forme
        assert not _touche(volet, _pave(x0, x1, y0, y1, z1, z0))
        return
    touchees = [p for p in modele.pieces if _touche(p.forme, _pave(*bord))]
    assert touchees and {p.materiau for p in touchees} == {ALUMINIUM}


@pytest.mark.parametrize("sonde", [
    (-700, 180, -750.8, -749.2, 1657.3, 1658.9),  # le haut du bord
    (-752, -748, -752, -748, 1650, 1660),  # le coin, vu d’en haut
    (-750.8, -749.2, -191.8, -190.2, 1690, 1740),  # le bout du pignon
])
def test_les_aretes_du_toit_a_portee_sont_arrondies(modele, sonde):
    assert not any(_touche(p.forme, _pave(*sonde)) for p in modele.groupe("Toit"))


@pytest.mark.parametrize("ouverture", [0, 1])
def test_les_quatre_faces_ont_le_meme_volet(modele, ouverture):
    par_face = [[p for p in modele.groupe("Toit") if f"face {f} " in p.nom] for f in FACES]
    assert sum(map(len, par_face)) == len(modele.groupe("Toit")) - 1  # et le chapeau
    for quarts, face in enumerate(par_face):
        assert [p.designation for p in face] == [p.designation for p in par_face[0]]
        for ici, premiere in zip(face, par_face[0]):
            attendu = premiere.forme_a(ouverture)
            centre = _milieu(attendu)
            for _ in range(quarts):
                centre = V(-centre.y, centre.x, centre.z)
            assert (_milieu(ici.forme_a(ouverture)) - centre).Length < 0.01, ici.nom
            assert ici.forme.Volume == pytest.approx(attendu.Volume, rel=1e-6)
