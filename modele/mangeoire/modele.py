"""La mangeoire : châssis, parois, bacs, centre fixe, cases, places réservées
aux trappes et lesques, construits depuis les paramètres.

Repère (mm) : l’axe vertical de la mangeoire en x = y = 0, le sol en z = 0.
Tout se répète sur les quatre faces par quarts de tour : une pièce de face se
décrit une fois, sur la face 1 (celle des y négatifs), par `u` le long de la
face, compté depuis l’axe, et `v` vers l’intérieur, compté depuis l’extérieur.

Les rangées sont en moulinet : chacune part d’un coin et s’arrête contre la
première case de la rangée voisine ; sa dernière cloison ferme le bout des cases de
cette voisine, le centre fixe ferme le reste.

Les bacs suivent le même moulinet, un sous chaque rangée. Vue de dehors, une
face montre donc son ouverture, large comme sa rangée, puis la joue qui ferme
le bout du bac voisin. Elle monte jusqu’à la paroi : au-dessus d’un fond en
pente, un bord bas laisserait un passage en coin où une tête se prendrait.

Ce qu’un cheval peut ronger est coiffé d’un profilé d’aluminium en U, aux
arêtes arrondies, encastré dans le bois pour ne pas dépasser.
"""

from __future__ import annotations

from dataclasses import dataclass

import FreeCAD
import Part

from mangeoire.piece import Collecte, Piece, boite, profil_couche, profil_vertical
from parametres import Parametres

CHASSIS, PAROIS, BACS, CENTRE, CASES, TRAPPES, LESQUES = GROUPES = (
    "Châssis", "Parois", "Bacs", "Centre fixe", "Cases", "Places des trappes", "Lesques")
FACES = (1, 2, 3, 4)

DOUGLAS = "Douglas"
CONTREPLAQUE = "Contreplaqué extérieur"
ALUMINIUM = "Aluminium"
FOIN = "Foin"
RESERVE = "Place réservée"  # un vide à garder, pas une pièce à acheter


@dataclass(frozen=True)
class Case:
    """Le volume libre d’une case, cloison déduite (mm, repère du modèle)."""
    face: int
    x0: float
    x1: float
    y0: float
    y1: float
    z0: float
    z1: float


@dataclass(frozen=True)
class Modele:
    parametres: Parametres
    pieces: list[Piece]
    cases: list[Case]

    def groupes(self) -> list[str]:
        return [g for g in GROUPES if any(p.groupe == g for p in self.pieces)]

    def groupe(self, groupe: str) -> list[Piece]:
        return [p for p in self.pieces if p.groupe == groupe]

    def boite_englobante(self) -> FreeCAD.BoundBox:
        b = FreeCAD.BoundBox()
        for piece in self.pieces:
            b.add(piece.forme.BoundBox)
        return b


def _sur_face(p: Parametres, face: int, u0, u1, v0, v1) -> tuple[float, float, float, float]:
    """Les bornes x0, x1, y0, y1 d’un rectangle décrit sur la face 1. Calculées
    sur les bornes, pas par une rotation de la forme : elles restent exactes."""
    x0, x1, y0, y1 = u0, u1, v0 - p.cote / 2, v1 - p.cote / 2
    for _ in range(face - 1):
        x0, x1, y0, y1 = -y1, -y0, x0, x1
    return x0, x1, y0, y1


def _poser(p: Parametres, face: int, forme: Part.Shape) -> Part.Shape:
    """Pose sur sa face une forme décrite en (u, v, z) sur la face 1."""
    forme.translate(FreeCAD.Vector(0, -p.cote / 2, 0))
    if face > 1:
        forme.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), 90 * (face - 1))
    return forme


def _coiffe(p: Parametres, a0, a1, ouvert, ferme, rond0=True, rond1=True) -> tuple[list, list]:
    """Les sections d’un profilé en U et du bois qui le remplit. Le U va de a0
    à a1, ses ailes de `ouvert` à `ferme`, où est son dos ; `rond0` et `rond1`
    arrondissent le dos côté a0 et côté a1."""
    t = p.protection
    fond = ferme - t if ferme > ouvert else ferme + t
    r0, r1 = p.arrondi * rond0, p.arrondi * rond1
    i0, i1 = max(r0 - t, 0), max(r1 - t, 0)
    ame = [(a0 + t, ouvert), (a0 + t, fond, i0), (a1 - t, fond, i1), (a1 - t, ouvert)]
    metal = [(a0, ouvert), (a0, ferme, r0), (a1, ferme, r1), (a1, ouvert), *reversed(ame)]
    return metal, ame


def _arrondir(p: Parametres, forme: Part.Shape, *plans) -> Part.Shape:
    """Arrondit les arêtes communes à deux des plans donnés, (axe, valeur)."""
    def sur(arete, axe, valeur):
        return all(abs(getattr(s.Point, axe) - valeur) < 1e-6 for s in arete.Vertexes)

    return forme.makeFillet(p.arrondi, [a for a in forme.Edges if sum(sur(a, *plan) for plan in plans) == 2])


def _chassis(p: Parametres, c: Collecte) -> None:
    """Un cadre de longerons au ras des parois, deux longerons sous le centre
    fixe, et un poteau à chaque coin jusqu’au bord de recharge. Le poteau est
    coiffé de métal sur toute sa hauteur : il borde l’ouverture d’une face."""
    d, l, centre = p.cote / 2, p.longeron_largeur, p.centre / 2
    z = p.dessous_chassis, p.dessus_chassis
    section = f"{l} × {p.longeron_hauteur}"
    for y in (-d, d - l):
        dehors = -d if y < 0 else d
        c.ajouter(CHASSIS, "Longeron", DOUGLAS, section, p.cote, _arrondir(
            p, boite(-d, d, y, y + l, *z), ("y", dehors), ("z", z[0]), ("x", -d), ("x", d)))
    for x in (-d, -centre, centre - l, d - l):
        traverse = boite(x, x + l, -d + l, d - l, *z)
        if x in (-d, d - l):  # les deux du milieu sont hors de portée
            traverse = _arrondir(p, traverse, ("z", z[0]), ("x", -d), ("x", d))
        c.ajouter(CHASSIS, "Traverse", DOUGLAS, section, p.cote - 2 * l, traverse)
    e, t = p.epaisseur_paroi, p.protection
    metal, ame = _coiffe(p, -d, -d + e, e, 0)
    hauteur = p.dessus_chassis, p.bord_recharge
    for face in FACES:
        c.ajouter(CHASSIS, "Poteau", DOUGLAS, f"{e - 2 * t} × {e - t}", hauteur[1] - hauteur[0],
                  _poser(p, face, profil_vertical(ame, *hauteur)))
        c.ajouter(CHASSIS, "Protection de poteau", ALUMINIUM, f"U {e} × {e} × {t}", hauteur[1] - hauteur[0],
                  _poser(p, face, profil_vertical(metal, *hauteur)))


def _cloisons(p: Parametres) -> list[tuple[float, float]]:
    """Les bornes en u des cloisons d’une rangée. La dernière est au bout de la
    rangée : les quelques millimètres que le pas entier laisse sont dans sa case."""
    debut = -p.interieur / 2
    bouts = [debut + k * p.pas_reel for k in range(1, p.cases_par_face)] + [debut + p.longueur_rangee]
    return [(u - p.cloison, u) for u in bouts]


def _panneau(p: Parametres, c: Collecte, groupe: str, lieu: str, face: int, u0, u1, z0, z1) -> None:
    """Deux peaux de contreplaqué dans l’épaisseur de la paroi ; l’ossature
    s’ajoute entre elles."""
    e, peau = p.epaisseur_paroi, p.peau_paroi
    for nom, v in (("Peau extérieure", 0), ("Peau intérieure", e - peau)):
        c.ajouter(groupe, nom if groupe == PAROIS else f"{nom} de joue", CONTREPLAQUE,
                  f"Contreplaqué {peau} mm, {u1 - u0:g} × {z1 - z0}", max(u1 - u0, z1 - z0),
                  boite(*_sur_face(p, face, u0, u1, v, v + peau), z0, z1), lieu)


def _paroi(p: Parametres, c: Collecte, face: int) -> None:
    """Entre deux poteaux : deux lisses et des montants entre deux peaux. Un
    montant derrière une cloison sur deux, pour la visser. La lisse basse,
    au-dessus de la tête du cheval, est coiffée de métal."""
    d, e, peau, bois, t = p.interieur / 2, p.epaisseur_paroi, p.peau_paroi, p.largeur_ossature, p.protection
    bas, haut, lieu = p.bas_paroi, p.bord_recharge, f"face {face}"
    metal, ame = _coiffe(p, 0, e, bas + bois, bas)
    c.ajouter(PAROIS, "Lisse basse", DOUGLAS, f"{e - 2 * t} × {bois - t}", p.interieur,
              _poser(p, face, profil_couche(ame, -d, d)), lieu)
    c.ajouter(PAROIS, "Protection de paroi", ALUMINIUM, f"U {e} × {bois} × {t}", p.interieur,
              _poser(p, face, profil_couche(metal, -d, d)), lieu)
    _panneau(p, c, PAROIS, lieu, face, -d, d, bas + bois, haut)
    v = peau, e - peau
    section = f"{e - 2 * peau} × {bois}"
    c.ajouter(PAROIS, "Lisse haute", DOUGLAS, section, p.interieur,
              boite(*_sur_face(p, face, -d, d, *v), haut - bois, haut), lieu)
    montants = [-d, d - bois]
    for u0, u1 in _cloisons(p)[::-2]:
        u = (u0 + u1 - bois) / 2
        if all(abs(u - autre) >= bois for autre in montants):
            montants.append(u)
    for u in sorted(montants):
        c.ajouter(PAROIS, "Montant", DOUGLAS, section, haut - bas - 2 * bois,
                  boite(*_sur_face(p, face, u, u + bois, *v), bas + bois, haut - bois), lieu)


def _trous_du_fond(p: Parametres, u0: float, u1: float) -> list[float]:
    """Où percer le fond, en u : tous les 15 cm environ au point bas, sauf
    au-dessus des longerons du châssis, que l’eau mouillerait."""
    l, centre, marge = p.longeron_largeur, p.centre / 2, p.percage_fond
    libres, debut = [], max(u0, -p.cote / 2 + l)
    for obstacle in (-centre, centre - l):
        libres.append((debut, min(obstacle, u1)))
        debut = obstacle + l
    libres.append((debut, u1))
    trous = []
    for a, b in libres:
        place = b - a - 2 * marge
        if place > 0:
            n = max(1, round(place / 150))
            trous += [a + marge + place * (k + 0.5) / n for k in range(n)]
    return trous


def _fond(p: Parametres, c: Collecte, face: int, u0: float, u1: float) -> None:
    """Le fond incliné et percé, l’égouttoir qui ramène l’eau du bord vers les
    trous, et dessous une lambourde au fond et des raidisseurs."""
    e, bois, largeur, lieu = p.epaisseur_paroi, p.largeur_ossature, u1 - u0, f"face {face}"
    v1 = e + p.longueur_case

    def dessous(v):
        return p.dessus_fond(v) - p.epaisseur_fond_verticale

    fond = profil_couche([(e, p.dessus_fond(e)), (v1, p.dessus_fond(v1)), (v1, dessous(v1)), (e, dessous(e))], u0, u1)
    rayon = p.percage_fond / 2
    for u in _trous_du_fond(p, u0, u1):
        fond = fond.cut(Part.makeCylinder(rayon, p.fond_arriere, FreeCAD.Vector(u, p.point_bas + rayon, 0)))
    rampant = round(p.longueur_case * (1 + p.pente_fond ** 2) ** 0.5)
    c.ajouter(BACS, "Fond du bac", CONTREPLAQUE, f"Contreplaqué {p.epaisseur_fond} mm, {largeur:g} × {rampant}",
              largeur, _poser(p, face, fond), lieu)

    bas, haut = p.point_bas, p.haut_egouttoir
    c.ajouter(BACS, "Égouttoir", DOUGLAS, f"Coin de {bas - e} × {haut - p.fond_avant:.0f}", largeur, _poser(
        p, face, profil_couche([(e, p.dessus_fond(e)), (e, haut), (bas, p.dessus_fond(bas))], u0, u1)), lieu)

    v = v1 - bois
    c.ajouter(BACS, "Lambourde", DOUGLAS, f"{bois} × {dessous(v1) - dessous(v) + bois:.0f}", largeur, _poser(
        p, face, profil_couche([(v, dessous(v) - bois), (v, dessous(v)), (v1, dessous(v1)), (v1, dessous(v) - bois)],
                               u0, u1)), lieu)
    # Posés sous le fond, ils s’arrêtent avant le châssis et laissent tomber l’eau.
    debut = max(p.point_bas + p.percage_fond + 10,
                e + (p.dessus_chassis + bois - dessous(e)) / p.pente_fond)
    n = max(1, round(largeur / 300) - 1)
    for k in range(1, n + 1):
        u = u0 + k * largeur / (n + 1) - bois / 2
        c.ajouter(BACS, "Raidisseur", DOUGLAS, f"{bois} × {bois}", (v - debut) * (1 + p.pente_fond ** 2) ** 0.5,
                  _poser(p, face, profil_couche([(debut, dessous(debut) - bois), (debut, dessous(debut)),
                                                 (v, dessous(v)), (v, dessous(v) - bois)], u, u + bois)), lieu)


def _bac(p: Parametres, c: Collecte, face: int) -> None:
    """Le bac d’une face, sous sa rangée : son fond, le bord où mange le
    cheval, la séparation avec le bac voisin, et la joue de ce voisin, qui
    occupe le reste de la face."""
    e, bois, t, peau, lieu = p.epaisseur_paroi, p.largeur_ossature, p.protection, p.peau_paroi, f"face {face}"
    u0, u2 = -p.interieur / 2, p.interieur / 2
    cloison = _cloisons(p)[-1]
    u1 = cloison[0]
    bas, haut = p.dessus_chassis, p.bas_paroi
    _fond(p, c, face, u0, u1)

    # Le bord : une planche entaillée en haut pour loger son profilé.
    epaule = p.bord_bac - bois
    metal, ame = _coiffe(p, 0, e, epaule, p.bord_bac)
    c.ajouter(BACS, "Bord du bac", DOUGLAS, f"{e} × {p.bord_bac - t - bas}", u1 - u0,
              _poser(p, face, profil_couche([(0, bas), (0, epaule), *ame, (e, epaule), (e, bas)], u0, u1)), lieu)
    c.ajouter(BACS, "Protection du bord", ALUMINIUM, f"U {e} × {bois} × {t}", u1 - u0,
              _poser(p, face, profil_couche(metal, u0, u1)), lieu)

    # Dans l’alignement de la dernière cloison, jusqu’à elle.
    c.ajouter(BACS, "Séparation", CONTREPLAQUE,
              f"Contreplaqué {p.cloison} mm, {p.bas_case - bas} × {p.longueur_case}", p.bas_case - bas,
              boite(*_sur_face(p, face, *cloison, e, e + p.longueur_case), bas, p.bas_case), lieu)

    # La joue. Son profilé n’est arrondi que dehors : dedans, il affleure la séparation.
    metal, ame = _coiffe(p, 0, e, u1 + bois, u1, rond1=False)
    c.ajouter(BACS, "Montant de joue", DOUGLAS, f"{e - 2 * t} × {bois - t}", haut - bas,
              _poser(p, face, profil_vertical([(u, v, *r) for v, u, *r in ame], bas, haut)), lieu)
    c.ajouter(BACS, "Protection de joue", ALUMINIUM, f"U {e} × {bois} × {t}", haut - bas,
              _poser(p, face, profil_vertical([(u, v, *r) for v, u, *r in metal], bas, haut)), lieu)
    _panneau(p, c, BACS, lieu, face, u1 + bois, u2, bas, haut)
    v = peau, e - peau
    section = f"{e - 2 * peau} × {bois}"
    for z in (bas, haut - bois):
        c.ajouter(BACS, "Lisse de joue", DOUGLAS, section, u2 - u1 - bois,
                  boite(*_sur_face(p, face, u1 + bois, u2, *v), z, z + bois), lieu)
    c.ajouter(BACS, "Montant de joue", DOUGLAS, section, haut - bas - 2 * bois,
              boite(*_sur_face(p, face, u2 - bois, u2, *v), bas + bois, haut - bois), lieu)


def _centre(p: Parametres, c: Collecte, face: int) -> None:
    """Un caisson du châssis au bord de recharge : un panneau par face, en
    moulinet lui aussi, et un tasseau dans chaque angle."""
    demi, ep, bois = p.centre / 2, p.panneau_centre, p.tasseau_centre
    v = p.cote / 2 - demi
    bas, haut = p.dessus_chassis, p.bord_recharge
    c.ajouter(CENTRE, "Panneau du centre", CONTREPLAQUE, f"Contreplaqué {ep} mm, {haut - bas} × {p.centre - ep}",
              haut - bas, boite(*_sur_face(p, face, -demi, demi - ep, v, v + ep), bas, haut))
    angle = -demi + ep
    c.ajouter(CENTRE, "Tasseau du centre", DOUGLAS, f"{bois} × {bois}", haut - bas,
              boite(*_sur_face(p, face, angle, angle + bois, v + ep, v + ep + bois), bas, haut))


def _rangee(p: Parametres, c: Collecte, face: int) -> list[Case]:
    """Les cases d’une face, leurs cloisons, la place de leur trappe dessous et
    une lesque debout dans chacune."""
    v0, v1 = p.epaisseur_paroi, p.epaisseur_paroi + p.longueur_case
    z0, z1, lesque = p.bas_case, p.bord_recharge, p.lesque
    cases, debut = [], -p.interieur / 2
    for u0, u1 in _cloisons(p):
        c.ajouter(CASES, "Cloison", CONTREPLAQUE,
                  f"Contreplaqué {p.cloison} mm, {p.longueur_case} × {p.hauteur_case}", p.longueur_case,
                  boite(*_sur_face(p, face, u0, u1, v0, v1), z0, z1), f"face {face}")
        cases.append(Case(face, *_sur_face(p, face, debut, u0, v0, v1), z0, z1))
        c.ajouter(TRAPPES, "Place de la trappe", RESERVE,
                  f"{u0 - debut:g} × {p.longueur_case} × {p.place_trappe}", p.longueur_case,
                  boite(*_sur_face(p, face, debut, u0, v0, v1), p.bas_paroi, z0), f"face {face}")
        u = (debut + u0 - lesque.epaisseur) / 2
        v = (v0 + v1 - lesque.longueur) / 2
        c.ajouter(LESQUES, "Lesque", FOIN, f"{lesque.longueur} × {lesque.hauteur} × {lesque.epaisseur}",
                  lesque.longueur,
                  boite(*_sur_face(p, face, u, u + lesque.epaisseur, v, v + lesque.longueur),
                        z0, z0 + lesque.hauteur), f"face {face}")
        debut = u1
    return cases


def construire(p: Parametres) -> Modele:
    collecte = Collecte(GROUPES)
    _chassis(p, collecte)
    cases = []
    for face in FACES:
        _paroi(p, collecte, face)
        _bac(p, collecte, face)
        _centre(p, collecte, face)
        cases += _rangee(p, collecte, face)
    return Modele(p, collecte.liste(), cases)
