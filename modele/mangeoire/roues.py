"""Le train roulant : quatre roues gonflables, la direction, le timon, les cales.

L’avant est du côté de la face 1 (y négatifs). Quatre jambes d’acier descendent
des deux traverses du châssis posées au droit des roues. Derrière, un axe
traverse les deux jambes et porte les deux roues. Devant, chaque roue tourne
avec sa fusée, une pièce du commerce, autour d’un pivot tenu par une chape
boulonnée à la jambe.

Le palonnier tourne au milieu de l’essieu avant, les leviers des fusées sont
parallèles à lui et de même longueur, et une barre les relie tous les trois :
tout tourne du même angle, et la barre reste parallèle à l’essieu. Deux butées
arrêtent le palonnier à l’angle `braquage`.

Le timon s’articule sur le palonnier par une broche : sans elle il s’en va, et
rien ne dépasse plus. Les pièces se touchent sans se traverser.

Les trous des boulons sont percés dans les pièces : ceux de deux pièces qui se
boulonnent ensemble tombent l’un en face de l’autre. Le boulon bas d’une chape
de fusée traverse la jambe et serre aussi l’équerre.

Les hauteurs se comptent depuis l’axe des roues (`z`), les reculs depuis
l’essieu, vers l’intérieur.
"""

from __future__ import annotations

import math

import FreeCAD
import Part

from mangeoire.commun import ACIER, ALUMINIUM, CAOUTCHOUC, DOUGLAS, INOX, ROUES, TIMON
from mangeoire.piece import Collecte, Rotation, boite, profil_couche
from parametres import DEPORT_PIVOT, Parametres

V = FreeCAD.Vector
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)

AXE = 10  # rayon des axes de roue : l’alésage courant est de 20 mm
JANTE = 100  # rayon d’une jante de 8 pouces
JAMBE = 50  # tube carré
TUBE = 3  # épaisseur des tubes
SOUS_AXE = 60  # ce que les jambes descendent sous l’axe des roues
JEU_ROUE = 15  # entre une jambe et le pneu arrière, la longueur de la bague
LEVIER = 150  # du pivot à la barre de direction
ATTELAGE = 150  # du pivot du palonnier à la broche du timon
PIVOT = 8  # rayon du pivot du palonnier
BUTEE = (120, 8)  # distance au pivot le long du palonnier, rayon
PENTE_TIMON = 33  # degrés : sa poignée à hauteur de main
HAUT_BROCHE = 40  # de la broche du timon à l’axe des roues

# Les boulons M10, comptés depuis l’axe de la jambe, ou de la roue en hauteur.
TROU_M10 = 5.25  # rayon
BOULONS_CHAPE = (-20, 25)  # hauteurs ; celui du bas serre aussi l’équerre
BOULON_CONTREVENT = (15, 90)  # recul, hauteur
BOULON_EQUERRE = 32  # du flanc de la jambe au boulon de la traverse de direction
BOULONS_PLATINE = (-95, -60, 60, 95)  # de part et d’autre du palonnier, qui tourne dessous
BOULONS_TIMON = (-13, 13)  # de part et d’autre de la broche du timon


def _cylindre(rayon, longueur, depart, axe) -> Part.Shape:
    return Part.makeCylinder(rayon, longueur, depart, axe)


def _tube_carre(x0, x1, y0, y1, z0, z1, axe: int) -> Part.Shape:
    """Un tube carré, creux dans le sens de l’axe donné (0 : x, 1 : y, 2 : z)."""
    bornes = [[x0, x1], [y0, y1], [z0, z1]]
    dedans = [b if i == axe else [b[0] + TUBE, b[1] - TUBE] for i, b in enumerate(bornes)]
    return boite(*sum(bornes, [])).cut(boite(*sum(dedans, [])))


def percer_traverse(p: Parametres, traverse: Part.Shape) -> Part.Shape:
    """Les trous où se boulonnent une jambe avant et une jambe arrière."""
    for y in (-p.essieu, p.essieu):
        for z in _boulons_jambe(p):
            traverse = traverse.cut(_cylindre(TROU_M10, p.cote, V(-p.cote / 2, y, z), X))
    return traverse


def _boulons_jambe(p: Parametres) -> tuple[float, float]:
    return p.dessous_chassis + p.longeron_hauteur / 4, p.dessous_chassis + 3 * p.longeron_hauteur / 4


class _Train:
    def __init__(self, p: Parametres, c: Collecte):
        self.p, self.c = p, c
        self.z, self.a, self.k = p.diametre_roue / 2, p.essieu, p.pivot_roue
        self.flanc = p.flanc_traverse  # la face intérieure des jambes
        self.centre = V(0, -self.a, self.z)

    def dessiner(self) -> None:
        for avant in (True, False):
            for cote in (-1, 1):
                self._jambe(avant, cote)
        self._essieu_arriere()
        for cote in (-1, 1):
            self._roue_avant(cote)
        self._direction()
        self._timon()
        for cote in (-1, 1):
            self._cales(cote)

    def _fixe(self, designation, materiau, section, longueur, forme, **suite) -> None:
        self.c.ajouter(suite.pop("groupe", ROUES), designation, materiau, section, longueur, forme, **suite)

    def _tourne(self, centre: V, *avant: Rotation) -> tuple[Rotation, ...]:
        return (*avant, Rotation(centre, Z, self.p.braquage))

    def _en_x(self, cote, x0, x1, y0, y1, z0, z1) -> Part.Shape:
        """Un pavé du côté donné, ses x comptés vers l’extérieur."""
        return boite(*sorted((cote * x0, cote * x1)), y0, y1, z0, z1)

    def _percer_x(self, forme, cote, trous) -> Part.Shape:
        """Les trous de boulon (y, z) qui traversent de part en part, d’un côté de la mangeoire."""
        for y, z in trous:
            forme = forme.cut(self._tige_x(TROU_M10, cote, 1, self.p.cote / 2, y, z))
        return forme

    def _tige_x(self, rayon, cote, x0, x1, y, z) -> Part.Shape:
        return _cylindre(rayon, x1 - x0, V(min(cote * x0, cote * x1), y, z), X)

    def _roue(self, cote, x, y, lieu, mouvement=()) -> None:
        """Un pneu sur sa jante, son flanc intérieur à `x` de l’axe de la
        mangeoire. La jante est une gouttière, un voile et un moyeu."""
        p, large = self.p, self.p.largeur_roue
        milieu, retrait = x + large / 2, 10
        pneu = self._tige_x(self.z, cote, x, x + large, y, self.z)
        # Un chanfrein : arrondis, les épaulements pèseraient 1,6 Mo dans la vue 3D.
        pneu = pneu.makeChamfer(18, [e for e in pneu.Edges if isinstance(e.Curve, Part.Circle)])
        pneu = pneu.cut(self._tige_x(JANTE, cote, x, x + large, y, self.z))
        jante = self._tige_x(JANTE, cote, x + retrait, x + large - retrait, y, self.z)
        for a, b in ((x + retrait, milieu - 2), (milieu + 2, x + large - retrait)):
            jante = jante.cut(self._tige_x(JANTE - 4, cote, a, b, y, self.z))
        jante = jante.fuse(self._tige_x(2 * AXE, cote, x, x + large, y, self.z))
        jante = jante.cut(self._tige_x(AXE, cote, x, x + large, y, self.z))
        commun = {"lieu": lieu, "mouvement": mouvement}
        taille = f"Ø {p.diametre_roue} × {large}"
        self._fixe("Pneu", CAOUTCHOUC, taille, p.diametre_roue, pneu, poids_kg=0, **commun)  # pesé avec sa jante
        self._fixe("Jante", ACIER, f"Ø {2 * JANTE}, axe Ø {2 * AXE}", large, jante.removeSplitter(),
                   poids_kg=p.poids_roue, **commun)
        bout = x + large
        ecrou = self._tige_x(15, cote, bout, bout + 10, y, self.z).cut(
            self._tige_x(AXE, cote, bout, bout + 10, y, self.z))
        self._fixe("Arrêt de roue", INOX, f"Bague Ø 30, axe Ø {2 * AXE}", 10, ecrou, **commun)

    def _jambe(self, avant: bool, cote: int) -> None:
        """Contre le flanc de la traverse du châssis, et un contrevent qui
        l’empêche de plier quand on pousse."""
        p, z, f, demi = self.p, self.z, self.flanc, JAMBE / 2
        y, vers = (-self.a, 1) if avant else (self.a, -1)
        bas, haut = z - SOUS_AXE, p.dessus_chassis
        x0, x1 = sorted((cote * f, cote * (f + JAMBE)))
        tube = _tube_carre(x0, x1, y - demi, y + demi, bas, haut, 2)
        recul, hauteur = BOULON_CONTREVENT
        contrevent = [(y + vers * recul, z + hauteur)]
        trous = [(y, h) for h in _boulons_jambe(p)] + contrevent
        if avant:
            trous += [(y, z + h) for h in BOULONS_CHAPE]
        else:
            tube = tube.cut(self._tige_x(AXE, cote, f, f + JAMBE, y, z))
        tube = self._percer_x(tube, cote, trous)
        self._fixe("Jambe", ACIER, f"Tube {JAMBE} × {JAMBE} × {TUBE}", haut - bas, tube)

        sol, dessous, pente = z + 65, p.dessous_chassis, 0.7
        loin, pres = (dessous - sol) / pente, (dessous - sol - 30) / pente
        x0, x1 = sorted((cote * (f - 5), cote * f))
        plat = profil_couche([(0, sol), (loin, dessous), (pres, dessous), (0, sol + 30)], x0, x1).fuse(
            self._en_x(cote, f - 25, f, pres, loin + 20, dessous - 5, dessous)).removeSplitter()
        if vers < 0:
            plat = plat.mirror(V(0, 0, 0), Y)
        plat.translate(V(0, y, 0))
        plat = self._percer_x(plat, cote, contrevent)
        vis = V(cote * (f - 14), y + vers * (pres + loin + 20) / 2, dessous - 10)
        plat = plat.cut(_cylindre(3.25, 20, vis, Z))  # la vis qui le tient sous la traverse
        self._fixe("Contrevent", ACIER, "Plat 25 × 5", math.hypot(loin, dessous - sol) + 40, plat)

    def _essieu_arriere(self) -> None:
        p, f = self.p, self.flanc + JAMBE
        roue = f + JEU_ROUE
        bout = roue + p.largeur_roue + 15
        self._fixe("Axe arrière", ACIER, f"Rond Ø {2 * AXE}", 2 * bout,
                   _cylindre(AXE, 2 * bout, V(-bout, self.a, self.z), X))
        for cote in (-1, 1):
            bague = self._tige_x(15, cote, f, roue, self.a, self.z).cut(
                self._tige_x(AXE, cote, f, roue, self.a, self.z))
            self._fixe("Bague d’essieu", ACIER, f"Bague Ø 30, axe Ø {2 * AXE}", JEU_ROUE, bague)
            self._roue(cote, roue, self.a, "arrière")

    def _roue_avant(self, cote: int) -> None:
        """La chape, fixe ; la fusée, son levier et la roue, qui tournent."""
        p, z, k, y, demi = self.p, self.z, self.k, -self.a, JAMBE / 2
        tourne = self._tourne(V(cote * k, y, z))
        pivot = _cylindre(8, 2 * SOUS_AXE, V(cote * k, y, z - SOUS_AXE), Z)
        chape = self._en_x(cote, k - 45, k - 37, y - demi, y + demi, z - 48, z + 48)
        for z0 in (z - 48, z + 40):
            chape = chape.fuse(self._en_x(cote, k - 45, k + 20, y - demi, y + demi, z0, z0 + 8))
        chape = self._percer_x(chape.cut(pivot).removeSplitter(), cote, [(y, z + h) for h in BOULONS_CHAPE])
        self._fixe("Chape de fusée", ACIER, "U 96 × 65 × 8", JAMBE, chape)

        flanc = k + DEPORT_PIVOT
        fusee = self._en_x(cote, k - 20, k + 20, y - demi, y + demi, z - 40, z + 40).fuse(
            self._tige_x(AXE, cote, k + 20, flanc + p.largeur_roue + 15, y, z)).fuse(pivot)
        self._fixe("Fusée pivotante", ACIER, f"Axe Ø {2 * AXE}, pivot Ø 16", p.largeur_roue + 85,
                   fusee.removeSplitter(), mouvement=tourne)
        bague = self._tige_x(15, cote, k + 20, flanc, y, z).cut(self._tige_x(AXE, cote, k + 20, flanc, y, z))
        self._fixe("Bague de fusée", ACIER, f"Bague Ø 30, axe Ø {2 * AXE}", DEPORT_PIVOT - 20, bague, mouvement=tourne)
        levier = self._en_x(cote, k - 15, k + 15, y + demi, y + LEVIER + 15, z - 4, z + 4).cut(self._axe(cote * k))
        self._fixe("Levier de fusée", ACIER, "Plat 30 × 8", LEVIER + 15 - demi, levier, mouvement=tourne)
        self._roue(cote, flanc, y, "avant", tourne)

    def _axe(self, x) -> Part.Shape:
        """Un axe de la barre de direction."""
        return _cylindre(5, 24, V(x, LEVIER - self.a, self.z - 16), Z)

    def _direction(self) -> None:
        p, z, f, y, demi = self.p, self.z, self.flanc, -self.a, JAMBE / 2
        tourne = self._tourne(self.centre)
        pivot = _cylindre(PIVOT, 80, V(0, y, z - 14), Z)

        def percer(forme, *xs):
            for x in xs:
                forme = forme.cut(_cylindre(TROU_M10, 80, V(x, y, z), Z))
            return forme

        tube = _tube_carre(-f, f, y - demi, y + demi, z + 10, z + 60, 0)
        self._fixe("Traverse de direction", ACIER, f"Tube {JAMBE} × {JAMBE} × {TUBE}", 2 * f, percer(
            tube.cut(pivot), BOULON_EQUERRE - f, *BOULONS_PLATINE, f - BOULON_EQUERRE))
        for cote in (-1, 1):
            equerre = self._en_x(cote, f - 45, f, y - 20, y + 20, z + 5, z + 10).fuse(
                self._en_x(cote, f - 5, f, y - 20, y + 20, z - 35, z + 10))
            equerre = percer(equerre.removeSplitter(), cote * (f - BOULON_EQUERRE))
            self._fixe("Équerre", ACIER, "Cornière 45 × 45 × 5", 40,
                       self._percer_x(equerre, cote, [(y, z + BOULONS_CHAPE[0])]))

        le_long, rayon = BUTEE
        angle, cote_butee = math.radians(p.braquage), demi + rayon
        bx = le_long * math.sin(angle) + cote_butee * math.cos(angle)
        by = y + le_long * math.cos(angle) - cote_butee * math.sin(angle)
        butees = [_cylindre(rayon, 18, V(s * bx, by, z - 8), Z) for s in (-1, 1)]
        platine = percer(boite(-110, 110, y - demi, y + LEVIER - 40, z + 4, z + 10).cut(pivot), *BOULONS_PLATINE)
        for butee in butees:
            platine = platine.cut(butee)
            self._fixe("Butée de direction", ACIER, f"Rond Ø {2 * rayon}", 18, butee)
        self._fixe("Platine de direction", ACIER, "Tôle 6 mm", 220, platine)
        self._fixe("Pivot de direction", ACIER, f"Boulon Ø {2 * PIVOT}", 80,
                   pivot.fuse(_cylindre(13, 10, V(0, y, z - 14), Z)).removeSplitter())

        devant = y - ATTELAGE

        def percer_attelage(forme):
            for recul in BOULONS_TIMON:
                forme = forme.cut(_cylindre(TROU_M10, 12, V(0, devant + recul, z - 4), Z))
            return forme

        palonnier = boite(-demi, demi, y - ATTELAGE - 25, y + LEVIER + 15, z - 4, z + 4)
        self._fixe("Palonnier", ACIER, f"Plat {JAMBE} × 8", ATTELAGE + LEVIER + 40,
                   percer_attelage(palonnier.cut(pivot).cut(self._axe(0))), mouvement=tourne)
        chape = boite(-demi, demi, devant - 25, devant + 25, z + 4, z + 8)
        for x in (-demi, demi - 5):
            chape = chape.fuse(boite(x, x + 5, devant - 25, devant + 25, z + 4, z + HAUT_BROCHE + 22))
        chape = percer_attelage(chape.cut(self._broche()).removeSplitter())
        self._fixe("Chape de timon", ACIER, "U 50 × 58 × 5", 50, chape,
                   mouvement=tourne)

        # Elle tourne dans un sens avec le palonnier, dans l’autre autour de son
        # axe : elle se déplace sans tourner.
        milieu = V(0, y + LEVIER, z)
        suit = self._tourne(self.centre, Rotation(milieu, Z, -p.braquage))
        barre = boite(-self.k - 15, self.k + 15, y + LEVIER - 10, y + LEVIER + 10, z - 12, z - 4)
        for x in (-self.k, 0, self.k):
            barre = barre.cut(self._axe(x))
            self._fixe("Axe de barre", INOX, "Rond Ø 10", 24, self._axe(x), mouvement=suit)
        self._fixe("Barre de direction", ACIER, "Plat 20 × 8", 2 * self.k + 30, barre, mouvement=suit)

    def _broche(self) -> Part.Shape:
        return _cylindre(6, 70, V(-35, -self.a - ATTELAGE, self.z + HAUT_BROCHE), X)

    def _timon(self) -> None:
        long, demi, tourne = self.p.longueur_timon, 20, self._tourne(self.centre)
        y, z = -self.a - ATTELAGE, self.z + HAUT_BROCHE

        def lever(forme):
            forme.rotate(V(0, y, z), X, -PENTE_TIMON)
            return forme

        # Son bout est arrondi : il se relève sans toucher le fond de la chape.
        barre = boite(-demi, demi, y - long, y, z - demi, z + demi).fuse(_cylindre(demi, 2 * demi, V(-demi, y, z), X))
        creux = demi - TUBE
        barre = barre.cut(boite(-creux, creux, y - long, y, z - creux, z + creux)).cut(
            _cylindre(creux, 2 * creux, V(-creux, y, z), X)).cut(self._broche())
        prise = y - long + 40
        barre = barre.cut(_cylindre(15, 2 * demi, V(-demi, prise, z), X))
        poignee = _cylindre(15, 600, V(-300, prise, z), X).cut(_cylindre(13, 600, V(-300, prise, z), X))
        commun = {"groupe": TIMON, "mouvement": tourne}
        self._fixe("Timon", ALUMINIUM, f"Tube 40 × 40 × {TUBE}", long + demi, lever(barre.removeSplitter()), **commun)
        self._fixe("Poignée de timon", ALUMINIUM, "Tube Ø 30 × 2", 600, lever(poignee), **commun)
        self._fixe("Broche de timon", INOX, "Broche à clip Ø 12", 70, self._broche(), **commun)

    def _cales(self, cote: int) -> None:
        """Deux coins de bois serrés contre une roue arrière par une tige
        filetée : la roue ne part ni en avant ni en arrière."""
        r, x = self.z, self.flanc + JAMBE + JEU_ROUE
        pied, haut = r * (math.sqrt(2) - 1), 0.45 * r  # un coin à 45°, tangent au pneu
        dos = pied + haut + 22
        filetee = _cylindre(5, 2 * dos + 10, V(cote * (x - 15), self.a - dos - 5, 40), Y)
        for sens in (-1, 1):
            coin = profil_couche([(pied, 0), (pied + haut, haut), (dos, haut), (dos, 0)],
                                 *sorted((cote * (x - 30), cote * (x + self.p.largeur_roue))))
            if sens < 0:
                coin = coin.mirror(V(0, 0, 0), Y)
            coin.translate(V(0, self.a, 0))
            self._fixe("Cale", DOUGLAS, f"Coin de {dos - pied:.0f} × {haut:.0f}", self.p.largeur_roue + 30,
                       coin.cut(filetee))
        self._fixe("Tige de cales", INOX, "Tige filetée M10", 2 * dos + 10, filetee)


def roues(p: Parametres, c: Collecte) -> None:
    _Train(p, c).dessiner()
