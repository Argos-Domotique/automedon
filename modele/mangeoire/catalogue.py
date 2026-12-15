"""Le catalogue de quincaillerie : une fiche et un modèle 3D par article de
quincaillerie de la liste d’achat. Adapté de thyra (modele/porte/catalogue.py).

La fiche dit ce qu’est l’article sans dépendre du vendeur cité : ses cotes, sa
matière, sa norme quand il en a une, et les mots pour le chercher ailleurs. Les
cotes viennent de la norme ou de la page du vendeur (relevées le 15 décembre
2026) ; ce que le vendeur ne donne pas n’est pas écrit, ou est dit inconnu.

Le modèle 3D est dessiné depuis ces cotes. Sont figurés : les filets (des
nervures au pas, pas une hélice), et la forme des articles que rien ne cote
(écrou à oreilles, poignée de la clé, cartouche, aérosol, bidon).

Un article sans fiche arrête la génération (`QuincaillerieSansFiche`) :
ajouter la sienne à CATALOGUE.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from dataclasses import dataclass

import FreeCAD
import Part

from mangeoire.chiffrage import QUINCAILLERIE, Chiffrage, Ligne
from mangeoire.commun import ACIER, INOX
from mangeoire.export import MATERIAUX, Rendu, Tampon, materiau_gltf, triangles

V = FreeCAD.Vector
X, Y = V(1, 0, 0), V(0, 1, 0)

DECIMALES = 5  # en mètres : au centième de millimètre, pour les filets
ECART = 15  # entre deux modèles côte à côte (mm)

PLASTIQUE = "Plastique"
RENDUS = {
    INOX: MATERIAUX[INOX],
    ACIER: MATERIAUX[ACIER],
    PLASTIQUE: Rendu((0.45, 0.45, 0.42), 0.0, 0.50),
}

Forme = Callable[[], Part.Shape]


class QuincaillerieSansFiche(ValueError):
    """Un article de quincaillerie de la liste d’achat n’a pas de fiche."""


@dataclass(frozen=True)
class Fiche:
    designation: str
    cotes: tuple[tuple[str, str], ...]
    matiere: str
    norme: str  # vide : l’article n’en suit pas, ou le vendeur n’en cite pas
    recherche: str  # les mots pour le trouver chez un autre vendeur
    forme: Forme  # debout, en mm
    rendu: str = INOX


# --- Formes de base (mm, axe z) ---------------------------------------------


def _revolution(profil: list[tuple[float, float]]) -> Part.Shape:
    """Le solide que décrit un profil (rayon, z) autour de z."""
    points = [V(r, 0, z) for r, z in profil]
    return Part.Face(Part.makePolygon([*points, points[0]])).revolve(V(), V(0, 0, 1), 360)


def _filet(debut: float, fin: float, pas: float, crete: float, fond: float) -> list[tuple[float, float]]:
    """Un profil en dents de scie : fond, crête, fond… au pas donné."""
    profil, z = [(fond, debut)], debut
    while z + pas <= fin + 1e-9:
        profil += [(crete, z + pas / 2), (fond, z + pas)]
        z += pas
    return profil


def _hexagone(surplat: float, z0: float, hauteur: float) -> Part.Shape:
    """Un prisme hexagonal, deux sommets sur l’axe x."""
    rayon = surplat / math.sqrt(3)
    points = [V(rayon * math.cos(math.pi / 3 * i), rayon * math.sin(math.pi / 3 * i), z0) for i in range(6)]
    return Part.Face(Part.makePolygon([*points, points[0]])).extrude(V(0, 0, hauteur))


def _etoile(diametre: float, z0: float, hauteur: float) -> Part.Shape:
    """L’empreinte Torx : une étoile à six branches."""
    points = [V(r * math.cos(math.pi / 6 * i), r * math.sin(math.pi / 6 * i), z0)
              for i in range(12) for r in [diametre / 2 * (1 if i % 2 == 0 else 0.72)]]
    return Part.Face(Part.makePolygon([*points, points[0]])).extrude(V(0, 0, hauteur))


# --- Les articles -----------------------------------------------------------


def _vis_a_bois(d: float, longueur: float, filetage: float, tete: float, hauteur_tete: float,
                torx: float) -> Forme:
    """Pointe en bas ; la tête fraisée compte dans la longueur."""
    def forme() -> Part.Shape:
        crete, fond, tige = d / 2, 0.32 * d, 0.36 * d
        filet = _filet(1.2 * d, min(filetage, longueur - hauteur_tete), 0.55 * d, crete, fond)
        corps = _revolution([(0, 0), *filet, (tige, filet[-1][1]), (tige, longueur - hauteur_tete),
                             (tete / 2, longueur - 0.1 * hauteur_tete), (tete / 2, longueur), (0, longueur)])
        creux = 0.6 * hauteur_tete
        return corps.cut(_etoile(torx, longueur - creux, creux + 1))
    return forme


def _vis_hexagonale(d: float, longueur: float, pas: float, filetage: float, surplat: float,
                    hauteur_tete: float) -> Forme:
    """Bout en bas ; la longueur est celle sous la tête."""
    def forme() -> Part.Shape:
        crete, fond = d / 2, d / 2 - 0.61 * pas
        filet = _filet(0, min(filetage, longueur - pas), pas, crete, fond)
        tige = _revolution([(0, 0), *filet, (crete, filet[-1][1]), (crete, longueur), (0, longueur)])
        return tige.fuse(_hexagone(surplat, longueur, hauteur_tete)).removeSplitter()
    return forme


def _alesage(d: float, pas: float, hauteur: float) -> Part.Shape:
    """Ce qu’un trou fileté de part en part enlève."""
    filet = _filet(-pas, hauteur + pas, pas, d / 2, d / 2 - 0.54 * pas)
    return _revolution([(0, -pas), *filet, (0, filet[-1][1])])


def _ecrou_frein(d: float, pas: float, surplat: float, hauteur: float) -> Forme:
    """Un écrou dont le haut, rond, tient la bague de nylon."""
    def forme() -> Part.Shape:
        corps = _hexagone(surplat, 0, 0.75 * hauteur).fuse(
            Part.makeCylinder(0.46 * surplat, hauteur)).removeSplitter()
        return corps.cut(_alesage(d, pas, hauteur))
    return forme


def _ecrou_oreilles() -> Part.Shape:
    corps = Part.makeCone(10, 8, 11)
    for cote in (-1, 1):
        aile = Part.makeCylinder(8, 4, V(cote * 16, -2, 15), Y)
        bras = Part.Face(Part.makePolygon([V(cote * x, -2, z) for x, z in (
            (5, 1), (9, 1), (22, 9.7), (10, 20.3), (5, 10), (5, 1))])).extrude(V(0, 4, 0))
        corps = corps.fuse([aile, bras])
    return corps.removeSplitter().cut(_alesage(10, 1.5, 12))


def _rondelle(trou: float, exterieur: float, epaisseur: float) -> Forme:
    return lambda: _revolution([(trou / 2, 0), (exterieur / 2, 0), (exterieur / 2, epaisseur),
                                (trou / 2, epaisseur)])


def _rivet() -> Part.Shape:
    """Le corps creux sous sa tête ronde, et la tige que la pince casse."""
    corps = _revolution([(1.4, 0), (2.4, 0), (2.4, 10), (4.75, 10), (4.2, 11), (2.8, 11.6), (1.4, 11.6)])
    tige = _revolution([(0, -2), (2.1, -2), (2.1, 0), (1.35, 0), (1.35, 38), (0, 38)])
    return Part.makeCompound([corps, tige])


def _goupille_beta() -> Part.Shape:
    """Un fil de 2,5 mm : une branche droite, une boucle, une branche qui
    ondule ; 53 mm de long, 19 mm de large."""
    fil = 2.5
    droite = fil / 2  # la ligne de la branche droite, en x
    boucle = 16.5 / 2  # rayon de la boucle, à l’axe du fil
    centre = V(droite + boucle, 0, 53 - fil / 2 - boucle)
    haut = [V(droite, 0, centre.z), V(centre.x, 0, centre.z + boucle), V(centre.x + boucle, 0, centre.z)]
    ligne = [(17.0, 38), (7.0, 29), (4.6, 23), (7.6, 15), (5.0, 8), (9.0, 1.5)]
    ondulee = Part.BSplineCurve()
    ondulee.interpolate([haut[2], *(V(x, 0, z) for x, z in ligne)], InitialTangent=V(0, 0, -8),
                        FinalTangent=V(4, 0, -6))
    chemin = Part.Wire([Part.makeLine(V(droite, 0, 0), haut[0]), Part.Arc(*haut).toShape(), ondulee.toShape()])
    section = Part.Wire(Part.makeCircle(fil / 2, V(droite, 0, 0), V(0, 0, 1)))
    return chemin.makePipeShell([section], True, False)


def _cle_carre() -> Part.Shape:
    """Une tige percée d’un carré de 7, et sa poignée en travers."""
    tige = Part.makeCylinder(6.5, 73).cut(Part.makeBox(7, 7, 26, V(-3.5, -3.5, -1)))
    return tige.fuse(Part.makeCylinder(4, 60, V(-30, 0, 65), X)).removeSplitter()


def _cartouche() -> Part.Shape:
    return _revolution([(0, 0), (23.5, 0), (23.5, 205), (20, 210), (7, 214), (6, 225), (2.5, 290), (0, 290)])


def _aerosol() -> Part.Shape:
    return _revolution([(0, 3), (28, 3), (30, 0), (32.5, 2), (32.5, 205), (27, 216), (27, 218), (30, 218),
                        (30, 248), (27, 251), (0, 251)])


def _bidon() -> Part.Shape:
    corps = Part.makeBox(190, 130, 250, V(-95, -65, 0))
    corps = corps.makeFillet(18, [a for a in corps.Edges if abs(a.BoundBox.ZLength - 250) < 1e-6])
    poignee = Part.makeBox(95, 132, 38, V(-20, -66, 190))
    col = Part.makeCylinder(18, 12, V(-65, 0, 250)).fuse(Part.makeCylinder(23, 20, V(-65, 0, 258)))
    return corps.cut(poignee).fuse(col).removeSplitter()


# --- Les fiches -------------------------------------------------------------

A2 = "Acier inoxydable A2 (304)"
TETE_FRAISEE = "fraisée, Ø {} mm"
FILET_M10 = ("Filetage", "M10, pas de 1,5 mm")
FILET_M16 = ("Filetage", "M16, pas de 2 mm")
TETE_M10 = "hexagonale, hauteur 6,4 mm ; clé de {}"


def _fiche_vis_a_bois(d: int, longueur: int, filetage: int, tete: int, hauteur_tete: float, torx: int,
                      largeur_torx: float) -> Fiche:
    filete = "sur toute la longueur" if filetage == longueur else f"sur {filetage} mm"
    return Fiche(
        f"Vis à bois à tête fraisée {d} × {longueur}",
        (("Diamètre", f"{d} mm"), ("Longueur, tête comprise", f"{longueur} mm"), ("Filetage", filete),
         ("Tête", TETE_FRAISEE.format(tete)), ("Empreinte", f"Torx T{torx}")),
        A2, "", f"vis bois aggloméré tête fraisée {d}x{longueur} inox A2 Torx",
        _vis_a_bois(d, longueur, filetage, tete, hauteur_tete, largeur_torx))


def _fiche_boulon(longueur: int, filetage: int) -> Fiche:
    return Fiche(
        f"Boulon à tête hexagonale M10 × {longueur}, fileté en partie",
        (FILET_M10, ("Longueur sous tête", f"{longueur} mm"), ("Partie filetée", f"{filetage} mm"),
         ("Tête", TETE_M10.format("16 (ISO) ou 17 (DIN)"))),
        A2, "ISO 4014 (DIN 931)", f"vis tête hexagonale filetage partiel M10x{longueur} inox A2 ISO 4014 DIN 931",
        _vis_hexagonale(10, longueur, 1.5, filetage, 16, 6.4))


CATALOGUE: dict[str, Fiche] = {
    "VIS-6x100": _fiche_vis_a_bois(6, 100, 60, 12, 3.9, 25, 4.5),
    "VIS-5x80": _fiche_vis_a_bois(5, 80, 50, 10, 3.2, 25, 4.5),
    "VIS-4x40": _fiche_vis_a_bois(4, 40, 40, 8, 2.6, 20, 3.9),
    "VIS-4x30": _fiche_vis_a_bois(4, 30, 18, 8, 2.6, 20, 3.9),
    "RIVET-4,8x10": Fiche(
        "Rivet aveugle à tête ronde Ø 4,8 × 10",
        (("Diamètre du corps", "4,8 mm"), ("Longueur du corps", "10 mm"), ("Tête", "ronde, Ø 9,5 mm"),
         ("Épaisseur à serrer", "3 à 5 mm en tout"), ("Perçage", "Ø 4,9 mm")),
        "Acier inoxydable A2 (304), corps et tige", "ISO 15983 (DIN 7337)",
        "rivet aveugle tout inox A2 4,8x10 tête ronde", _rivet),
    "MASTIC-COLLE": Fiche(
        "Mastic-colle polymère en cartouche de 290 ml",
        (("Contenance", "290 ml"), ("Cordon", "environ 12 m, de 5 mm de large"),
         ("Pose", "de 5 à 30 °C, au pistolet à cartouche"), ("Usage", "intérieur et extérieur, résiste au gel")),
        "Polymère", "", "mastic colle polymère MS extérieur cartouche 290 ml", _cartouche, PLASTIQUE),
    "CLE-CARRE-7": Fiche(
        "Clé à carré femelle de 7 mm",
        (("Carré", "7 mm, en creux"), ("Diamètre extérieur", "13 mm"), ("Longueur", "73 mm")),
        "Acier zingué", "", "clé carré femelle 7 mm", _cle_carre, ACIER),
    "BOULON-M10x140": _fiche_boulon(140, 32),
    "BOULON-M10x80": _fiche_boulon(80, 26),
    "VIS-M10x30": Fiche(
        "Vis à tête hexagonale M10 × 30, filetée en entier",
        (FILET_M10, ("Longueur sous tête", "30 mm"), ("Partie filetée", "toute la longueur"),
         ("Tête", TETE_M10.format("17 (DIN) ou 16 (ISO)"))),
        A2, "DIN 933 (ISO 4017)", "vis tête hexagonale filetage total M10x30 inox A2 DIN 933 ISO 4017",
        _vis_hexagonale(10, 30, 1.5, 30, 17, 6.4)),
    "ECROU-FREIN-M10": Fiche(
        "Écrou frein M10, à bague de nylon",
        (FILET_M10, ("Hauteur", "10 mm"), ("Clé", "17 mm")),
        f"{A2}, bague en nylon", "DIN 985", "écrou frein nylstop M10 inox A2 DIN 985",
        _ecrou_frein(10, 1.5, 17, 10)),
    "RONDELLE-M10": Fiche(
        "Rondelle plate moyenne M10",
        (("Trou", "Ø 10,5 mm"), ("Extérieur", "Ø 22 mm"), ("Épaisseur", "2 mm")),
        A2, "NF E 25-513, série M", "rondelle plate moyenne M10 10,5x22x2 inox A2 NFE 25-513",
        _rondelle(10.5, 22, 2)),
    "ECROU-OREILLES-M10": Fiche(
        "Écrou à oreilles M10",
        (FILET_M10, ("Serrage", "à la main, par ses deux ailes"),
         ("Envergure", "non donnée par le vendeur : elle change d’un fabricant à l’autre")),
        A2, "DIN 315 (non citée par le vendeur)", "écrou à oreilles papillon M10 inox A2 DIN 315", _ecrou_oreilles),
    "ECROU-FREIN-M16": Fiche(
        "Écrou frein M16, à bague de nylon",
        (FILET_M16, ("Hauteur", "16 mm"), ("Clé", "24 mm")),
        f"{A2}, bague en nylon", "DIN 985", "écrou frein nylstop M16 inox A2 DIN 985",
        _ecrou_frein(16, 2, 24, 16)),
    "RONDELLE-M16": Fiche(
        "Rondelle plate moyenne M16",
        (("Trou", "Ø 17 mm"), ("Extérieur", "Ø 32 mm"), ("Épaisseur", "3 mm")),
        A2, "NF E 25-513, série M", "rondelle plate moyenne M16 17x32x3 inox A2 NFE 25-513",
        _rondelle(17, 32, 3)),
    "GOUPILLE-BETA-2,5": Fiche(
        "Goupille bêta, fil de 2,5 mm",
        (("Fil", "Ø 2,5 mm"), ("Longueur", "53 mm"), ("Largeur", "19 mm")),
        A2, "DIN 11024", "goupille bêta simple 2,5 mm inox A2 DIN 11024", _goupille_beta),
    "AEROSOL-GALVA": Fiche(
        "Aérosol de galvanisation à froid",
        (("Contenance", "650 ml"), ("Usage", "retouche de l’acier nu : coupes, perçages")),
        "Peinture à base de zinc", "", "aérosol galvanisation à froid zinc brillant 650 ml", _aerosol, ACIER),
    "HUILE-DE-LIN": Fiche(
        "Huile de lin en bidon de 5 l",
        (("Contenance", "5 l"), ("Usage", "protection du bois contre l’humidité")),
        "Huile de lin", "", "huile de lin protection bois 5 l", _bidon, PLASTIQUE),
}


# --- Les livrables ----------------------------------------------------------


def fiches(chiffrage: Chiffrage) -> list[tuple[Ligne, Fiche]]:
    """La fiche de chaque article de quincaillerie de la liste, dans son ordre ;
    un article sans prix a la sienne aussi."""
    lignes = {l.reference: l for l in chiffrage.lignes if l.categorie == QUINCAILLERIE}
    manquantes = [r for r in lignes if r not in CATALOGUE]
    if manquantes:
        raise QuincaillerieSansFiche(f"quincaillerie sans fiche au catalogue : {', '.join(manquantes)}. "
                                     "Ajouter sa fiche dans mangeoire/catalogue.py")
    return [(ligne, CATALOGUE[reference]) for reference, ligne in lignes.items()]


def json_catalogue(fiches: list[tuple[Ligne, Fiche]]) -> str:
    return json.dumps([{
        "reference": l.reference,
        "designation": f.designation,
        "cotes": [{"cote": nom, "valeur": valeur} for nom, valeur in f.cotes],
        "matiere": f.matiere,
        "norme": f.norme,
        "recherche": f.recherche,
        "article": l.article.article if l.article else "",
        "unite_achat": l.article.unite_achat if l.article else "",
        "vendeur": l.article.vendeur if l.article else "",
        "lien": l.article.lien if l.article else "",
    } for l, f in fiches], ensure_ascii=False, indent=2) + "\n"


def glb(fiches: list[tuple[Ligne, Fiche]]) -> bytes:
    """Les modèles en glTF 2.0 binaire, côte à côte et posés au sol : un nœud
    par article, sa référence dans ses extras."""
    tampon, rendus = Tampon(), list(RENDUS)
    maillages, noeuds, x = [], [], 0.0
    for i, (ligne, fiche) in enumerate(fiches):
        forme = fiche.forme()
        b = forme.BoundBox
        forme.translate(V(-b.XMin, -(b.YMin + b.YMax) / 2, -b.ZMin))
        positions, normales = triangles(forme, DECIMALES)
        maillages.append({"name": fiche.designation, "primitives": [{
            "attributes": {"POSITION": tampon.ajouter(positions, avec_bornes=True),
                           "NORMAL": tampon.ajouter(normales)},
            "material": rendus.index(fiche.rendu)}]})
        noeuds.append({"name": fiche.designation, "mesh": i, "translation": [round(x / 1000, 3), 0.0, 0.0],
                       "extras": {"reference": ligne.reference}})
        x += b.XLength + ECART
    scene = {"name": "Catalogue de quincaillerie", "nodes": list(range(len(noeuds)))}
    return tampon.glb(scene, noeuds, maillages, [materiau_gltf(n, r) for n, r in RENDUS.items()], [])
