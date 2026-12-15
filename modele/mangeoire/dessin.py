"""Les vues des plans, calculées par TechDraw, et leur habillage : cotes,
repères, légendes, mise en page sur une planche A3. La projection est copiée de
thyra (modele/porte/dessin.py).

Une vue est la projection orthogonale d’un ensemble de formes, lignes cachées
retirées par TechDraw (projectEx, qui tourne sans interface graphique). Elle est
exprimée dans le repère de l’écran (u vers la droite, v vers le haut), en
millimètres du modèle ; un Croquis la pose sur le papier à une échelle donnée.

Aucune cote n’en chevauche une autre ni ne tombe sur un trait : un Croquis
dessine d’abord tous ses traits, puis cherche à chaque texte la place libre la
plus proche de sa ligne de cote. S’il n’y en a pas, la génération s’arrête
(`PlancheIllisible`). Les croquis finis se rangent ensuite dans la planche sans
se toucher.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import FreeCAD
import Part
import TechDraw

from mangeoire.pdf import Document, largeur_texte

V = FreeCAD.Vector

# Écart de corde (mm du modèle) pour dessiner un arc ou un cercle en segments.
FLECHE = 0.05
# Échelles des vues, de la plus grande à la plus petite (1:n).
ECHELLES = (1, 2, 5, 10, 15, 20, 25, 50)

# Épaisseurs des traits (mm sur le papier).
TRAIT_VU = 0.18
TRAIT_COUPE = 0.5
TRAIT_COTE = 0.13
TRAIT_CADRE = 0.5
GRIS = 0.55  # les traits d’axe et de rappel

# Le papier : A3 paysage, cadre à 10 mm (15 à gauche pour la reliure), et le
# cartouche en bas à droite.
CADRE = (15.0, 10.0, 410.0, 287.0)  # x0, y0, x1, y1
CARTOUCHE = (280.0, 10.0, 410.0, 44.0)

CORPS = 2.3  # hauteur du texte d’une cote
PETIT = 1.9  # quand la place manque
AIR = 0.45  # blanc gardé autour d’un texte
PAS_COTES = 7.5  # entre deux lignes de cotes


class PlancheIllisible(ValueError):
    """Une cote n’a aucune place libre, ou une planche déborde."""


# --- Projection --------------------------------------------------------------


def axes(direction) -> tuple[FreeCAD.Vector, FreeCAD.Vector, FreeCAD.Vector]:
    """Le repère de l’écran pour un observateur placé dans `direction` (depuis
    le modèle) : u vers sa droite, v vers le haut, w vers lui. Vu de dessus, u
    suit x et v suit y."""
    w = V(direction) if isinstance(direction, FreeCAD.Vector) else V(*direction)
    w.normalize()
    haut = V(0, 0, 1)
    if abs(abs(w.dot(haut)) - 1) < 1e-9:
        return V(1, 0, 0), V(0, 1, 0) if w.z > 0 else V(0, -1, 0), w
    u = haut.cross(w).normalize()
    v = w.cross(u).normalize()
    return u, v, w


def vers_ecran(direction) -> FreeCAD.Matrix:
    """La rotation qui amène (u, v, w) sur (x, y, z) : vu de dessus, TechDraw
    projette alors sans changer de repère."""
    u, v, w = axes(direction)
    return FreeCAD.Matrix(u.x, u.y, u.z, 0, v.x, v.y, v.z, 0, w.x, w.y, w.z, 0,
                          0, 0, 0, 1)


Polyligne = tuple[tuple[float, float], ...]


def _polylignes(aretes) -> list[Polyligne]:
    sortie = []
    for arete in aretes:
        if isinstance(arete.Curve, Part.Line):
            points = [arete.Vertexes[0].Point, arete.Vertexes[-1].Point]
        else:
            points = arete.discretize(Deflection=FLECHE)
        trait = tuple((round(p.x, 1) + 0.0, round(p.y, 1) + 0.0) for p in points)
        if len(trait) >= 2 and len(set(trait)) >= 2:
            sortie.append(trait)
    return sortie


@dataclass(frozen=True)
class Vue:
    """Une vue à plat, dans le repère de l’écran (mm du modèle) : les traits
    vus, et les traits de coupe (contour des pièces tranchées), plus épais."""

    traits: tuple[Polyligne, ...]
    coupes: tuple[Polyligne, ...] = ()

    def boite(self) -> tuple[float, float, float, float]:
        points = [p for trait in self.traits + self.coupes for p in trait]
        us = [p[0] for p in points]
        vs = [p[1] for p in points]
        return min(us), min(vs), max(us), max(vs)


# Deux traits à moins de ça (mm du modèle, le pas d’arrondi des points) sont la
# même encre : au 1:1, la moitié d’un trait vu.
MEME_ENCRE = 0.1
CASE = 5.0  # mm : la grille qui range les segments


def segments(traits):
    for trait in traits:
        yield from zip(trait, trait[1:])


def _distance(p, a, b) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    longueur2 = dx * dx + dy * dy
    t = 0.0 if longueur2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / longueur2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


class Grille:
    """Les segments de traits, rangés par case, pour trouver vite si un point
    tombe sur l’un d’eux, à `tolerance` près."""

    def __init__(self, traits=(), tolerance: float = MEME_ENCRE):
        self.cases: dict[tuple[int, int], list] = {}
        self.tolerance = tolerance + 1e-9  # une distance d’un pas tout juste compte
        self.ajouter(traits)

    def ajouter(self, traits) -> None:
        for a, b in segments(traits):
            for i in range(math.floor((min(a[0], b[0]) - self.tolerance) / CASE),
                           math.floor((max(a[0], b[0]) + self.tolerance) / CASE) + 1):
                for j in range(math.floor((min(a[1], b[1]) - self.tolerance) / CASE),
                               math.floor((max(a[1], b[1]) + self.tolerance) / CASE) + 1):
                    self.cases.setdefault((i, j), []).append((a, b))

    def contient(self, p) -> bool:
        case = (math.floor(p[0] / CASE), math.floor(p[1] / CASE))
        return any(_distance(p, a, b) <= self.tolerance for a, b in self.cases.get(case, ()))


def _sans_points_inutiles(trait: Polyligne) -> Polyligne:
    """Le trait sans ses points répétés ni ceux qui tombent pile sur la droite
    de leurs voisins (une courbe vue par la tranche). Calcul en dixièmes
    entiers : exact, donc le même partout."""
    garde: list[tuple[int, int]] = []
    for q in ((round(x * 10), round(y * 10)) for x, y in trait):
        if garde and q == garde[-1]:
            continue
        while len(garde) >= 2:
            (ax, ay), (bx, by) = garde[-2:]
            ux, uy, vx, vy = bx - ax, by - ay, q[0] - bx, q[1] - by
            if ux * vy - uy * vx or ux * vx + uy * vy < 0:
                break
            garde.pop()
        garde.append(q)
    return tuple((x / 10, y / 10) for x, y in garde)


def _recoller(droits: set[Polyligne]) -> list[Polyligne]:
    """Les segments bout à bout et alignés, d’un seul tenant. Chaque jointure
    effacée reste à MEME_ENCRE du segment recollé."""
    par_bout: dict[tuple[float, float], set[Polyligne]] = {}
    for s in droits:
        for p in s:
            par_bout.setdefault(p, set()).add(s)

    def prolonger(a, b, jointures):
        """Le segment a → b, prolongé au-delà de b tant qu’il reste droit."""
        while True:
            suite = None
            for s in sorted(par_bout.get(b, ())):
                c = s[1] if s[0] == b else s[0]
                devant = (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1]) > 0
                if devant and all(_distance(j, a, c) <= MEME_ENCRE for j in (*jointures, b)):
                    suite = s, c
                    break
            if suite is None:
                return b
            s, c = suite
            for p in s:
                par_bout[p].discard(s)
            restants.discard(s)
            jointures.append(b)
            b = c

    restants, sortie = set(droits), []
    for s in sorted(droits):
        if s not in restants:
            continue
        restants.discard(s)
        for p in s:
            par_bout[p].discard(s)
        a, b = s
        jointures: list[tuple[float, float]] = []
        b = prolonger(a, b, jointures)
        a = prolonger(b, a, jointures)
        sortie.append(min((a, b), (b, a)))
    return sortie


def _temoins_serres(trait: Polyligne):
    """Des points du trait, à MEME_ENCRE au plus l’un de l’autre."""
    yield from trait
    for (ax, ay), (bx, by) in segments([trait]):
        n = math.ceil(math.hypot(bx - ax, by - ay) / MEME_ENCRE)
        for k in range(1, n):
            yield ax + (bx - ax) * k / n, ay + (by - ay) * k / n


def epurer(traits) -> list[Polyligne]:
    """Les mêmes traits à l’encre, écrits d’une seule façon.

    Quand deux arêtes se projettent l’une sur l’autre (le pied d’un plot vu
    dans son axe tombe sur le cercle de son sommet), « vue » ou « cachée » se
    joue à un arrondi du calcul d’OCC, que macOS et Linux ne tranchent pas
    pareil : l’un rend un arc déjà dessiné, une arête coupée en deux ou un point
    de plus sur une droite, l’autre non. Le dessin est le même, pas le fichier.
    Ici : pas de point inutile, les segments alignés recollés,
    et aucun trait déjà couvert par de plus longs."""
    nets = {t for t in map(_sans_points_inutiles, traits) if len(t) >= 2}
    droits = {min(t, t[::-1]) for t in nets if len(t) == 2}
    nets = {t for t in nets if len(t) > 2} | set(_recoller(droits))

    def longueur(t):
        return sum(math.dist(a, b) for a, b in segments([t]))

    encre, gardes = Grille(), []
    for trait in sorted(nets, key=lambda t: (-round(longueur(t), 6), t)):
        if not all(encre.contient(p) for p in _temoins_serres(trait)):
            encre.ajouter([trait])
            gardes.append(trait)
    return sorted(gardes)


def _lignes_cachees(forme: Part.Shape) -> list:
    """TechDraw : lignes cachées calculées sur les surfaces exactes, vues de
    dessus (les formes sont déjà tournées vers l’écran).

    Le calcul d’OCC (TableauRejection, libTKHLR) déborde parfois de son tas
    sur ce modèle : lancé depuis un interpréteur Python ordinaire, il plante
    au hasard ; sous freecadcmd il tient. Les plans se génèrent et se testent
    donc sous freecadcmd (generer.py, CI, tests/conftest.py)."""
    resultat = TechDraw.projectEx(forme, V(0, 0, 1))
    # 0 : arêtes vives vues ; 1 : raccords vus ; 3 : contours apparents vus.
    return [a for indice in (0, 1, 3) for a in resultat[indice].Edges]


def projeter(formes, direction, coupes=()) -> Vue:
    """La vue des formes depuis `direction`, lignes cachées retirées. `coupes` :
    des arêtes dans le plan de coupe, face à l’observateur, dessinées telles
    quelles. Les traits sont triés : l’ordre ne dépend pas du calcul ; les
    dessiner passe par `epurer`."""
    matrice = vers_ecran(direction)
    # checkScale : une rotation reste une transformation rigide (gp_Trsf) ;
    # sinon OCC convertit les formes en B-splines.
    formes = [f.transformed(matrice, False, True) for f in formes]
    traits: list[Polyligne] = []
    if formes:
        traits = _polylignes(_lignes_cachees(Part.makeCompound(formes)))
    traces_coupe = _polylignes([a.transformed(matrice, False, True) for a in coupes])
    return Vue(tuple(sorted(set(traits))), tuple(sorted(set(traces_coupe))))


def couper(formes, normale, distance) -> tuple[list[Part.Shape], list[Part.Edge]]:
    """Coupe les formes par le plan {p · normale = distance} et garde ce qui est
    derrière lui (p · normale ≤ distance, côté opposé à l’observateur placé
    dans `normale`). Rend les formes gardées et le contour des sections."""
    n = V(*normale).normalize()
    gardees, sections = [], []
    grand = 100_000
    # Le demi-espace gardé, en boîte : centrée sur l’origine, reculée de grand/2.
    demi = Part.makeBox(grand, grand, grand, V(-grand / 2, -grand / 2, -grand))
    demi.transformShape(vers_ecran(n).inverse(), False, True)
    demi.translate(n * distance)
    for forme in formes:
        b = forme.BoundBox
        coins = [V(x, y, z) for x in (b.XMin, b.XMax) for y in (b.YMin, b.YMax)
                 for z in (b.ZMin, b.ZMax)]
        cotes = [c.dot(n) - distance for c in coins]
        if max(cotes) <= 1e-6:
            gardees.append(forme)
        elif min(cotes) < -1e-6:
            gardees.append(forme.common(demi))
            for fil in forme.slice(n, distance):
                sections += fil.Edges
    return gardees, sections


# --- Textes et traits --------------------------------------------------------

Boite = tuple[float, float, float, float]  # x0, y0, x1, y1


def mm(valeur: float) -> str:
    """Une cote en millimètres, au dixième, sans zéro inutile, virgule
    décimale : 16.5 → « 16,5 », 20.0 → « 20 »."""
    texte = f"{round(valeur, 1) + 0.0:.1f}".rstrip("0").rstrip(".").replace(".", ",")
    return "0" if texte in ("-0", "") else texte


def boite_texte(x, y, texte, taille, ancre="gauche", rotation=0.0, gras=False, air=0.0) -> Boite:
    """L’encre d’un texte à plat, ou debout (rotation de 90°), et l’air autour."""
    large = largeur_texte(texte, taille, gras)
    recul = large * {"gauche": 0.0, "centre": 0.5, "droite": 1.0}[ancre]
    haut, bas = 0.74 * taille + air, 0.21 * taille + air
    if rotation:
        return x - haut, y - recul - air, x + bas, y - recul + large + air
    return x - recul - air, y - bas, x - recul + large + air, y + haut


def _disjointes(a: Boite, b: Boite) -> bool:
    return a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


def traverse(boite: Boite, p, q) -> bool:
    """Vrai si le segment p → q entre dans la boîte."""
    x0, y0, x1, y1 = boite
    (ax, ay), (bx, by) = p, q
    if max(ax, bx) <= x0 or min(ax, bx) >= x1 or max(ay, by) <= y0 or min(ay, by) >= y1:
        return False
    debut, fin = 0.0, 1.0
    for a, d, mini, maxi in ((ax, bx - ax, x0, x1), (ay, by - ay, y0, y1)):
        if d:
            s, t = sorted(((mini - a) / d, (maxi - a) / d))
            debut, fin = max(debut, s), min(fin, t)
    return debut < fin


def _se_croisent(a, b) -> bool:
    def cote(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]) > 0

    return cote(*a, b[0]) != cote(*a, b[1]) and cote(*b, a[0]) != cote(*b, a[1])


def couper_lignes(texte: str, largeur: float, taille: float) -> list[str]:
    """Coupe un texte en lignes d’au plus `largeur` mm, entre les mots."""
    lignes, courante = [], ""
    for mot in texte.split():
        essai = f"{courante} {mot}".strip()
        if courante and largeur_texte(essai, taille) > largeur:
            lignes.append(courante)
            courante = mot
        else:
            courante = essai
    return [*lignes, courante] if courante else lignes


class Bloc:
    """Des traits et des textes, en mm de papier, dans leur propre repère."""

    def __init__(self):
        self.traits: list[tuple[list, float, float]] = []  # points, épaisseur, gris
        self.textes: list[tuple[float, float, str, float, str, float, bool]] = []
        self.boites: list[Boite] = []  # celles des textes, avec leur air

    def trait(self, points, epaisseur=TRAIT_COTE, gris=0.0) -> None:
        self.traits.append((list(points), epaisseur, gris))

    def texte(self, x, y, texte, taille=CORPS, ancre="gauche", rotation=0.0, gras=False) -> None:
        self.textes.append((x, y, texte, taille, ancre, rotation, gras))
        self.boites.append(boite_texte(x, y, texte, taille, ancre, rotation, gras, AIR))

    def boite(self) -> Boite:
        points = [p for points, *_ in self.traits for p in points]
        points += [p for b in self.boites for p in (b[:2], b[2:])]
        return (min(x for x, _ in points), min(y for _, y in points),
                max(x for x, _ in points), max(y for _, y in points))

    def ajouter(self, autre: Bloc, dx: float, dy: float) -> None:
        for points, *reste in autre.traits:
            self.trait([(x + dx, y + dy) for x, y in points], *reste)
        for x, y, *reste in autre.textes:
            self.texte(x + dx, y + dy, *reste)


def paragraphes(lignes, largeur: float, titre: str = "", taille: float = CORPS) -> Bloc:
    """Du texte coupé à la largeur, sous un titre en gras."""
    bloc, y = Bloc(), 0.0
    for ligne, corps, gras in [(titre, 3.0, True)] * bool(titre) + [(ligne, taille, False) for ligne in lignes]:
        for morceau in couper_lignes(ligne, largeur / (1.06 if gras else 1), corps):
            bloc.texte(0, y, morceau, corps, gras=gras)
            y -= corps * 1.5
        y -= 0.6
    return bloc


# --- Une vue cotée -----------------------------------------------------------


class Croquis(Bloc):
    """Une vue à l’échelle et ses cotes. Tous les traits se posent d’abord ;
    `finir` écrit ensuite les textes là où il reste de la place."""

    def __init__(self, vue: Vue, echelle: int):
        super().__init__()
        self.vue, self.echelle = vue, echelle
        self.u0, self.v0, self.u1, self.v1 = vue.boite()
        self.niveaux = {"bas": 0, "haut": 0, "gauche": 0, "droite": 0}
        self.chaines: list[tuple[str, list[float]]] = []
        self.cotes: list[tuple[float, float, float, str, str]] = []  # de, à, ligne, côté, texte
        self.reperes: list[tuple[float, float, str, float]] = []  # x, y, texte, rayon
        self.rappels: list[tuple] = []  # les traits qui relient un texte à ce qu’il dit
        for trait in epurer(vue.traits):
            self.trait([self.p(*q) for q in trait], TRAIT_VU)
        for trait in vue.coupes:
            self.trait([self.p(*q) for q in trait], TRAIT_COUPE)

    def p(self, u: float, v: float) -> tuple[float, float]:
        return (u - self.u0) / self.echelle, (v - self.v0) / self.echelle

    def axe(self, u: float, v: float, rayon: float) -> None:
        """Les deux traits d’axe d’un trou."""
        x, y = self.p(u, v)
        r = rayon / self.echelle + 0.8
        self.trait([(x - r, y), (x + r, y)], gris=GRIS)
        self.trait([(x, y - r), (x, y + r)], gris=GRIS)

    def chaine(self, cote: str, *valeurs) -> None:
        """Des cotes bout à bout entre des positions de la vue : des u en
        « bas » et en « haut », des v à « gauche » et à « droite ». Chaque
        chaîne est plus loin de la vue que la précédente du même côté."""
        # Un même point lu deux fois, à un arrondi près, ne se cote qu’une fois.
        valeurs = [round(x, 3) for x in sorted({round(x, 1): x for x in valeurs}.values())]
        if len(valeurs) < 2 or (cote, valeurs) in self.chaines:
            return
        self.chaines.append((cote, valeurs))
        self.niveaux[cote] += 1
        debout, sens = cote in ("gauche", "droite"), 1 if cote in ("droite", "haut") else -1
        bord = self.p(self.u1, self.v1)[0 if debout else 1] if sens > 0 else 0.0
        ligne = bord + sens * PAS_COTES * self.niveaux[cote]

        def point(le_long, travers):
            return (travers, le_long) if debout else (le_long, travers)

        places = [(x - (self.v0 if debout else self.u0)) / self.echelle for x in valeurs]
        for a in places:
            self.trait([point(a, bord + sens), point(a, ligne + sens)])
            x, y = point(a, ligne)
            self.trait([(x - 0.8, y - 0.8), (x + 0.8, y + 0.8)], 0.3)
        self.trait([point(places[0], ligne), point(places[-1], ligne)])
        self.cotes += [(a, b, ligne, cote, mm(fin - debut))
                       for a, b, debut, fin in zip(places, places[1:], valeurs, valeurs[1:])]

    def repere(self, u: float, v: float, texte: str, rayon: float = 0.0) -> None:
        """Un texte relié par un trait à un point de la vue, ou au bord d’un
        trou de ce rayon."""
        self.reperes.append((*self.p(u, v), texte, rayon / self.echelle))

    def finir(self) -> Croquis:
        # D’abord les cotes qui tiennent à leur place : les autres les évitent.
        for cote in sorted(self.cotes, key=lambda c: largeur_texte(c[4], CORPS) + 1 > c[1] - c[0]):
            self._ecrire(_places_cote(*cote), cote[4])
        for repere in self.reperes:
            self._ecrire(_places_repere(*repere), repere[2])
        self.cotes, self.reperes = [], []
        return self

    def _ecrire(self, places, texte: str) -> None:
        """Prend la première place libre, de la plus proche à la plus loin."""
        segments_poses = [(a, b) for points, *_ in self.traits for a, b in zip(points, points[1:])]
        for x, y, taille, ancre, rotation, rappel in places:
            boite = boite_texte(x, y, texte, taille, ancre, rotation, air=AIR)
            if (all(_disjointes(boite, b) for b in self.boites)
                    and not any(traverse(boite, a, b) for a, b in segments_poses)
                    and not (rappel and (any(traverse(b, *rappel) for b in self.boites)
                                         or any(_se_croisent(rappel, autre) for autre in self.rappels)))):
                self.texte(x, y, texte, taille, ancre, rotation)
                if rappel:
                    self.trait(rappel, gris=GRIS)
                    self.rappels.append(rappel)
                return
        raise PlancheIllisible(f"pas de place pour « {texte} » : agrandir la vue ou alléger ses cotes")


def _places_cote(a, b, ligne, cote, texte):
    """Au milieu de sa ligne de cote, au-dessus ou à gauche d’elle ; trop à
    l’étroit, vers l’extérieur, au bout d’un trait de rappel."""
    debout, sens = cote in ("gauche", "droite"), 1 if cote in ("droite", "haut") else -1
    milieu = (a + b) / 2
    for taille in (CORPS, PETIT):
        if largeur_texte(texte, taille) + 2 * AIR < b - a:
            place = (ligne - 1, milieu) if debout else (milieu, ligne + 1)
            yield *place, taille, "centre", 90.0 if debout else 0.0, None
    essais = [(abs(k) * 0.5 + 1.5 * r, r, k * 0.5) for r in range(9) for k in range(-40, 41)]
    for _, r, ecart in sorted(essais):
        loin = ligne + sens * (1.2 + 1.2 * r)
        if debout:  # à plat : un nombre court se lit mieux ainsi
            yield (loin, milieu + ecart - 0.26 * PETIT, PETIT, "gauche" if sens > 0 else "droite", 0.0,
                   ((ligne, milieu), (loin - sens * AIR, milieu + ecart)))
        else:
            pied = loin + (0.21 if sens > 0 else -0.74) * PETIT
            yield milieu + ecart, pied, PETIT, "centre", 0.0, ((milieu, ligne), (milieu + ecart, loin - sens * AIR))


def _places_repere(x, y, _texte, rayon):
    """Autour du point, de plus en plus loin."""
    for distance in (3, 4, 5, 6, 8, 10, 12, 15, 18, 22, 27, 33, 40):
        for degres in (45, 135, -45, -135, 30, 150, -30, -150, 60, 120, -60, -120, 15, 165, -15, -165, 80, 100, -80, -100):
            cos, sin = math.cos(math.radians(degres)), math.sin(math.radians(degres))
            bout, cote = (x + (rayon + distance) * cos, y + (rayon + distance) * sin), 1 if cos > 0 else -1
            yield (bout[0] + cote * (AIR + 0.3), bout[1] - 0.26 * CORPS, CORPS, "gauche" if cote > 0 else "droite",
                   0.0, ((x + rayon * cos, y + rayon * sin), bout))


# --- La planche --------------------------------------------------------------


class Planche:
    """Une page A3 avec son cadre, son cartouche, et des blocs rangés sans se
    toucher."""

    ECART = 5.0  # entre deux blocs

    def __init__(self, titre: str, reference: str, lignes: list[str]):
        self.document = Document()
        self.page = self.document.page()
        self.titre = titre
        x0, y0, x1, y1 = CADRE
        self.page.rectangle(x0, y0, x1 - x0, y1 - y0, epaisseur=TRAIT_CADRE)
        self._cartouche(titre, reference, lignes)
        m = 3.0
        # Les plus grands rectangles libres : au-dessus du cartouche, et à sa gauche.
        self.libres = [(x0 + m, CARTOUCHE[3] + m, x1 - m, y1 - m), (x0 + m, y0 + m, CARTOUCHE[0] - m, y1 - m)]

    def _cartouche(self, titre, reference, lignes) -> None:
        x0, y0, x1, y1 = CARTOUCHE
        p = self.page
        p.rectangle(x0, y0, x1 - x0, y1 - y0, epaisseur=TRAIT_CADRE)
        p.trait([(x0, y1 - 14), (x1, y1 - 14)], epaisseur=0.25)
        p.trait([(x1 - 24, y1 - 14), (x1 - 24, y1)], epaisseur=0.25)
        p.texte(x0 + 3, y1 - 5, "Automedon — mangeoire à foin automatique", taille=2.4)
        p.texte(x0 + 3, y1 - 11, titre, taille=4.2, gras=True)
        p.texte(x1 - 12, y1 - 5, "Planche", taille=2.0, ancre="centre")
        p.texte(x1 - 12, y1 - 11, reference, taille=4.2, ancre="centre", gras=True)
        for i, ligne in enumerate(lignes):
            p.texte(x0 + 3, y1 - 18.2 - 3.9 * i, ligne, taille=2.2)

    def poser(self, bloc: Bloc) -> None:
        """Le plus haut, puis le plus à gauche possible."""
        x0, y0, x1, y1 = bloc.boite()
        large, haut = x1 - x0, y1 - y0
        tiennent = [l for l in self.libres if l[2] - l[0] >= large and l[3] - l[1] >= haut]
        if not tiennent:
            raise PlancheIllisible(f"la planche « {self.titre} » déborde")
        gauche, _, _, sommet = min(tiennent, key=lambda l: (-l[3], l[0]))
        dx, dy = gauche - x0, sommet - y1
        for points, epaisseur, gris in bloc.traits:
            self.page.trait([(x + dx, y + dy) for x, y in points], epaisseur, gris=gris)
        for x, y, *reste in bloc.textes:
            self.page.texte(x + dx, y + dy, *reste)
        e = self.ECART
        self._occuper((gauche - e, sommet - haut - e, gauche + large + e, sommet + e))

    def _occuper(self, pris: Boite) -> None:
        libres = set()
        for l in self.libres:
            if _disjointes(l, pris):
                libres.add(l)
                continue
            libres |= {(l[0], l[1], pris[0], l[3]), (pris[2], l[1], l[2], l[3]),
                       (l[0], l[1], l[2], pris[1]), (l[0], pris[3], l[2], l[3])}
        libres = sorted(l for l in libres if l[2] - l[0] > 5 and l[3] - l[1] > 5)
        self.libres = [l for l in libres if not any(
            m != l and m[0] <= l[0] and m[1] <= l[1] and m[2] >= l[2] and m[3] >= l[3] for m in libres)]

    def octets(self) -> bytes:
        return self.document.octets()

    def svg(self) -> str:
        """L’aperçu de la planche en SVG : la même page que le PDF."""
        return self.page.svg()
