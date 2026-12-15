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
from mangeoire.commun import ACIER, ALUMINIUM, CAOUTCHOUC, CONTREPLAQUE, DOUGLAS, FACES, FOIN, INOX, RESERVE
from mangeoire.modele import Modele
from mangeoire.piece import Piece

TOLERANCE_MAILLAGE = 0.2  # écart de corde de la triangulation (mm)
# Entre deux facettes d’un arrondi (radians). Sans cette borne, FreeCAD découpe
# chaque quart de tour en 16 : le fichier décuple pour des arrondis de 10 mm.
ANGLE_MAILLAGE = 0.4
DECIMALES = 4  # en mètres : au dixième de millimètre
# Images clés de l’ouverture d’un volet : entre deux, la béquille irait tout
# droit au lieu de suivre son arc.
IMAGES = 9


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
    INOX: Rendu((0.45, 0.46, 0.48), 1.0, 0.30),
    ACIER: Rendu((0.38, 0.40, 0.42), 0.9, 0.50),
    CAOUTCHOUC: Rendu((0.03, 0.03, 0.03), 0.0, 0.90),
    RESERVE: Rendu((0.80, 0.10, 0.05), 0.0, 0.90, opacite=0.35),
    FOIN: Rendu((0.42, 0.45, 0.12), 0.0, 0.95),
}


def _materiau(nom: str) -> dict:
    if nom not in MATERIAUX:
        raise KeyError(f"matériau sans rendu dans la vue 3D : {nom!r} ; l’ajouter à export.MATERIAUX")
    return materiau_gltf(nom, MATERIAUX[nom])


def materiau_gltf(nom: str, rendu: Rendu) -> dict:
    materiau = {"name": nom, "pbrMetallicRoughness": {
        "baseColorFactor": [*rendu.couleur, rendu.opacite],
        "metallicFactor": rendu.metal,
        "roughnessFactor": rendu.rugosite,
    }}
    if rendu.opacite < 1:
        materiau["alphaMode"] = "BLEND"
    return materiau


def sommet(v, decimales: int = DECIMALES) -> tuple[float, float, float]:
    """FreeCAD (mm, z vers le haut) → glTF (m, y vers le haut)."""
    return (round(v.x / 1000, decimales) + 0.0, round(v.z / 1000, decimales) + 0.0,
            round(-v.y / 1000, decimales) + 0.0)


def triangles(forme, decimales: int = DECIMALES) -> tuple[array, array]:
    """Positions et normales à plat (un sommet par coin de triangle)."""
    points, faces = MeshPart.meshFromShape(
        Shape=forme, LinearDeflection=TOLERANCE_MAILLAGE, AngularDeflection=ANGLE_MAILLAGE, Relative=False).Topology
    sommets = [sommet(p, decimales) for p in points]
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

    def ajouter(self, valeurs: array, avec_bornes: bool = False, type_: str = "VEC3", sommets: bool = True) -> int:
        """Le numéro de l’accesseur ; glTF veut les bornes des positions et
        des temps. `sommets` est faux pour les données d’une animation."""
        largeur = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[type_]
        self.donnees.extend(b"\x00" * (-len(self.donnees) % 4))
        octets = valeurs.tobytes()
        vue = {"buffer": 0, "byteOffset": len(self.donnees), "byteLength": len(octets)}
        self.vues.append({**vue, "target": 34962} if sommets else vue)
        self.donnees.extend(octets)
        accesseur = {"bufferView": len(self.vues) - 1, "componentType": 5126,
                     "count": len(valeurs) // largeur, "type": type_}
        if avec_bornes:
            accesseur["min"] = [min(valeurs[i::largeur]) for i in range(largeur)]
            accesseur["max"] = [max(valeurs[i::largeur]) for i in range(largeur)]
        self.accesseurs.append(accesseur)
        return len(self.accesseurs) - 1

    def glb(self, scene: dict, noeuds: list[dict], maillages: list[dict], materiaux: list[dict],
            animations: list[dict]) -> bytes:
        document = {
            "asset": {"version": "2.0", "generator": "automedon/modele"},
            "scene": 0,
            "scenes": [scene],
            "nodes": noeuds,
            "meshes": maillages,
            "materials": materiaux,
            **({"animations": animations} if animations else {}),  # glTF refuse une liste vide
            "accessors": self.accesseurs,
            "bufferViews": self.vues,
            "buffers": [{"byteLength": len(self.donnees)}],
        }
        texte = json.dumps(document, ensure_ascii=False, separators=(",", ":"))
        chunks = (_chunk(b"JSON", texte.encode("utf-8"), b" ")
                  + _chunk(b"BIN\x00", bytes(self.donnees), b"\x00"))
        return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks


def _quaternion(rotation) -> tuple[float, ...]:
    """FreeCAD (z vers le haut) → glTF (y vers le haut)."""
    x, y, z, w = rotation.Q
    return x, z, -y, w


def _animations(tampon: Tampon, mobiles: list[tuple[int, Piece]]) -> list[dict]:
    """Une animation d’une seconde par volet, de fermé à ouvert. `mobiles` :
    chaque pièce qui bouge, avec le numéro de son nœud."""
    instants = [k / (IMAGES - 1) for k in range(IMAGES)]
    temps = tampon.ajouter(array("f", instants), True, "SCALAR", sommets=False)
    animations = []
    for face in FACES:
        pistes, canaux = [], []
        for noeud, piece in mobiles:
            if piece.face != face:
                continue
            positions, rotations, avant = array("f"), array("f"), None
            for instant in instants:
                pose = piece.pose(instant)
                q = _quaternion(pose.Rotation)
                if avant and sum(a * b for a, b in zip(q, avant)) < 0:
                    q = tuple(-c for c in q)  # q et −q disent la même rotation : garder le court chemin
                avant = q
                positions.extend(sommet(pose.Base))
                rotations.extend(round(c, 6) + 0.0 for c in q)
            for chemin, valeurs, type_ in (("translation", positions, "VEC3"), ("rotation", rotations, "VEC4")):
                canaux.append({"sampler": len(pistes), "target": {"node": noeud, "path": chemin}})
                pistes.append({"input": temps, "output": tampon.ajouter(valeurs, type_=type_, sommets=False),
                               "interpolation": "LINEAR"})
        animations.append({"name": f"Ouvrir le volet face {face}", "channels": canaux, "samplers": pistes})
    return animations


def glb(modele: Modele) -> bytes:
    """Le modèle en glTF 2.0 binaire, toit fermé : un nœud par groupe, un nœud
    enfant par pièce (ses données dans ses extras), une animation par volet, et
    les cotes publiées dans les extras de la scène."""
    tampon = Tampon()
    maillages, noeuds, racines, mobiles = [], [], [], []
    noms = list(dict.fromkeys(p.materiau for p in modele.pieces))
    materiaux = [_materiau(nom) for nom in noms]
    for groupe in modele.groupes():
        enfants = []
        for piece in modele.groupe(groupe):
            positions, normales = triangles(piece.locale)
            maillages.append({"name": piece.designation, "primitives": [{
                "attributes": {"POSITION": tampon.ajouter(positions, avec_bornes=True),
                               "NORMAL": tampon.ajouter(normales)},
                "material": noms.index(piece.materiau)}]})
            noeuds.append({"name": piece.nom, "mesh": len(maillages) - 1,
                           "translation": list(sommet(piece.position)),
                           "extras": _extras(piece)})
            enfants.append(len(noeuds) - 1)
            if piece.mouvement:
                mobiles.append((enfants[-1], piece))
        noeuds.append({"name": groupe, "children": enfants})
        racines.append(len(noeuds) - 1)
    scene = {"name": "Mangeoire", "nodes": racines, "extras": cotes(modele.parametres)}
    return tampon.glb(scene, noeuds, maillages, materiaux, _animations(tampon, mobiles))
