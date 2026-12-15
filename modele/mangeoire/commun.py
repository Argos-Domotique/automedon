"""Ce que partagent les modules qui dessinent la mangeoire : les groupes de la
vue 3D, les matériaux, et le repère d’une face (voir mangeoire/modele.py)."""

from __future__ import annotations

import FreeCAD
import Part

from parametres import Parametres

CHASSIS, PAROIS, BACS, CENTRE, CASES, TOIT, ROUES, TIMON, TRAPPES, ENERGIE, LESQUES = GROUPES = (
    "Châssis", "Parois", "Bacs", "Centre fixe", "Cases", "Toit", "Roues", "Timon", "Places des trappes",
    "Places de l’énergie", "Lesques")
# Ce que la vue 3D montre sans que ce soit une pièce à construire.
HORS_STRUCTURE = (TRAPPES, ENERGIE, LESQUES)
FACES = (1, 2, 3, 4)

DOUGLAS = "Douglas"
CONTREPLAQUE = "Contreplaqué extérieur"
ALUMINIUM = "Aluminium"
INOX = "Acier inoxydable"
ACIER = "Acier galvanisé"
CAOUTCHOUC = "Caoutchouc"
FOIN = "Foin"
RESERVE = "Place réservée"  # un vide à garder, pas une pièce à acheter


def sur_face(p: Parametres, face: int, u0, u1, v0, v1) -> tuple[float, float, float, float]:
    """Les bornes x0, x1, y0, y1 d’un rectangle décrit sur la face 1. Calculées
    sur les bornes, pas par une rotation de la forme : elles restent exactes."""
    x0, x1, y0, y1 = u0, u1, v0 - p.cote / 2, v1 - p.cote / 2
    for _ in range(face - 1):
        x0, x1, y0, y1 = -y1, -y0, x0, x1
    return x0, x1, y0, y1


def poser(p: Parametres, face: int, forme: Part.Shape) -> Part.Shape:
    """Pose sur sa face une forme décrite en (u, v, z) sur la face 1."""
    forme.translate(FreeCAD.Vector(0, -p.cote / 2, 0))
    if face > 1:
        forme.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), 90 * (face - 1))
    return forme
