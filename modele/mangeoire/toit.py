"""Le toit : quatre volets en pente, un par rangée, et le chapeau du centre.

Les volets suivent le moulinet des rangées. Ouvert, un volet se tient debout à
l’aplomb de la dernière cloison de la rangée voisine : c’est la seule bande qui
ne couvre aucune case, large d’une cloison. Dans cette bande se partagent, de
dehors en dedans : un jeu, le volet debout, un jeu, et l’appui du bout du volet
voisin. D’où un volet mince, une tôle d’aluminium sur du contreplaqué, sans
raidisseur : fermé, il porte sur ses quatre bords.

La pluie : la tôle est roulée autour de l’axe de la charnière, et ce nez rond
couvre son support dans toutes les positions. Le bout d’un volet s’arrête
au-dessus du pignon, dont l’épaulement en pente mène dehors l’eau qui passe. Les
quatre volets s’ouvrent dans n’importe quel ordre : aucun ne recouvre l’autre.

Béquille et verrou sont au bout de chaque volet, au-dessus de la paroi : même
ouverts, ils ne couvrent aucune case.

Les pièces d’un volet se décrivent à plat, l’axe de la charnière en
(v = portee_volet, z = axe_volet), puis `_incliner` leur donne la pente.
"""

from __future__ import annotations

import math

import FreeCAD
import Part

from mangeoire.commun import (
    ALUMINIUM, CENTRE, CONTREPLAQUE, ENERGIE, FACES, INOX, RESERVE, TOIT, poser, sur_face)
from mangeoire.piece import Collecte, Rotation, boite, profil_couche, profil_vertical
from parametres import Parametres

V = FreeCAD.Vector
X = V(1, 0, 0)

RIVE = 20  # épaisseur de la planche qui ferme le bout d’un volet, sur la paroi
PATTE = 40  # longueur d’une patte de charnière
BOULON = 3  # rayon des axes de la béquille
BEQUILLE = (6, 12)  # plat d’aluminium
CREUX = 13  # de l’axe du volet à celui de la béquille repliée dessous
PIED = 12  # hauteur de l’axe du sabot sur la paroi


def _cylindre_u(rayon, u0, u1, v, z) -> Part.Shape:
    return Part.makeCylinder(rayon, u1 - u0, V(u0, v, z), X)


def _plaque(sommets, v0, v1) -> Part.Shape:
    """Une plaque debout face au cheval : son contour en (u, z), de v0 à v1."""
    points = [V(u, v0, z) for u, z in sommets]
    return Part.Face(Part.makePolygon([*points, points[0]])).extrude(V(0, v1 - v0, 0))


def _bande(p: Parametres) -> tuple[float, float, float]:
    """La bande d’une cloison, comptée depuis l’extérieur : où elle commence,
    où s’arrête le volet debout (jeux compris), où elle finit."""
    debut = (p.cote - p.centre) / 2
    return debut, debut + p.epaisseur_volet + p.jeu_volet, debut + p.cloison


def _haut_pignon(p: Parametres) -> float:
    """Juste sous le nez du volet, sans gêner son dessous."""
    return min(p.axe_volet - p.epaisseur_volet / 2 - p.jeu_volet, p.dessous_volet(_bande(p)[0]))


def _bornes_volet(p: Parametres) -> tuple[float, float]:
    """En u : de l’extérieur à l’appui sur le pignon voisin."""
    return -p.cote / 2, p.centre / 2 - p.epaisseur_volet - 2 * p.jeu_volet


def _pattes(p: Parametres) -> list[float]:
    """Le milieu en u des pattes de charnière."""
    u0, u1 = _bornes_volet(p)
    n = max(2, round((u1 - u0) / 250))
    return [u0 + 80 + k * (u1 - u0 - 160) / (n - 1) for k in range(n)]


class _Volet:
    """Ce qui bouge avec le volet d’une face, et les ferrures qui le tiennent."""

    def __init__(self, p: Parametres, c: Collecte, face: int):
        self.p, self.c, self.face, self.lieu = p, c, face, f"face {face}"
        self.h, self.z, self.r = p.portee_volet, p.axe_volet, p.epaisseur_volet / 2
        self.pente = math.degrees(p.angle_volet)
        self.u0, self.u1 = _bornes_volet(p)
        self.u_bequille, self.u_verrou = self.u0 + RIVE + 12, self.u0 + RIVE + 15
        self.s_verrou = round(0.856 * self.h)
        self.ouvrir = self._rotation(self.h, self.z, -(90 + self.pente))

    def _rotation(self, v, z, angle) -> Rotation:
        x, _, y, _ = sur_face(self.p, self.face, 0, 0, v, v)
        return Rotation(V(x, y, z), [X, V(0, 1, 0), V(-1, 0, 0), V(0, -1, 0)][self.face - 1], angle)

    def _incliner(self, forme: Part.Shape) -> Part.Shape:
        forme.rotate(V(0, self.h, self.z), X, self.pente)
        return forme

    def _incline(self, s, n) -> tuple[float, float]:
        """Le point (v, z) à `s` de l’axe sur la pente et `n` au-dessus de lui."""
        a = self.p.angle_volet
        return (self.h - s * math.cos(a) - n * math.sin(a), self.z - s * math.sin(a) + n * math.cos(a))

    def _a_l_aplomb(self, v, n) -> tuple[float, float]:
        """Le point de la ligne `n` qui est à `v` de l’extérieur."""
        a = self.p.angle_volet
        return v, self.z - (self.h - v) * math.tan(a) + n / math.cos(a)

    def _mobile(self, designation, materiau, section, longueur, forme, *avant: Rotation) -> None:
        self.c.ajouter(TOIT, designation, materiau, section, longueur, poser(self.p, self.face, forme), self.lieu,
                       self.face, (*avant, self.ouvrir))

    def _fixe(self, designation, materiau, section, longueur, forme) -> None:
        self.c.ajouter(TOIT, designation, materiau, section, longueur, poser(self.p, self.face, forme), self.lieu)

    def dessiner(self) -> None:
        self._panneau()
        self._charniere()
        self._bequille()
        self._verrou()

    def _panneau(self) -> None:
        """La tôle, roulée autour de l’axe en haut et pliée sur les trois autres
        bords, et le contreplaqué qu’elle coiffe."""
        p, r, t, u0, u1 = self.p, self.r, self.p.tole_volet, self.u0, self.u1
        debut = r + 0.5  # le contreplaqué commence derrière le nez
        sous_tole = r - t
        dehors = profil_couche([
            self._incline(0, r), (*self._a_l_aplomb(0, r), r), (*self._a_l_aplomb(0, -r), 0.75 * t),
            self._incline(debut, -r), self._incline(debut, sous_tole), self._incline(0, sous_tole)], u0, u1)
        bois = profil_couche([
            self._incline(debut, sous_tole), (*self._a_l_aplomb(t, sous_tole), r - t), self._a_l_aplomb(t, -r),
            self._incline(debut, -r)], u0 + t, u1 - t)

        def coin(forme, retrait):
            """Arrondi vu d’en haut, comme le poteau dessous."""
            return forme.common(profil_vertical([
                (u0 + retrait, retrait, p.arrondi - retrait), (u1, retrait), (u1, self.h + r), (u0 + retrait, self.h + r)],
                p.bord_recharge - 10, p.sommet))

        tole = dehors.fuse(_cylindre_u(r, u0, u1, self.h, self.z))
        tole = tole.cut(_cylindre_u(sous_tole, u0, u1, self.h, self.z))
        bois = coin(bois, t)
        tole = coin(tole, 0).cut(bois)
        percage = self._incliner(Part.makeCylinder(4, 4 * r, V(self.u_verrou, self.h - self.s_verrou, self.z - 2 * r)))
        tole, bois = tole.cut(percage), bois.cut(percage)
        for u in _pattes(p):  # le nez s’interrompt pour laisser passer la patte
            tole = tole.cut(self._incliner(boite(u - PATTE / 2 - 0.5, u + PATTE / 2 + 0.5, self.h - r - 0.2,
                                                 self.h + 2 * r, self.z - 2 * r, self.z + 2 * r)))
        largeur = round(self.h / math.cos(p.angle_volet) + r)
        self._mobile("Tôle de volet", ALUMINIUM, f"Tôle {t} mm, {u1 - u0:g} × {largeur}", u1 - u0, tole)
        self._mobile("Panneau de volet", CONTREPLAQUE, f"Contreplaqué {p.panneau_volet} mm, "
                     f"{u1 - u0 - 2 * t:g} × {largeur - round(2 * r) - t}", u1 - u0 - 2 * t, bois)

    def _charniere(self) -> None:
        """L’axe dans le nez du volet, et les pattes roulées autour de lui,
        encastrées au dos du pignon."""
        p, r = self.p, self.r
        creux = r - p.tole_volet
        self._fixe("Axe de volet", INOX, f"Rond Ø {2 * creux:g}", self.u1 - self.u0 - 2,
                   _cylindre_u(creux, self.u0 + 1, self.u1 - 1, self.h, self.z))
        bas = self.z - (p.axe_volet - p.bord_recharge) // 2
        for u in _pattes(p):
            a, b = u - PATTE / 2, u + PATTE / 2
            patte = _cylindre_u(r, a, b, self.h, self.z).fuse(
                boite(a, b, self.h + creux, self.h + r, bas, self.z)).cut(_cylindre_u(creux, a, b, self.h, self.z))
            self._fixe("Patte de charnière", INOX, f"Plat {PATTE} × {p.tole_volet}", self.z - bas, patte)

    def _bequille(self) -> None:
        """Repliée sous le volet fermé ; volet ouvert, elle descend dans le
        sabot, sur la paroi, où la goupille la tient dans les deux sens."""
        p, u, s = self.p, self.u_bequille, self.p.attache_bequille
        epaisseur, largeur = BEQUILLE
        long, demi, rond = p.longueur_bequille, epaisseur / 2, largeur / 2
        v, z = self.h - s, self.z - CREUX

        def joues(v, z0, z1, axe):
            """Deux joues de 2 mm de part et d’autre de la béquille, percées."""
            joue = [boite(u + a, u + a + 2, v - 12, v + 12, z0, z1) for a in (-demi - 3, demi + 1)]
            return joue[0].fuse(joue[1]), _cylindre_u(BOULON, u - 10, u + 10, v, axe)

        plat = boite(u - demi, u + demi, v - long, v, z - rond, z + rond)
        for bout in (v, v - long):
            plat = plat.fuse(_cylindre_u(rond, u - demi, u + demi, bout, z))
        for bout in (v, v - long):
            plat = plat.cut(_cylindre_u(BOULON, u - demi, u + demi, bout, z))
        # Où elle va : du volet debout au sabot.
        descente = self.z + s - (p.bord_recharge + PIED)
        recul = math.sqrt(long ** 2 - descente ** 2)
        pivot = self._rotation(*self._incline(s, -CREUX), 90 + math.degrees(math.atan2(descente, recul)))
        self._mobile("Béquille", ALUMINIUM, f"Plat {largeur} × {epaisseur}", long + largeur,
                     self._incliner(plat.removeSplitter()), pivot)

        chape, trou = joues(v, z - rond, self.z - self.r, z)
        chape = chape.fuse(boite(u - demi - 3, u + demi + 3, v - 12, v + 12, self.z - self.r - 2, self.z - self.r))
        self._mobile("Chape de béquille", ALUMINIUM, "U 12 × 15 × 2", 24, self._incliner(chape.cut(trou)))
        self._mobile("Axe de béquille", INOX, f"Rond Ø {2 * BOULON}", 12,
                     self._incliner(_cylindre_u(BOULON, u - 6, u + 6, v, z)))

        pied, sol = self.h - CREUX - recul, p.bord_recharge
        sabot, trou = joues(pied, sol, sol + 20, sol + PIED)
        sabot = sabot.fuse(boite(u - demi - 3, u + demi + 3, pied - 12, pied + 12, sol, sol + 2))
        self._fixe("Sabot de béquille", ALUMINIUM, "U 12 × 20 × 2", 24, sabot.cut(trou))
        self._fixe("Goupille de béquille", INOX, f"Rond Ø {2 * BOULON}", 16,
                   _cylindre_u(BOULON, u - 8, u + 8, pied, sol + PIED))

    def _verrou(self) -> None:
        """Un quart de tour : sa tête basse sur le toit, sa came sous la gâche
        vissée à la rive."""
        u, v, z, rive = self.u_verrou, self.h - self.s_verrou, self.z, self.u0 + RIVE
        tete = Part.makeCylinder(10, 2, V(u, v, z + self.r))
        tete = tete.makeFillet(1, [a for a in tete.Edges if abs(a.BoundBox.ZMin - z - self.r - 2) < 1e-6
                                   and a.BoundBox.ZLength < 1e-6])
        verrou = tete.fuse(Part.makeCylinder(4, 12 + self.r, V(u, v, z - 12))).fuse(
            boite(rive + 3, u, v - 4, v + 4, z - 12, z - 9))
        self._mobile("Verrou", INOX, "Quart de tour Ø 20", 18, self._incliner(verrou))
        gache = boite(rive, rive + 2, v - 8, v + 8, z - 13, z - 6.5).fuse(
            boite(rive, rive + 9, v - 8, v + 8, z - 8.5, z - 6.5))
        self._fixe("Gâche", INOX, "Cornière 9 × 6 × 2", 16, self._incliner(gache))


def _pignon(p: Parametres, c: Collecte, face: int) -> None:
    """Debout sur la dernière cloison de la rangée voisine et sur le centre
    fixe, il porte les charnières. Au dos, un épaulement en pente reçoit le bout
    du volet voisin. La rive ferme l’autre bout du volet, sur la paroi."""
    debut, dos, fin = _bande(p)
    lieu, sol, haut, t = f"face {face}", p.bord_recharge, _haut_pignon(p), p.protection
    u0, u1 = -p.cote / 2, p.centre / 2 - p.cloison
    # Où le dessous du volet voisin atteint le haut du pignon.
    a = p.angle_volet
    coude = u0 + p.portee_volet - (p.axe_volet - p.epaisseur_volet / 2 / math.cos(a) - haut) / math.tan(a)
    pignon = _plaque([(u0, sol), (u0, haut), (u1, haut), (u1, sol)], debut, dos).fuse(
        _plaque([(u0, sol), (coude, haut), (u1, haut), (u1, sol)], dos, fin)).removeSplitter()
    creux, bas = p.portee_volet + p.epaisseur_volet / 2 - p.tole_volet, (p.axe_volet + sol) // 2
    for u in _pattes(p):
        pignon = pignon.cut(boite(u - PATTE / 2, u + PATTE / 2, creux, fin, bas, haut))
    # Le bout dépasse du volet voisin, à portée de dents : il est coiffé.
    retour = u0 + 20
    pignon = pignon.cut(boite(u0, u0 + t, debut, dos, sol, haut)).cut(boite(u0, retour, dos - t, dos, sol, haut))
    c.ajouter(TOIT, "Pignon", CONTREPLAQUE, f"Contreplaqué {p.cloison} mm, {u1 - u0:g} × {haut - sol:.0f}", u1 - u0,
              poser(p, face, pignon), lieu)
    c.ajouter(TOIT, "Protection de pignon", ALUMINIUM, f"Cornière 20 × {dos - debut:g} × {t}", haut - sol, poser(
        p, face, profil_vertical([(u0, debut), (u0, dos, t + 1), (retour, dos), (retour, dos - t), (u0 + t, dos - t),
                                  (u0 + t, debut)], sol, haut)), lieu)

    e = p.epaisseur_paroi
    rive = profil_couche([(e, sol), (e, p.dessous_volet(e)), (debut, p.dessous_volet(debut)), (debut, sol)],
                         u0, u0 + RIVE)
    c.ajouter(TOIT, "Rive", CONTREPLAQUE, f"Contreplaqué {RIVE} mm, {debut - e:g} × {p.dessous_volet(debut) - sol:.0f}",
              debut - e, poser(p, face, rive), lieu)


def _chapeau(p: Parametres, c: Collecte) -> None:
    """Une tôle bombée sur le centre fixe. Son bord relevé laisse autour d’elle
    une rigole qui mène l’eau, par les quatre coins, aux épaulements des pignons."""
    t, haut, plat = p.tole_volet, _haut_pignon(p), p.axe_volet + 2
    bord = p.centre / 2 - p.epaisseur_volet - 2 * p.jeu_volet
    demi = bord - 10

    def carre(d, z0, z1):
        return boite(-d, d, -d, d, z0, z1)

    def bombe(d, z0):
        """Une pyramide à peine pointue : 12 mm de haut, 10 mm de côté au bout."""
        forme = Part.makeWedge(-d, 0, -d, -5, -5, d, 12, d, 5, 5)
        forme.rotate(V(0, 0, 0), X, 90)
        forme.translate(V(0, 0, z0))
        return forme

    dehors = carre(demi, haut, plat).fuse(bombe(demi, plat))
    dedans = carre(demi - t, haut, plat - t).fuse(bombe(demi - t, plat - t))
    chapeau = dehors.cut(dedans).fuse(carre(bord, haut, haut + t).cut(carre(demi - t, haut, haut + t)))
    c.ajouter(TOIT, "Chapeau", ALUMINIUM, f"Tôle {t} mm, {2 * bord:g} × {2 * bord:g}", 2 * bord,
              chapeau.removeSplitter())


def _energie(p: Parametres, c: Collecte) -> None:
    """Le panneau solaire sur le chapeau ; la batterie et le boîtier sur une
    tablette en haut du centre fixe, un caisson fermé."""
    cote, haut, ep = p.cote_panneau, p.bord_recharge, p.panneau_centre
    bas = haut - p.energie_hauteur
    demi, large = p.centre / 2 - ep, p.centre / 2 - ep - p.tasseau_centre
    c.ajouter(CENTRE, "Tablette", CONTREPLAQUE, f"Contreplaqué {ep} mm, {2 * demi:g} × {2 * large:g}", 2 * demi,
              boite(-large, large, -demi, demi, bas - ep, bas))
    c.ajouter(ENERGIE, "Place du panneau solaire", RESERVE, f"{cote} × {cote} × {p.place_panneau}", cote,
              boite(-cote / 2, cote / 2, -cote / 2, cote / 2, p.sommet - p.place_panneau, p.sommet))
    u, v = p.energie_longueur / 2, p.energie_largeur
    for designation, y in (("Place de la batterie", -demi), ("Place du boîtier", demi - v)):
        c.ajouter(ENERGIE, designation, RESERVE, f"{p.energie_longueur} × {v} × {p.energie_hauteur}",
                  p.energie_longueur, boite(-u, u, y, y + v, bas, haut))


def toit(p: Parametres, c: Collecte) -> None:
    for face in FACES:
        _pignon(p, c, face)
        _Volet(p, c, face).dessiner()
    _chapeau(p, c)
    _energie(p, c)
