"""Une pièce du modèle : sa forme FreeCAD et ce qu’il faut pour la débiter."""

from __future__ import annotations

import math
from dataclasses import dataclass

import FreeCAD
import Part


@dataclass(frozen=True)
class Piece:
    nom: str  # unique dans le modèle, ex. « Cloison face 1 2 »
    groupe: str  # ce que la vue 3D affiche ou masque, ex. « Cases »
    designation: str  # ex. « Cloison »
    materiau: str
    section: str  # profil ou dimensions, ex. « 60 × 80 »
    longueur_mm: int  # longueur de découpe
    locale: Part.Shape  # la forme dans son propre repère
    position: FreeCAD.Vector  # où son repère est posé dans le modèle (mm)

    @property
    def forme(self) -> Part.Shape:
        """La forme à sa place dans le modèle."""
        forme = self.locale.copy()
        forme.translate(self.position)
        return forme


def boite(x0, x1, y0, y1, z0, z1) -> Part.Shape:
    """Un pavé donné par ses bornes (mm)."""
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, FreeCAD.Vector(x0, y0, z0))


def _contour(sommets) -> Part.Wire:
    """Un contour fermé dans le plan z = 0, depuis ses sommets (a, b) ou
    (a, b, rayon) : un rayon arrondit le coin."""
    points = [(FreeCAD.Vector(s[0], s[1], 0), s[2] if len(s) > 2 else 0) for s in sommets]
    bouts = []  # par coin : où le contour y entre, par où il passe, où il en sort
    for i, (coin, rayon) in enumerate(points):
        avant = (points[i - 1][0] - coin).normalize()
        apres = (points[(i + 1) % len(points)][0] - coin).normalize()
        demi = avant.getAngle(apres) / 2
        if rayon:
            recul = rayon / math.tan(demi)
            milieu = coin + (avant + apres).normalize() * (rayon / math.sin(demi) - rayon)
            bouts.append((coin + avant * recul, milieu, coin + apres * recul))
        else:
            bouts.append((coin, None, coin))
    aretes = []
    for i, (entree, milieu, sortie) in enumerate(bouts):
        if milieu is not None:
            aretes.append(Part.Arc(entree, milieu, sortie).toShape())
        aretes.append(Part.makeLine(sortie, bouts[(i + 1) % len(bouts)][0]))
    return Part.Wire(aretes)


def profil_vertical(sommets, z0, z1) -> Part.Shape:
    """Un profilé debout : sa section, en (x, y), de z0 à z1."""
    forme = Part.Face(_contour(sommets)).extrude(FreeCAD.Vector(0, 0, z1 - z0))
    forme.translate(FreeCAD.Vector(0, 0, z0))
    return forme


def profil_couche(sommets, x0, x1) -> Part.Shape:
    """Un profilé couché le long de x : sa section, en (y, z), de x0 à x1."""
    forme = profil_vertical(sommets, x0, x1)
    # Permutation circulaire des axes : (a, b, long) devient (y, z, x).
    forme.transformShape(FreeCAD.Matrix(0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0), True)
    return forme


class Collecte:
    """Rassemble les pièces par groupe et leur donne un nom unique :
    « <désignation> <lieu> <n> »."""

    def __init__(self, groupes: tuple[str, ...]):
        self.groupes = groupes
        self.par_groupe: dict[str, list[Piece]] = {g: [] for g in groupes}
        self.compte: dict[str, int] = {}

    def ajouter(self, groupe, designation, materiau, section, longueur,
                forme: Part.Shape, lieu="") -> Piece:
        """`forme` est déjà à sa place : le repère de la pièce est posé au coin
        bas de sa boîte englobante (au millième de mm, pour un export stable)."""
        cle = f"{designation} {lieu}".strip()
        self.compte[cle] = self.compte.get(cle, 0) + 1
        b = forme.BoundBox
        position = FreeCAD.Vector(round(b.XMin, 3), round(b.YMin, 3), round(b.ZMin, 3))
        locale = forme.copy()
        locale.translate(-position)
        piece = Piece(f"{cle} {self.compte[cle]}", groupe, designation, materiau, section,
                      round(longueur), locale, position)
        self.par_groupe[groupe].append(piece)
        return piece

    def liste(self) -> list[Piece]:
        return [piece for g in self.groupes for piece in self.par_groupe[g]]
