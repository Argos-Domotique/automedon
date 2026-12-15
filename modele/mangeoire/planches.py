"""Les plans A3 cotés : de quoi découper et percer chaque pièce soi-même.

Une planche par partie de la mangeoire (PLANCHES), en PDF et en aperçu SVG.
Chacune porte des vues d’assemblage, qui disent où va chaque pièce, puis une
fiche par pièce à découper ou à percer : son nom dans la liste d’achat, sa
quantité, son matériau, son épaisseur, et ses vues cotées (FICHES).

Ce qui s’achète fini (roues, axes, broches…) n’a pas de fiche : la liste
d’achat le dit (`chiffrage.a_faconner`). Une pièce à façonner sans fiche arrête
la génération (`PieceSansPlan`).

Toute cote se lit sur la forme de la pièce : rien n’est recopié du modèle. Une
pièce en pente est d’abord remise à plat, puis couchée, sa longueur à
l’horizontale et sa plus grande face devant.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

import FreeCAD
import Part

from mangeoire.chiffrage import FLANS, PAS_VIS_PANNEAUX, PAS_VIS_PROFILES, a_faconner
from mangeoire.commun import (
    BACS, CASES, CENTRE, CHASSIS, ENERGIE, LESQUES, PAROIS, ROUES, TIMON, TOIT, TRAPPES)
from mangeoire.dessin import (
    ECHELLES, Bloc, Croquis, Planche, PlancheIllisible, axes, couper, mm, paragraphes, projeter, vers_ecran)
from mangeoire.modele import Modele
from mangeoire.piece import Piece
from mangeoire.roues import PENTE_TIMON
from mangeoire.toit import PATTE, pattes
from parametres import Parametres

V = FreeCAD.Vector

# Clé (nom des fichiers : plan-<clé>.pdf) → titre.
PLANCHES = {
    "1-ensemble": "Ensemble",
    "2-structure": "Structure",
    "3-cases": "Cases et cloisons",
    "4-bacs": "Bacs",
    "5-toit": "Toit",
    "6-ferrures-du-toit": "Ferrures du toit",
    "7-chassis": "Châssis et roues",
    "8-direction": "Direction et timon",
}

FACE, DOS, BOUT, DESSUS, DESSOUS = (0, -1, 0), (0, 1, 0), (1, 0, 0), (0, 0, 1), (0, 0, -1)
NOMS_VUES = {FACE: "Face", DOS: "Dos", BOUT: "Bout", DESSUS: "Dessus", DESSOUS: "Dessous"}


class PieceSansPlan(ValueError):
    """Une pièce à découper ou à percer n’est sur aucune planche."""


# --- Lire une forme ----------------------------------------------------------


@dataclass(frozen=True)
class Trou:
    u: float
    v: float
    diametre: float


def _cylindres(forme: Part.Shape, w: V):
    """Les faces rondes dont l’axe fait face à l’observateur, à 35° près : un
    trou percé d’aplomb dans un fond en pente en est un."""
    for f in forme.Faces:
        if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Axis.dot(w)) > 0.8:
            a, b, _, _ = f.ParameterRange
            yield f, b - a > 6.2


def _trous(forme: Part.Shape, direction) -> list[Trou]:
    """Les trous vus de face : leur centre, sur la face tournée vers
    l’observateur. Un cylindre plein n’est pas un trou."""
    u, v, w = axes(direction)
    devant = max(s.Point.dot(w) for s in forme.Vertexes)
    trous = set()
    for f, entier in _cylindres(forme, w):
        s = f.Surface
        if not entier or forme.isInside(f.CenterOfMass, 1e-3, False):
            continue
        centre = s.Center + s.Axis * ((devant - s.Center.dot(w)) / s.Axis.dot(w))
        trous.add(Trou(round(centre.dot(u), 1) + 0.0, round(centre.dot(v), 1) + 0.0, round(2 * s.Radius, 1)))
    return sorted(trous, key=lambda t: (t.u, t.v, t.diametre))


def _arrondi(forme: Part.Shape, direction) -> tuple[float, float, float] | None:
    """Le plus grand arrondi vu de bout : un point de son arc, et son rayon."""
    u, v, w = axes(direction)
    arcs = []
    for f, entier in _cylindres(forme, w):
        for arete in [] if entier else f.Edges:
            if isinstance(arete.Curve, Part.Circle):
                a, b = arete.ParameterRange
                milieu = arete.valueAt((a + b) / 2)
                arcs.append((-round(f.Surface.Radius, 1), round(milieu.dot(v), 1), round(milieu.dot(u), 1)))
    if not arcs:
        return None
    rayon, y, x = min(arcs)
    return x, y, -rayon


def _tourner(forme: Part.Shape, degres: float) -> Part.Shape:
    """Remet à plat une pièce de la face 1 inclinée de `degres` autour de x."""
    forme = forme.copy()
    if degres:
        forme.rotate(V(0, 0, 0), V(1, 0, 0), -degres)
    return forme


def _coucher(forme: Part.Shape) -> Part.Shape:
    """Sa plus grande cote selon x, la suivante selon z, la plus mince selon y."""
    b = forme.BoundBox
    mesures = [round(m, 1) for m in (b.XLength, b.YLength, b.ZLength)]
    long, haut, mince = sorted(range(3), key=lambda i: -mesures[i])
    lignes = [[0.0] * 4 for _ in range(4)]
    lignes[0][long] = lignes[2][haut] = lignes[3][3] = 1.0
    # Une rotation, jamais un miroir.
    lignes[1][mince] = 1.0 if (long, mince, haut) in ((0, 1, 2), (1, 2, 0), (2, 0, 1)) else -1.0
    return forme.transformed(FreeCAD.Matrix(*sum(lignes, [])), False, True)


# --- Les fiches --------------------------------------------------------------

# Une chaîne de cotes : « bornes » (d’un bord à l’autre), « trous » (les bords et
# chaque trou), « sommets » (chaque angle vu), « entailles » (les bords d’équerre
# qui partent du haut), ou une fonction des paramètres qui donne des distances au
# bord gauche, ou bas, de la vue ; None : l’autre bord.
Chaine = str | Callable[[Parametres], Iterable[float | None]]


@dataclass(frozen=True)
class VuePiece:
    """Une vue d’une pièce et ses chaînes de cotes, de la plus proche de la
    vue à la plus loin."""
    direction: tuple
    echelle: int
    bas: tuple[Chaine, ...] = ("bornes",)
    gauche: tuple[Chaine, ...] = ("bornes",)
    haut: tuple[Chaine, ...] = ()
    droite: tuple[Chaine, ...] = ()
    nom: str = ""
    coupe: Callable[[Parametres], float] | None = None  # tranchée à cette distance de son bout gauche
    cadre: tuple[float, float] | None = None  # ce qu’on en montre, en u (négatif : depuis la droite)


@dataclass(frozen=True)
class Fiche:
    planche: str
    designations: tuple[str, ...]
    vues: tuple[VuePiece, ...]
    note: str = ""
    matiere: str = ""  # sinon celle de la pièce et sa section
    pente: Callable[[Parametres], float] = lambda p: 0.0  # degrés, à remettre à plat
    variante: Callable[[Piece], str] | None = None
    coucher: bool = True
    deplie: bool = False  # pliée : sa longueur droite ne se lit pas sur ses vues


def _pente_fond(p: Parametres) -> float:
    return math.degrees(math.atan(p.pente_fond))


def _pente_volet(p: Parametres) -> float:
    return math.degrees(p.angle_volet)


def _fiche(planche, designations, *vues, **suite) -> Fiche:
    noms = (designations,) if isinstance(designations, str) else designations
    return Fiche(planche, noms, vues, **suite)


def _barre(planche, designations, echelle=10, bout=2, **suite) -> Fiche:
    """Une barre coupée d’équerre : sa longueur, et sa section vue de bout."""
    return _fiche(planche, designations, VuePiece(FACE, echelle, gauche=()), VuePiece(BOUT, bout), **suite)


def _rond(planche, designations, echelle=10, **suite) -> Fiche:
    """Une barre ronde à couper : son diamètre est dans sa légende."""
    return _fiche(planche, designations, VuePiece(FACE, echelle, gauche=()), **suite)


def _panneau(planche, designations, echelle=10, **suite) -> Fiche:
    """Un panneau à angles droits : son épaisseur est dans sa légende."""
    return _fiche(planche, designations, VuePiece(FACE, echelle), **suite)


def _a_un_arrondi(piece: Piece) -> bool:
    return any(isinstance(f.Surface, Part.Cylinder) for f in piece.forme.Faces)


def _variante_traverse(piece: Piece) -> str:
    if _trous(piece.forme, BOUT):
        return "au droit des roues"
    return "de rive" if _a_un_arrondi(piece) else "sous le centre"


def _variante_jambe(piece: Piece) -> str:
    return "avant" if piece.forme.BoundBox.YMax < 0 else "arrière"


def _variante_joue(piece: Piece) -> str:
    return "côté ouverture" if _a_un_arrondi(piece) else "côté coin"


def _pignon_dos(p: Parametres) -> list[float]:
    """Vu du dos : les entailles des pattes, et celle de sa protection."""
    u0, long = -p.cote / 2, p.cote / 2 + p.centre / 2 - p.cloison
    bords = [long - (u + s * PATTE / 2 - u0) for u in pattes(p) for s in (-1, 1)]
    return [0, *bords, long - 20, long]


def _bord(p: Parametres) -> list[float]:
    return [0, p.protection, p.epaisseur_paroi - p.protection, p.epaisseur_paroi]


_VIS_PROFILE = f"Percer et fraiser les deux ailes : une vis de 4 tous les {PAS_VIS_PROFILES} mm environ."
_VIS_PANNEAU = f"Une vis de 4 tous les {PAS_VIS_PANNEAUX} mm environ sur les deux grands bords."

_S, _D, _B, _F, _C, _R = "2-structure", "3-cases", "4-bacs", "5-toit", "7-chassis", "8-direction"
_Q = "6-ferrures-du-toit"
FICHES: list[Fiche] = [
    _barre(_S, "Poteau"),
    _barre(_S, "Protection de poteau", note=_VIS_PROFILE),
    _barre(_S, "Lisse basse"),
    _barre(_S, "Protection de paroi", note=_VIS_PROFILE),
    _barre(_S, "Lisse haute"),
    _barre(_S, "Montant"),
    _panneau(_S, ("Peau extérieure", "Peau intérieure"), note=_VIS_PANNEAU),
    _panneau(_S, "Panneau du centre", note=_VIS_PANNEAU),
    _barre(_S, "Tasseau du centre"),
    _panneau(_S, "Tablette", note="Au ras du dessous des places de la batterie et du boîtier."),

    _panneau(_D, "Cloison", 5, note="4 vis de 4, dans les parois et le centre."),
    _panneau(_D, "Séparation", 5, note=_VIS_PANNEAU),

    _fiche(_B, "Fond du bac", VuePiece(FACE, 5, bas=("trous", "bornes"), gauche=("trous", "bornes")),
           VuePiece(BOUT, 5, gauche=("sommets",), nom="Chant"), pente=_pente_fond,
           note="Le cheval mange en bas du dessin. Chants avant et arrière coupés en biais, et trous percés "
           "penchés, pour être d’aplomb une fois le fond en pente."),
    _barre(_B, "Égouttoir", bout=1),
    _fiche(_B, "Lambourde", VuePiece(FACE, 10, gauche=()), VuePiece(BOUT, 2, gauche=("sommets",))),
    _fiche(_B, "Raidisseur", VuePiece(DESSUS, 5, bas=("sommets", "bornes"), nom="Côté"),
           pente=_pente_fond, matiere="Douglas, 40 mm de large",
           note="Bouts coupés en biais, d’aplomb une fois la pièce sous le fond."),
    _fiche(_B, "Bord du bac", VuePiece(FACE, 10, gauche=()),
           VuePiece(BOUT, 2, haut=(_bord,), gauche=(
               lambda p: (0, p.bord_bac - p.largeur_ossature - p.dessus_chassis,
                          p.bord_bac - p.protection - p.dessus_chassis),))),
    _barre(_B, "Protection du bord", note=_VIS_PROFILE),
    _barre(_B, "Montant de joue", variante=_variante_joue),
    _barre(_B, "Protection de joue", note=_VIS_PROFILE),
    _barre(_B, "Lisse de joue"),
    _panneau(_B, ("Peau extérieure de joue", "Peau intérieure de joue"), note=_VIS_PANNEAU),

    _fiche(_F, "Pignon", VuePiece(DOS, 5, bas=(_pignon_dos, "bornes"), gauche=(
               lambda p: (0, (p.axe_volet - p.bord_recharge) // 2, None),)),
           VuePiece(BOUT, 2, bas=("sommets",), gauche=("sommets",), nom="Coupe dans une entaille, dos à droite",
                    coupe=lambda p: pattes(p)[0] + p.cote / 2),
           note="Le dos s’amincit de 3 mm au-dessus de la ligne en pente. Au bout, à droite, creuser 2 mm pour loger "
           "la protection de pignon."),
    _fiche(_F, "Rive", VuePiece(FACE, 5, droite=("sommets",)), note="Deux épaisseurs de 10 collées."),
    _fiche(_F, "Tôle de volet",
           VuePiece(DESSUS, 10, bas=("trous", "bornes"), gauche=("trous", "bornes"), haut=("entailles",),
                    droite=("entailles",)),
           VuePiece(BOUT, 1, bas=(), cadre=(0, 25), nom="Bord du bas", coupe=lambda p: 150),
           VuePiece(BOUT, 1, bas=(), cadre=(-25, 0), nom="Nez roulé autour de l’axe", coupe=lambda p: 150),
           pente=_pente_volet, coucher=False, note="Pliée sur trois bords. Entailles du nez : 4 pattes de charnière."),
    _fiche(_F, "Panneau de volet",
           VuePiece(DESSUS, 10, bas=("trous", "bornes"), gauche=("trous", "bornes")),
           pente=_pente_volet, coucher=False, note="Collé sous la tôle."),
    _rond(_F, "Axe de volet"),
    _fiche(_F, "Chapeau", VuePiece(DESSUS, 5, bas=("sommets",)), VuePiece(FACE, 5, bas=(), droite=("sommets",)),
           coucher=False, note="Bombé de 12 mm vers son milieu, angles entaillés puis mastiqués."),

    _fiche(_Q, "Protection de pignon", VuePiece(FACE, 1, gauche=()), VuePiece(BOUT, 1),
           note="2 trous Ø 4, fraisés, dans l’aile de 20."),
    _fiche(_Q, "Patte de charnière", VuePiece(FACE, 1),
           VuePiece(DESSUS, 1, bas=(lambda p: (0, (p.axe_volet - p.bord_recharge) // 2, None),), nom="Côté"),
           note="Œil roulé autour d’un axe de 4. 2 trous Ø 5 dans le plat, à 15 mm de ses bords."),
    _fiche(_Q, "Béquille", VuePiece(FACE, 2, bas=("trous", "bornes")), pente=_pente_volet),
    _fiche(_Q, "Chape de béquille", VuePiece(FACE, 1, bas=("trous", "bornes"), gauche=("trous",)),
           VuePiece(BOUT, 1, bas=("sommets",)), pente=_pente_volet, note="2 trous Ø 5 dans le fond, pour les rivets."),
    _fiche(_Q, "Sabot de béquille", VuePiece(FACE, 1, bas=("trous", "bornes"), gauche=("trous",)),
           VuePiece(BOUT, 1, bas=("sommets",)), note="2 trous Ø 4 dans le fond, pour les vis."),
    _fiche(_Q, "Gâche", VuePiece(FACE, 1), VuePiece(BOUT, 1), pente=_pente_volet,
           note="1 trou Ø 4 au milieu de l’aile de 6,5."),

    _barre(_C, "Longeron"),
    _fiche(_C, "Traverse", VuePiece(FACE, 10, bas=("trous", "bornes"), gauche=("trous",)), VuePiece(BOUT, 5),
           variante=_variante_traverse),
    _fiche(_C, "Jambe", VuePiece(DESSUS, 5, bas=("trous", "bornes"), gauche=("trous",), nom="Côté, bas à gauche"),
           variante=_variante_jambe, note="Trous de part en part."),
    _fiche(_C, "Contrevent",
           VuePiece(BOUT, 5, bas=("trous", "sommets"), gauche=("sommets",), droite=("trous",), nom="Côté"),
           VuePiece(DESSUS, 5, bas=("trous",), droite=("trous",)), coucher=False, deplie=True,
           note="Le haut du plat est tordu d’un quart de tour et plié à l’horizontale : 2 vers la droite, "
           "2 vers la gauche."),
    _rond(_C, "Axe arrière", note="À couper une fois les roues en main : leur moyeu peut être plus long."),
    _fiche(_C, "Cale", VuePiece(BOUT, 5, bas=("sommets",), nom="Côté"),
           VuePiece(FACE, 5, bas=("trous", "bornes"), gauche=("trous",)), coucher=False,
           note="Deux épaisseurs collées ; 2 percées à droite, 2 à gauche."),
    _rond(_C, "Tige de cales", 5),

    _fiche(_R, "Chape de fusée", VuePiece(DESSUS, 2, bas=("trous",), gauche=("trous", "bornes")),
           VuePiece(BOUT, 2, bas=("trous",), gauche=("trous",), nom="Dos"), VuePiece(FACE, 2, gauche=("sommets",)),
           coucher=False),
    _fiche(_R, "Levier de fusée", VuePiece(FACE, 2, bas=("trous", "bornes"), gauche=("trous",)),
           note="Ses 2 trous de fixation se percent d’après la fusée achetée."),
    _fiche(_R, "Traverse de direction", VuePiece(DESSUS, 5, bas=("trous", "bornes"), gauche=("trous",)),
           coucher=False, note="Trous de part en part."),
    _fiche(_R, "Équerre", VuePiece(DESSUS, 2, bas=("trous",), gauche=("trous", "bornes")),
           VuePiece(BOUT, 2, bas=("trous",), gauche=("trous",), nom="Côté"), coucher=False),
    _rond(_R, "Butée de direction", 1),
    _fiche(_R, "Platine de direction", VuePiece(DESSUS, 2, bas=("trous", "bornes"), gauche=("trous",)), coucher=False),
    _fiche(_R, "Palonnier", VuePiece(FACE, 2, bas=("trous", "bornes"), gauche=("trous",))),
    _fiche(_R, "Chape de timon", VuePiece(DESSUS, 2, bas=("bornes",), gauche=("trous",)),
           VuePiece(BOUT, 2, bas=("trous",), gauche=("trous",), nom="Côté"), VuePiece(FACE, 2, bas=("sommets",)),
           coucher=False),
    _fiche(_R, "Barre de direction", VuePiece(FACE, 5, bas=("trous", "bornes"), gauche=())),
    _fiche(_R, "Timon", VuePiece(DESSUS, 10, bas=("trous", "bornes"), nom="Côté"), pente=lambda p: -PENTE_TIMON,
           note="Trous de part en part ; bout de droite arrondi."),
    _rond(_R, "Poignée de timon"),
]


# --- Dessiner une fiche ------------------------------------------------------


class _Forme:
    """Une pièce dans le repère de l’écran, pour une direction."""

    def __init__(self, forme: Part.Shape, vue: VuePiece, p: Parametres):
        if vue.coupe:
            plan = forme.BoundBox.XMin + vue.coupe(p)
            gardees, sections = couper([forme], BOUT, plan)
        else:
            gardees, sections = [forme], []
        if vue.cadre:
            b = forme.BoundBox
            a, z = (x + (b.YMax if vue.cadre[0] < 0 else b.YMin) for x in vue.cadre)
            fenetre = Part.makeBox(2 * b.XLength, z - a, 2 * b.ZLength,
                                   V(b.XMin - b.XLength / 2, a, b.ZMin - b.ZLength / 2))
            gardees, sections = [g.common(fenetre) for g in gardees], [e.common(fenetre) for e in sections]
            sections = [a for e in sections for a in e.Edges]
        self.vue = projeter(gardees, vue.direction, sections)
        ecran = Part.makeCompound(gardees).transformed(vers_ecran(vue.direction), False, True)
        b = ecran.optimalBoundingBox(False)
        self.u = b.XMin, b.XMax
        self.v = b.YMin, b.YMax
        self.trous = _trous(forme, vue.direction) if not vue.cadre else []
        self.arrondi = _arrondi(forme, vue.direction) if not vue.cadre else None

    def sommets(self, debout: bool) -> set[float]:
        """Les angles vus, en u ou en v."""
        traits = [t for t in (*self.vue.traits, *self.vue.coupes) if len(t) == 2]
        return {q[1 if debout else 0] for t in traits for q in t}

    def chaine(self, quoi: Chaine, debout: bool, p: Parametres) -> list[float]:
        bornes = self.v if debout else self.u
        if callable(quoi):
            return [bornes[1] if x is None else bornes[0] + x for x in quoi(p)]
        dedans = {"bornes": set, "trous": lambda: {t.v if debout else t.u for t in self.trous},
                  "sommets": lambda: self.sommets(debout), "entailles": lambda: self._entailles(debout)}[quoi]()
        return [bornes[0], *(x for x in dedans if all(abs(x - b) > 0.25 for b in bornes)), bornes[1]]

    def _entailles(self, debout: bool) -> set[float]:
        """Les bords d’équerre qui partent du bord haut de la vue."""
        haut = self.v[1]
        traits = [t for t in self.vue.traits if len(t) == 2 and abs(t[0][0] - t[1][0]) < 0.05
                  and max(t[0][1], t[1][1]) > haut - 5 and self.u[0] + 1 < t[0][0] < self.u[1] - 1]
        return {min(q[1] for q in t) if debout else t[0][0] for t in traits}


def _vue(forme: Part.Shape, vue: VuePiece, p: Parametres, recul: int, deja: set[str]) -> Croquis:
    """`recul` : de combien d’échelles réduire ; `deja` : les repères écrits sur
    une autre vue de la pièce."""
    vue_ecran = _Forme(forme, vue, p)
    croquis = Croquis(vue_ecran.vue, _reduire(vue.echelle, recul))
    for cote in ("bas", "gauche", "haut", "droite"):
        for quoi in getattr(vue, cote):
            croquis.chaine(cote, *vue_ecran.chaine(quoi, cote in ("gauche", "droite"), p))
    par_diametre: dict[float, list[Trou]] = {}
    for t in vue_ecran.trous:
        croquis.axe(t.u, t.v, t.diametre / 2)
        par_diametre.setdefault(t.diametre, []).append(t)
    for diametre, trous in par_diametre.items():
        texte = f"Ø {mm(diametre)}" if len(trous) == 1 else f"{len(trous)} × Ø {mm(diametre)}"
        croquis.repere(trous[-1].u, trous[-1].v, texte, diametre / 2)
    if vue_ecran.arrondi:
        u, v, rayon = vue_ecran.arrondi
        if f"R {mm(rayon)}" not in deja:
            deja.add(f"R {mm(rayon)}")
            croquis.repere(u, v, f"R {mm(rayon)}")
    croquis.finir()
    return _titrer(croquis, vue.nom or NOMS_VUES[vue.direction])


def _reduire(echelle: int, recul: int) -> int:
    return ECHELLES[min(ECHELLES.index(echelle) + recul, len(ECHELLES) - 1)]


def _titrer(croquis: Croquis, nom: str) -> Croquis:
    """Le nom et l’échelle de la vue, dessous."""
    x0, y0, x1, _ = croquis.boite()
    croquis.texte((x0 + x1) / 2, y0 - 3.4, f"{nom} — 1:{croquis.echelle}", 2.1, "centre")
    return croquis


def _cote_a_cote(blocs: list[Bloc], ecart: float = 5.0) -> Bloc:
    """Les blocs sur une ligne, leurs bas alignés."""
    ensemble, x = Bloc(), 0.0
    for bloc in blocs:
        x0, y0, x1, _ = bloc.boite()
        ensemble.ajouter(bloc, x - x0, -y0)
        x += x1 - x0 + ecart
    return ensemble


def _sous_un_texte(bloc: Bloc, titre: str, lignes: list[str]) -> Bloc:
    x0, _, x1, y1 = bloc.boite()
    texte = paragraphes(lignes, max(x1 - x0, 58.0), titre, 2.1)
    tx0, ty0, _, _ = texte.boite()
    bloc.ajouter(texte, x0 - tx0, y1 + 2.5 - ty0)
    return bloc


def _matiere(piece: Piece) -> str:
    """« Contreplaqué extérieur, épaisseur 10 mm » : les autres cotes sont sur
    le dessin."""
    plaque = re.fullmatch(r"(Contreplaqué|Tôle) (\d+) mm(, .*)?", piece.section)
    if plaque:
        return f"{piece.materiau}, épaisseur {plaque[2]} mm"
    section = piece.section
    return f"{piece.materiau}, {section[0].lower() + section[1:] if section[1:2].islower() else section}"


def _dessiner(fiche: Fiche, piece: Piece, quantite: int, p: Parametres, recul: int) -> Bloc:
    forme = _tourner(piece.forme, fiche.pente(p))
    if fiche.coucher:
        forme = _coucher(forme)
    deja: set[str] = set()
    bloc = _cote_a_cote([_vue(forme, vue, p, recul, deja) for vue in fiche.vues])
    titre = ", ".join([fiche.designations[0], *(d[0].lower() + d[1:] for d in fiche.designations[1:])])
    if fiche.variante:
        titre += f" {fiche.variante(piece)}"
    lignes = [f"Quantité : {quantite}. {fiche.matiere or _matiere(piece)}."]
    if fiche.deplie:
        lignes.append(f"Longueur à couper, avant de plier : {mm(piece.longueur_mm)} mm.")
    if piece.designation in FLANS:
        a, b = FLANS[piece.designation](piece)
        lignes.append(f"À plier : flan d’environ {mm(a)} × {mm(b)} mm, à ajuster sur une chute.")
    return _sous_un_texte(bloc, titre, lignes + [fiche.note] * bool(fiche.note))


def _rassembler(modele: Modele) -> list[tuple[Fiche, Piece, int]]:
    """Par fiche, une pièce de chaque forme et combien il en faut."""
    a_faire = [x for x in modele.pieces if a_faconner(x)]
    connues = {d for fiche in FICHES for d in fiche.designations}
    oubliees = sorted({x.designation for x in a_faire} - connues)
    if oubliees:
        raise PieceSansPlan(f"sans plan : {', '.join(oubliees)}. Ajouter leur fiche dans mangeoire/planches.py")
    lots = []
    for fiche in FICHES:
        formes: dict[tuple, list[Piece]] = {}
        for x in a_faire:
            if x.designation in fiche.designations:
                formes.setdefault((x.section, x.longueur_mm, round(x.locale.Volume)), []).append(x)
        lots += [(fiche, pareilles[0], len(pareilles)) for pareilles in formes.values()]
    return lots


# --- Les vues d’assemblage ---------------------------------------------------

# De quoi redessiner un bloc, de plus en plus petit.
Dessin = Callable[[int], Bloc]
COTE_OPPOSE = (-1, 0, 0)  # vu d’en face de BOUT : l’avant est à droite


def _assemblage(formes, direction, echelle, nom, coter, sections=()) -> Dessin:
    vue = projeter(formes, direction, sections)

    def dessiner(recul: int) -> Bloc:
        croquis = Croquis(vue, _reduire(echelle, recul))
        coter(croquis)
        return _titrer(croquis.finir(), nom)
    return dessiner


def _texte(*lignes: str, titre: str, largeur: float = 120) -> Dessin:
    return lambda recul: paragraphes(lignes, largeur, titre)


def _ensemble(modele: Modele) -> list[Dessin]:
    """La mangeoire entière, comme elle reste au pré : sans timon."""
    p, demi = modele.parametres, modele.parametres.cote / 2
    a_voir = [x for x in modele.pieces if x.groupe not in (TRAPPES, LESQUES)
              and (x.groupe != ENERGIE or x.designation == "Place du panneau solaire")]
    formes = [x.forme for x in a_voir if x.groupe != TIMON]
    u_case = -p.interieur / 2 + p.pas_reel * (p.cases_par_face - 1.5)  # au milieu d’une case

    def face(c: Croquis):
        c.chaine("bas", -demi, demi)
        c.chaine("gauche", 0, p.bord_bac, p.bas_paroi, p.bord_recharge)
        c.chaine("droite", 0, p.bord_recharge)
        c.chaine("droite", 0, p.sommet)
        c.repere(-p.cote / 8, p.bord_bac, "bord du bac")
        c.repere(-p.cote / 4, p.bord_recharge, "bord de recharge")
        c.repere(-p.cote / 4, (p.bord_bac + p.bas_paroi) / 2, "ouverture pour la tête")

    def coupe(c: Croquis):
        e, v1 = p.epaisseur_paroi, p.epaisseur_paroi + p.longueur_case
        c.chaine("bas", -demi, e - demi, v1 - demi, demi - v1, demi - e, demi)
        c.chaine("gauche", 0, p.dessous_chassis, p.fond_avant, p.bord_bac, p.bas_paroi, p.bas_case, p.bord_recharge)
        c.chaine("droite", 0, p.fond_arriere, p.bas_paroi)
        c.chaine("droite", 0, p.bord_recharge)

    def dessus(c: Croquis):
        c.chaine("bas", -demi, -p.centre / 2, p.centre / 2, demi)
        c.chaine("bas", -demi, demi)
        c.chaine("gauche", -demi, demi)

    def deplacee(c: Croquis):
        c.chaine("bas", c.u0, -demi, demi)
        c.chaine("droite", 0, p.sommet_ouvert)

    gardees, sections = couper(formes, BOUT, u_case)
    titres = " ; ".join(f"{i} {titre}" for i, titre in enumerate(PLANCHES.values(), 1))
    return [
        _assemblage(formes, FACE, 15, "Face", face),
        _assemblage(gardees, BOUT, 15, "Coupe au milieu d’une case", coupe, sections),
        _assemblage(formes, DESSUS, 15, "Dessus, toit fermé", dessus),
        _assemblage([x.forme_a(1 if x.face else 0) for x in a_voir], BOUT, 20,
                    "De côté, avec son timon, volets ouverts", deplacee),
        _texte(f"Encombrement, timon retiré : {p.cote} × {p.cote} mm au sol.",
               f"Hauteur : {p.sommet} mm toit fermé, place du panneau solaire comprise ; "
               f"{p.sommet_ouvert:.0f} mm volets ouverts.",
               f"Bord de recharge : {p.bord_recharge} mm du sol.",
               f"Bord du bac : {p.bord_bac} mm du sol.",
               f"Ouverture pour la tête : {p.ouverture_tete} mm de haut.",
               f"Place gardée pour la trappe, sous chaque case : {p.place_trappe} mm.",
               f"Cases : {4 * p.cases_par_face}, soit {p.cases_par_face} par face, au pas de {p.pas_reel} mm.",
               titre="Cotes principales"),
        _texte(titres + ".", "Chaque pièce porte le même nom que dans la liste d’achat.",
               "Les cotes d’un métal plié se prennent dehors. Là où un axe tourne, percer 0,5 mm plus large.",
               "Les trous des vis à bois et des rivets ne sont pas dessinés : ils se tracent au montage, comme le dit "
               "la légende de la pièce.",
               "Mesurer de vraies lesques avant de découper.", titre="Lire les planches"),
    ]


def _face(modele: Modele, groupe: str, *sans: str) -> list[Piece]:
    """Les pièces d’un groupe sur la face 1."""
    return [x for x in modele.groupe(groupe) if " face 1 " in x.nom and x.designation not in sans]


def _structure(modele: Modele) -> list[Dessin]:
    p, d = modele.parametres, modele.parametres.interieur / 2
    ossature = _face(modele, PAROIS, "Peau extérieure")
    montants = [x.forme.BoundBox.XMin for x in ossature if x.designation == "Montant"]

    def paroi(c: Croquis):
        c.chaine("bas", -d, *montants, d)
        c.chaine("bas", -d, d)
        c.chaine("gauche", p.bas_paroi, p.bas_paroi + p.largeur_ossature, p.bord_recharge - p.largeur_ossature,
                 p.bord_recharge)
        c.chaine("droite", p.bas_paroi, p.bord_recharge)

    return [_assemblage([x.forme for x in ossature], FACE, 10, "Une paroi, sans sa peau extérieure", paroi)]


def _cases(modele: Modele) -> list[Dessin]:
    p, demi = modele.parametres, modele.parametres.cote / 2
    pieces = [x.forme for x in modele.pieces if x.groupe in (CHASSIS, PAROIS, CENTRE, CASES)
              and x.forme.BoundBox.ZMax > p.bas_case + 1]
    gardees, sections = couper(pieces, DESSUS, p.bord_recharge - 60)
    cloisons = [x.forme.BoundBox for x in _face(modele, CASES)]
    e, debut = p.epaisseur_paroi, -p.interieur / 2

    def dessus(c: Croquis):
        c.chaine("bas", -demi, e - demi, *(b.XMax for b in cloisons), demi - e, demi)
        c.chaine("bas", -demi, demi)
        c.chaine("gauche", -demi, e - demi, e + p.longueur_case - demi, demi - e, demi)
        c.chaine("droite", -demi, -p.centre / 2, p.centre / 2, demi)

    tranche = [x.forme for groupe in (CASES, LESQUES, TRAPPES) for x in _face(modele, groupe)]
    vues, traits = couper(tranche, FACE, demi - e - p.longueur_case / 2)

    def rangee(c: Croquis):
        c.chaine("bas", debut, *(x for b in cloisons for x in (b.XMin, b.XMax)))
        c.chaine("bas", debut, cloisons[-1].XMax)
        c.chaine("gauche", p.bas_paroi, p.bas_case, p.bord_recharge)
        c.repere(debut + p.largeur_case / 2, p.bas_paroi + p.place_trappe / 2, "place de la trappe")
        c.repere(debut + p.largeur_case / 2, p.bas_case + p.hauteur_case / 2, "lesque")

    return [_assemblage(gardees, DESSUS, 10, "Les cases vues de dessus, toit retiré", dessus, sections),
            _assemblage(vues, FACE, 5, "Coupe d’une rangée et de ses lesques", rangee, traits)]


def _bacs(modele: Modele) -> list[Dessin]:
    p, demi = modele.parametres, modele.parametres.cote / 2
    pieces = [x.forme for x in (*_face(modele, BACS), *modele.groupe(CHASSIS)) if x.groupe == BACS
              or x.designation == "Longeron" and x.forme.BoundBox.YMax < 0]
    gardees, sections = couper(pieces, COTE_OPPOSE, p.interieur / 2 - p.pas_reel)
    v1 = p.epaisseur_paroi + p.longueur_case

    def coupe(c: Croquis):
        c.chaine("bas", demi, demi - p.epaisseur_paroi, demi - v1)
        c.chaine("droite", p.dessous_chassis, p.dessus_chassis, p.fond_avant, p.bord_bac, p.bas_paroi)
        c.chaine("gauche", p.dessus_chassis, p.fond_arriere, p.bas_case)

    return [_assemblage(gardees, COTE_OPPOSE, 5, "Un bac coupé en travers, le cheval à droite", coupe, sections)]


def _toit(modele: Modele) -> list[Dessin]:
    p, demi = modele.parametres, modele.parametres.cote / 2
    pieces = _face(modele, TOIT, "Rive")
    milieux = [-x.forme.BoundBox.Center.y for x in pieces if x.designation in ("Sabot de béquille", "Gâche")]

    def ferme(c: Croquis):
        c.chaine("bas", demi, *milieux, demi - p.portee_volet)
        c.chaine("gauche", p.bord_recharge, p.axe_volet)

    leve = [x.forme_a(1) for x in pieces if x.designation != "Gâche"]

    def ouvert(c: Croquis):
        c.chaine("gauche", p.bord_recharge, p.axe_volet, p.sommet_ouvert)

    return [_assemblage([x.forme for x in pieces], COTE_OPPOSE, 5,
                        "Un volet fermé, sans sa rive : axe de la charnière, milieu du sabot, de la gâche", ferme),
            _assemblage(leve, COTE_OPPOSE, 10, "Le même, ouvert sur sa béquille", ouvert)]


def _chassis(modele: Modele) -> list[Dessin]:
    p, demi = modele.parametres, modele.parametres.cote / 2
    pieces = [x for x in modele.pieces if x.designation in ("Longeron", "Traverse", "Jambe", "Contrevent")]
    traverses = sorted(x.forme.BoundBox.XMin for x in pieces if x.designation == "Traverse")
    formes = [x.forme for x in pieces]

    def dessous(c: Croquis):
        c.chaine("bas", *traverses, demi)
        c.chaine("bas", -demi, demi)
        c.chaine("gauche", -demi, -p.essieu, p.essieu, demi)

    def cote(c: Croquis):
        c.chaine("bas", -p.essieu, p.essieu)
        c.chaine("gauche", c.v0, p.dessous_chassis, p.dessus_chassis)

    return [_assemblage(formes, DESSOUS, 10, "Le châssis et ses jambes vus de dessous, l’avant en haut", dessous),
            _assemblage(formes, BOUT, 10, "De côté, l’avant à gauche", cote)]


def _direction(modele: Modele) -> list[Dessin]:
    p = modele.parametres
    formes = [x.forme for x in modele.groupe(ROUES) if x.forme.BoundBox.YMax < 0 and x.designation != "Contrevent"]

    def dessous(c: Croquis):
        c.chaine("bas", -p.pivot_roue, 0, p.pivot_roue)

    return [_assemblage(formes, DESSOUS, 5, "Le train avant vu de dessous, l’avant en haut", dessous)]


ASSEMBLAGES = {"1-ensemble": _ensemble, _S: _structure, _D: _cases, _B: _bacs, _F: _toit, _Q: lambda modele: [],
               _C: _chassis, _R: _direction}


def planches(modele: Modele) -> dict[str, Planche]:
    """Toutes les planches, dans l’ordre de PLANCHES."""
    lots = _rassembler(modele)
    return {cle: _planche(cle, modele, [lot for lot in lots if lot[0].planche == cle]) for cle in PLANCHES}


def _planche(cle: str, modele: Modele, lots) -> Planche:
    """Tant que la planche déborde, le plus grand de ses blocs se redessine une
    échelle plus petite."""
    p = modele.parametres
    dessins = [*ASSEMBLAGES[cle](modele), *(_dessin_fiche(lot, p) for lot in lots)]
    blocs, reculs = [dessin(0) for dessin in dessins], [0] * len(dessins)
    while True:
        planche = Planche(PLANCHES[cle], f"{cle.partition('-')[0]}/{len(PLANCHES)}", [
            "Cotes en millimètres. L’échelle est sous chaque vue.",
            "Imprimer en A3 paysage, à 100 %.",
            f"Mangeoire de {p.cote} mm de côté, {4 * p.cases_par_face} cases. Rien n’est encore construit.",
        ])
        try:
            for bloc in blocs:
                planche.poser(bloc)
            return planche
        except PlancheIllisible:
            reductibles = [i for i, recul in enumerate(reculs) if recul < 2]
            if not reductibles:
                raise
        i = max(reductibles, key=lambda i: (round(_aire(blocs[i]), 1), -i))
        reculs[i] += 1
        blocs[i] = dessins[i](reculs[i])


def _aire(bloc: Bloc) -> float:
    x0, y0, x1, y1 = bloc.boite()
    return (x1 - x0) * (y1 - y0)


def _dessin_fiche(lot, p: Parametres) -> Dessin:
    fiche, piece, quantite = lot
    return lambda recul: _dessiner(fiche, piece, quantite, p, recul)
