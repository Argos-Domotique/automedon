"""Une pièce du modèle : sa forme FreeCAD et ce qu’il faut pour la débiter."""

from __future__ import annotations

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
