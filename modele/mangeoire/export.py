"""La vue 3D de la mangeoire en glTF 2.0 binaire (.glb) : un nœud par groupe,
un nœud enfant par pièce, un matériau 3D par matériau réel.

Copié de thyra (modele/porte/export.py) et réduit. La sortie est déterministe
(coordonnées arrondies au dixième de millimètre, normales au millième, ordre
fixe) ; la CI régénère et compare avec les livrables commités
(comparer_livrables.py).
"""

from __future__ import annotations

import json
import math
import struct
from array import array
from dataclasses import dataclass

import MeshPart

from mangeoire.cotes import cotes
from mangeoire.modele import ALUMINIUM, CONTREPLAQUE, DOUGLAS, FOIN, RESERVE, Modele
from mangeoire.piece import Piece

TOLERANCE_MAILLAGE = 0.2  # écart de corde de la triangulation (mm)
# Entre deux facettes d’un arrondi (radians). Sans cette borne, FreeCAD découpe
# chaque quart de tour en 16 : le fichier décuple pour des arrondis de 10 mm.
ANGLE_MAILLAGE = 0.4
DECIMALES = 4  # en mètres : au dixième de millimètre


@dataclass(frozen=True)
class Rendu:
    """L’aspect d’un matériau réel : couleur (RVB linéaire), brillance et
    opacité (moins de 1 : on voit au travers)."""
    couleur: tuple[float, float, float]
    metal: float
    rugosite: float
    opacite: float = 1.0


# Un rendu par matériau du modèle, sans couleur par défaut : un nouveau
# matériau doit être ajouté ici (l’export le refuse sinon).
MATERIAUX = {
    DOUGLAS: Rendu((0.50, 0.24, 0.11), 0.0, 0.75),
    CONTREPLAQUE: Rendu((0.72, 0.50, 0.28), 0.0, 0.70),
    ALUMINIUM: Rendu((0.60, 0.62, 0.64), 0.9, 0.40),
    RESERVE: Rendu((0.80, 0.10, 0.05), 0.0, 0.90, opacite=0.35),
    FOIN: Rendu((0.42, 0.45, 0.12), 0.0, 0.95),
}


def _materiau(nom: str) -> dict:
    if nom not in MATERIAUX:
        raise KeyError(f"matériau sans rendu dans la vue 3D : {nom!r} ; l’ajouter à export.MATERIAUX")
    rendu = MATERIAUX[nom]
    materiau = {"name": nom, "pbrMetallicRoughness": {
        "baseColorFactor": [*rendu.couleur, rendu.opacite],
        "metallicFactor": rendu.metal,
        "roughnessFactor": rendu.rugosite,
    }}
    if rendu.opacite < 1:
        materiau["alphaMode"] = "BLEND"
    return materiau


def _sommet(v) -> tuple[float, float, float]:
    """FreeCAD (mm, z vers le haut) → glTF (m, y vers le haut)."""
    return (round(v.x / 1000, DECIMALES) + 0.0, round(v.z / 1000, DECIMALES) + 0.0,
            round(-v.y / 1000, DECIMALES) + 0.0)


def _triangles(forme) -> tuple[array, array]:
    """Positions et normales à plat (un sommet par coin de triangle)."""
    points, faces = MeshPart.meshFromShape(
        Shape=forme, LinearDeflection=TOLERANCE_MAILLAGE, AngularDeflection=ANGLE_MAILLAGE, Relative=False).Topology
    sommets = [_sommet(p) for p in points]
    positions, normales = array("f"), array("f")
    for a, b, c in faces:
        pa, pb, pc = sommets[a], sommets[b], sommets[c]
        u = [pb[i] - pa[i] for i in range(3)]
        w = [pc[i] - pa[i] for i in range(3)]
        n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        norme = math.sqrt(sum(x * x for x in n))
        if norme < 1e-12:
            continue  # triangle dégénéré après arrondi
        n = tuple(round(x / norme, 3) + 0.0 for x in n)
        for p in (pa, pb, pc):
            positions.extend(p)
            normales.extend(n)
    return positions, normales


def _extras(piece: Piece) -> dict:
    return {
        "designation": piece.designation,
        "section": piece.section,
        "materiau": piece.materiau,
        "longueur_mm": piece.longueur_mm,
    }


def _chunk(type_: bytes, contenu: bytes, bourrage: bytes) -> bytes:
    contenu += bourrage * (-len(contenu) % 4)
    return struct.pack("<I4s", len(contenu), type_) + contenu


class Tampon:
    """Les données binaires d’un .glb : chaque liste de sommets ou de normales
    y prend une vue et un accesseur, puis le fichier s’écrit."""

    def __init__(self) -> None:
        self.donnees = bytearray()
        self.vues: list[dict] = []
        self.accesseurs: list[dict] = []

    def ajouter(self, valeurs: array, avec_bornes: bool = False) -> int:
        """Le numéro de l’accesseur ; glTF veut les bornes des positions."""
        self.donnees.extend(b"\x00" * (-len(self.donnees) % 4))
        octets = valeurs.tobytes()
        self.vues.append({"buffer": 0, "byteOffset": len(self.donnees), "byteLength": len(octets),
                          "target": 34962})
        self.donnees.extend(octets)
        accesseur = {"bufferView": len(self.vues) - 1, "componentType": 5126,
                     "count": len(valeurs) // 3, "type": "VEC3"}
        if avec_bornes:
            accesseur["min"] = [min(valeurs[i::3]) for i in range(3)]
            accesseur["max"] = [max(valeurs[i::3]) for i in range(3)]
        self.accesseurs.append(accesseur)
        return len(self.accesseurs) - 1

    def glb(self, scene: dict, noeuds: list[dict], maillages: list[dict], materiaux: list[dict]) -> bytes:
        document = {
            "asset": {"version": "2.0", "generator": "automedon/modele"},
            "scene": 0,
            "scenes": [scene],
            "nodes": noeuds,
            "meshes": maillages,
            "materials": materiaux,
            "accessors": self.accesseurs,
            "bufferViews": self.vues,
            "buffers": [{"byteLength": len(self.donnees)}],
        }
        texte = json.dumps(document, ensure_ascii=False, separators=(",", ":"))
        chunks = (_chunk(b"JSON", texte.encode("utf-8"), b" ")
                  + _chunk(b"BIN\x00", bytes(self.donnees), b"\x00"))
        return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks


def glb(modele: Modele) -> bytes:
    """Le modèle en glTF 2.0 binaire : un nœud par groupe, un nœud enfant par
    pièce (ses données dans ses extras), et les cotes publiées dans les extras
    de la scène."""
    tampon = Tampon()
    maillages, noeuds, racines = [], [], []
    noms = list(dict.fromkeys(p.materiau for p in modele.pieces))
    materiaux = [_materiau(nom) for nom in noms]
    for groupe in modele.groupes():
        enfants = []
        for piece in modele.groupe(groupe):
            positions, normales = _triangles(piece.locale)
            maillages.append({"name": piece.designation, "primitives": [{
                "attributes": {"POSITION": tampon.ajouter(positions, avec_bornes=True),
                               "NORMAL": tampon.ajouter(normales)},
                "material": noms.index(piece.materiau)}]})
            noeuds.append({"name": piece.nom, "mesh": len(maillages) - 1,
                           "translation": list(_sommet(piece.position)),
                           "extras": _extras(piece)})
            enfants.append(len(noeuds) - 1)
        noeuds.append({"name": groupe, "children": enfants})
        racines.append(len(noeuds) - 1)
    scene = {"name": "Mangeoire", "nodes": racines, "extras": cotes(modele.parametres)}
    return tampon.glb(scene, noeuds, maillages, materiaux)
