"""La mangeoire : châssis, parois, centre fixe, cases et leurs lesques,
construits depuis les paramètres.

Repère (mm) : l’axe vertical de la mangeoire en x = y = 0, le sol en z = 0.
Tout se répète sur les quatre faces par quarts de tour : une pièce de face se
décrit une fois, sur la face 1 (celle des y négatifs), par `u` le long de la
face, compté depuis l’axe, et `v` vers l’intérieur, compté depuis l’extérieur.

Les rangées sont en moulinet : chacune part d’un coin et s’arrête contre la
première case de la rangée voisine ; sa dernière cloison ferme le bout des cases de
cette voisine, le centre fixe ferme le reste.
"""

from __future__ import annotations

from dataclasses import dataclass

import FreeCAD

from mangeoire.piece import Collecte, Piece, boite
from parametres import Parametres

CHASSIS, PAROIS, CENTRE, CASES, LESQUES = GROUPES = (
    "Châssis", "Parois", "Centre fixe", "Cases", "Lesques")
FACES = (1, 2, 3, 4)

DOUGLAS = "Douglas"
CONTREPLAQUE = "Contreplaqué extérieur"
FOIN = "Foin"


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


def _chassis(p: Parametres, c: Collecte) -> None:
    """Un cadre de longerons au ras des parois, deux longerons sous le centre
    fixe, et un poteau à chaque coin jusqu’au bord de recharge."""
    d, l, centre = p.cote / 2, p.longeron_largeur, p.centre / 2
    z = p.dessous_chassis, p.dessus_chassis
    section = f"{l} × {p.longeron_hauteur}"
    for y in (-d, d - l):
        c.ajouter(CHASSIS, "Longeron", DOUGLAS, section, p.cote, boite(-d, d, y, y + l, *z))
    for x in (-d, -centre, centre - l, d - l):
        c.ajouter(CHASSIS, "Traverse", DOUGLAS, section, p.cote - 2 * l,
                  boite(x, x + l, -d + l, d - l, *z))
    e = p.epaisseur_paroi
    for face in FACES:
        coin = _sur_face(p, face, -d, -d + e, 0, e)
        c.ajouter(CHASSIS, "Poteau", DOUGLAS, f"{e} × {e}", p.bord_recharge - p.dessus_chassis,
                  boite(*coin, p.dessus_chassis, p.bord_recharge))


def _cloisons(p: Parametres) -> list[tuple[float, float]]:
    """Les bornes en u des cloisons d’une rangée. La dernière est au bout de la
    rangée : les quelques millimètres que le pas entier laisse sont dans sa case."""
    debut = -p.interieur / 2
    bouts = [debut + k * p.pas_reel for k in range(1, p.cases_par_face)] + [debut + p.longueur_rangee]
    return [(u - p.cloison, u) for u in bouts]


def _paroi(p: Parametres, c: Collecte, face: int) -> None:
    """Entre deux poteaux : deux lisses et des montants entre deux peaux. Un
    montant derrière une cloison sur deux, pour la visser."""
    d, e, peau, bois = p.interieur / 2, p.epaisseur_paroi, p.peau_paroi, p.largeur_ossature
    bas, haut, lieu = p.bas_paroi, p.bord_recharge, f"face {face}"
    for nom, v in (("Peau extérieure", 0), ("Peau intérieure", e - peau)):
        c.ajouter(PAROIS, nom, CONTREPLAQUE, f"Contreplaqué {peau} mm, {p.interieur} × {haut - bas}", p.interieur,
                  boite(*_sur_face(p, face, -d, d, v, v + peau), bas, haut), lieu)
    v = peau, e - peau
    section = f"{e - 2 * peau} × {bois}"
    for z in (bas, haut - bois):
        c.ajouter(PAROIS, "Lisse", DOUGLAS, section, p.interieur,
                  boite(*_sur_face(p, face, -d, d, *v), z, z + bois), lieu)
    montants = [-d, d - bois]
    for u0, u1 in _cloisons(p)[::-2]:
        u = (u0 + u1 - bois) / 2
        if all(abs(u - autre) >= bois for autre in montants):
            montants.append(u)
    for u in sorted(montants):
        c.ajouter(PAROIS, "Montant", DOUGLAS, section, haut - bas - 2 * bois,
                  boite(*_sur_face(p, face, u, u + bois, *v), bas + bois, haut - bois), lieu)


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
    """Les cases d’une face, leurs cloisons et une lesque debout dans chacune."""
    v0, v1 = p.epaisseur_paroi, p.epaisseur_paroi + p.longueur_case
    z0, z1, lesque = p.bas_case, p.bord_recharge, p.lesque
    cases, debut = [], -p.interieur / 2
    for u0, u1 in _cloisons(p):
        c.ajouter(CASES, "Cloison", CONTREPLAQUE,
                  f"Contreplaqué {p.cloison} mm, {p.longueur_case} × {p.hauteur_case}", p.longueur_case,
                  boite(*_sur_face(p, face, u0, u1, v0, v1), z0, z1), f"face {face}")
        cases.append(Case(face, *_sur_face(p, face, debut, u0, v0, v1), z0, z1))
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
        _centre(p, collecte, face)
        cases += _rangee(p, collecte, face)
    return Modele(p, collecte.liste(), cases)
