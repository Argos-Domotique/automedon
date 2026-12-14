"""Le seul fichier de paramètres de la mangeoire.

Change une cote ci-dessous, puis relance la génération :

    freecadcmd modele/generer.py

Toutes les cotes sont en millimètres entiers. Des cotes qui ne tiennent pas
ensemble sont refusées avec un message qui dit quoi corriger.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields

# Un cheval ne coince rien dans un trou de cette taille (mm).
PERCAGE_MAXI = 25
# Ouverture pour la tête jugée trop juste pour un comtois (ADR 0002).
OUVERTURE_TROP_JUSTE = 410
# Sous cette pente (degrés), l’eau traîne sur les volets et leurs ferrures
# n’ont plus la place de se replier dessous.
PENTE_VOLET_MINI = 8


class ParametresIncoherents(ValueError):
    """Des cotes qui ne tiennent pas ensemble."""


def _verifier_entiers(objet) -> None:
    for champ in fields(objet):
        valeur = getattr(objet, champ.name)
        if champ.type == "int" and (type(valeur) is not int or valeur <= 0):
            raise ParametresIncoherents(
                f"{champ.name} = {valeur!r} : il faut un nombre entier plus grand que zéro")


@dataclass(frozen=True)
class Lesque:
    """Une lesque debout dans sa case. À MESURER : ces cotes sont estimées à
    l’œil, à relever sur une dizaine de lesques avant le banc d’essai."""
    longueur: int = 460
    hauteur: int = 360
    epaisseur: int = 100
    a_mesurer: bool = True  # False une fois les lesques mesurées

    def __post_init__(self):
        _verifier_entiers(self)


@dataclass(frozen=True)
class Parametres:
    lesque: Lesque = Lesque()
    jeu_mini: int = 10  # entre la lesque et sa case, les deux côtés réunis

    # Au sol
    cote: int = 1500
    epaisseur_paroi: int = 50
    cases_par_face: int = 6

    # Une case. Le pas comprend la cloison ; c’est un minimum : si la rangée a
    # plus de place que n’en demandent ses cases, elles se la partagent.
    longueur_case: int = 500
    pas_case: int = 150
    hauteur_case: int = 370
    cloison: int = 12  # contreplaqué

    # Hauteurs, depuis le sol
    bord_recharge: int = 1650
    place_trappe: int = 150  # réservée sous la case (hypothèse, voir choix-trappe)
    dessous_chassis: int = 420  # au-dessus de roues d’environ 400

    # Le bac de chaque face, rentré sous les cases ; hauteurs depuis le sol, le
    # fond mesuré sur son dessus, là où la lesque se pose.
    bord_bac: int = 620
    fond_avant: int = 520
    fond_arriere: int = 770
    epaisseur_fond: int = 15  # contreplaqué
    percage_fond: int = 20  # diamètre des trous qui laissent passer l’eau

    # Ce que les chevaux peuvent ronger : un profilé de métal, aux arêtes arrondies
    protection: int = 2
    arrondi: int = 10

    # Bois : une paroi est une ossature entre deux peaux de contreplaqué, lisse
    # des deux côtés pour que rien n’accroche le foin ni un cheval.
    peau_paroi: int = 10
    largeur_ossature: int = 40
    longeron_largeur: int = 60
    longeron_hauteur: int = 80
    panneau_centre: int = 15
    tasseau_centre: int = 40

    # Le toit. Ouvert, un volet se tient debout à l’aplomb de la dernière
    # cloison de la rangée voisine : il doit être plus mince qu’elle, sinon il
    # couvrirait une case.
    sommet: int = 1800  # toit fermé, panneau solaire compris
    tole_volet: int = 2  # aluminium, roulée autour de l’axe de la charnière
    panneau_volet: int = 6  # contreplaqué
    jeu_volet: int = 1  # entre un volet et ce qu’il longe
    appui_volet: int = 2  # ce qu’un volet fermé prend sur la cloison, à son bout

    # Places réservées, à confirmer par choix-energie
    place_panneau: int = 30  # épaisseur du panneau solaire, sur le chapeau
    energie_longueur: int = 280  # la batterie, et autant pour le boîtier
    energie_largeur: int = 180
    energie_hauteur: int = 230

    def __post_init__(self):
        _verifier_entiers(self)
        self._verifier_paroi()
        self._verifier_rangees()
        self._verifier_lesque()
        self._verifier_hauteurs()
        self._verifier_bac()
        self._verifier_arrondi()
        self._verifier_toit()
        self._verifier_energie()

    @property
    def interieur(self) -> int:
        """D’une paroi à l’autre."""
        return self.cote - 2 * self.epaisseur_paroi

    @property
    def longueur_rangee(self) -> int:
        """Moulinet : une rangée va d’une paroi à la rangée voisine."""
        return self.interieur - self.longueur_case

    @property
    def pas_reel(self) -> int:
        return self.longueur_rangee // self.cases_par_face

    @property
    def largeur_case(self) -> int:
        """Entre deux cloisons."""
        return self.pas_reel - self.cloison

    @property
    def centre(self) -> int:
        """Côté du centre fixe, que les quatre rangées entourent."""
        return self.interieur - 2 * self.longueur_case

    @property
    def dessus_chassis(self) -> int:
        return self.dessous_chassis + self.longeron_hauteur

    @property
    def bas_case(self) -> int:
        return self.bord_recharge - self.hauteur_case

    @property
    def bas_paroi(self) -> int:
        """Aussi le haut de l’ouverture pour la tête."""
        return self.bas_case - self.place_trappe

    @property
    def ouverture_tete(self) -> int:
        return self.bas_paroi - self.bord_bac

    @property
    def pente_fond(self) -> float:
        return (self.fond_arriere - self.fond_avant) / self.longueur_case

    @property
    def epaisseur_fond_verticale(self) -> float:
        """Le fond penche : mesuré d’aplomb, il est un peu plus épais."""
        return self.epaisseur_fond * math.hypot(1, self.pente_fond)

    def dessus_fond(self, v: float) -> float:
        """Hauteur du fond à `v` de l’extérieur de la mangeoire."""
        return self.fond_avant + (v - self.epaisseur_paroi) * self.pente_fond

    @property
    def point_bas(self) -> int:
        """Où l’eau se rassemble, compté depuis l’extérieur : assez loin pour
        tomber derrière le longeron du châssis, pas dessus."""
        return max(self.longeron_largeur, self.epaisseur_paroi) + 10

    @property
    def haut_egouttoir(self) -> float:
        """Le coin de bois qui renvoie l’eau du bord vers le point bas."""
        return self.dessus_fond(self.point_bas) + 0.75 * (self.point_bas - self.epaisseur_paroi)

    @property
    def epaisseur_volet(self) -> int:
        return self.tole_volet + self.panneau_volet

    @property
    def axe_volet(self) -> int:
        """Hauteur de l’axe des charnières : dessous la place du panneau et le
        chapeau bombé."""
        return self.sommet - self.place_panneau - 20

    @property
    def portee_volet(self) -> float:
        """De l’extérieur à l’axe des charnières, à plat."""
        return (self.cote - self.centre) / 2 + self.jeu_volet + self.epaisseur_volet / 2

    @property
    def angle_volet(self) -> float:
        """Pente d’un volet fermé (radians) : son dessous, au ras de
        l’extérieur, se pose sur le bord de recharge."""
        demi, monte = self.epaisseur_volet / 2, self.axe_volet - self.bord_recharge
        return math.acos(demi / math.hypot(monte, self.portee_volet)) - math.atan2(self.portee_volet, monte)

    def dessous_volet(self, v: float) -> float:
        """Hauteur du dessous d’un volet fermé, à `v` de l’extérieur."""
        a = self.angle_volet
        return self.axe_volet - (self.portee_volet - v) * math.tan(a) - self.epaisseur_volet / 2 / math.cos(a)

    @property
    def sommet_ouvert(self) -> float:
        a, demi = self.angle_volet, self.epaisseur_volet / 2
        return self.axe_volet + (self.portee_volet + demi * math.sin(a)) / math.cos(a)

    # La béquille d’un volet, ses distances depuis l’axe des charnières.
    @property
    def attache_bequille(self) -> int:
        return round(0.235 * self.portee_volet)

    @property
    def longueur_bequille(self) -> int:
        return round(0.54 * self.portee_volet)

    @property
    def cote_panneau(self) -> int:
        """Côté de la place du panneau solaire, entre les volets ouverts."""
        return self.centre - 40

    def _verifier_paroi(self) -> None:
        mini = 2 * self.peau_paroi + 20
        if self.epaisseur_paroi < mini:
            raise ParametresIncoherents(
                f"paroi de {self.epaisseur_paroi} mm trop mince pour deux peaux de "
                f"{self.peau_paroi} mm et leur ossature : mettre epaisseur_paroi à {mini} mm au moins")

    def _verifier_rangees(self) -> None:
        mini = 2 * max(self.longeron_largeur, self.panneau_centre + self.tasseau_centre)
        if self.centre < mini:
            raise ParametresIncoherents(
                f"centre fixe de {self.centre} mm, il en faut {mini} : mettre longueur_case à "
                f"{(self.interieur - mini) // 2} mm au plus, ou cote à {self.cote + mini - self.centre} mm au moins")
        besoin = self.cases_par_face * self.pas_case
        if besoin > self.longueur_rangee:
            raise ParametresIncoherents(
                f"{self.cases_par_face} cases de {self.pas_case} mm demandent {besoin} mm, une rangée n’en a que "
                f"{self.longueur_rangee} dans un côté de {self.cote} mm : mettre cote à "
                f"au moins {self.cote + besoin - self.longueur_rangee} mm, ou cases_par_face à au plus "
                f"{self.longueur_rangee // self.pas_case}, ou pas_case à au plus "
                f"{self.longueur_rangee // self.cases_par_face} mm")

    def _verifier_lesque(self) -> None:
        lesque, jeu = self.lesque, self.jeu_mini
        if lesque.epaisseur + jeu > self.largeur_case:
            pas = lesque.epaisseur + jeu + self.cloison
            raise ParametresIncoherents(
                f"lesque de {lesque.epaisseur} mm d’épaisseur trop épaisse pour une case de {self.largeur_case} mm "
                f"entre cloisons ({jeu} mm de jeu demandés) : mettre pas_case à au moins {pas} mm, avec "
                f"cases_par_face à au plus {self.longueur_rangee // pas} ou cote à au moins "
                f"{self.cote - self.longueur_rangee + self.cases_par_face * pas} mm")
        for quoi, mesure, nom in (("longueur", lesque.longueur, "longueur_case"),
                                  ("hauteur", lesque.hauteur, "hauteur_case")):
            case = getattr(self, nom)
            if mesure + jeu > case:
                raise ParametresIncoherents(
                    f"lesque de {mesure} mm de {quoi} trop grande pour une case de {case} mm "
                    f"({jeu} mm de jeu demandés) : mettre {nom} à au moins {mesure + jeu} mm")

    def _verifier_hauteurs(self) -> None:
        mini = self.dessus_chassis + self.place_trappe + self.hauteur_case
        if self.bord_recharge < mini:
            raise ParametresIncoherents(
                f"bord de recharge à {self.bord_recharge} mm trop bas pour le châssis, la place de la trappe et "
                f"les cases : mettre bord_recharge à au moins {mini} mm")

    def _verifier_bac(self) -> None:
        haut_lesque = self.fond_arriere + self.lesque.hauteur
        if haut_lesque > self.bas_paroi:
            raise ParametresIncoherents(
                f"une lesque tombée, posée debout sur le fond du bac, monte à {haut_lesque} mm et empêche la trappe "
                f"de se refermer (sa place commence à {self.bas_paroi} mm) : mettre fond_arriere à au plus "
                f"{self.bas_paroi - self.lesque.hauteur} mm, ou bord_recharge à au moins "
                f"{self.bord_recharge + haut_lesque - self.bas_paroi} mm")
        mini = math.ceil(self.dessus_chassis + self.epaisseur_fond_verticale)
        if self.fond_avant < mini:
            raise ParametresIncoherents(
                f"fond du bac à {self.fond_avant} mm devant, dans le châssis : mettre fond_avant à au moins {mini} mm")
        # Un quart : en dessous, ni l’eau ni le foin ne descendent vers le cheval.
        mini = self.fond_avant + math.ceil(self.longueur_case / 4)
        if self.fond_arriere < mini:
            raise ParametresIncoherents(
                f"pente du fond du bac trop faible ({self.fond_avant} mm devant, {self.fond_arriere} mm derrière) : "
                f"mettre fond_arriere à au moins {mini} mm")
        mini = max(self.fond_avant + self.largeur_ossature, math.ceil(self.haut_egouttoir))
        if self.bord_bac < mini:
            raise ParametresIncoherents(
                f"bord du bac à {self.bord_bac} mm, trop bas pour retenir le foin sur un fond à {self.fond_avant} mm : "
                f"mettre bord_bac à au moins {mini} mm")
        if self.ouverture_tete <= OUVERTURE_TROP_JUSTE:
            raise ParametresIncoherents(
                f"ouverture pour la tête de {self.ouverture_tete} mm, il en faut plus de {OUVERTURE_TROP_JUSTE} mm : "
                f"mettre bord_bac à au plus {self.bas_paroi - OUVERTURE_TROP_JUSTE - 1} mm")
        if self.percage_fond > PERCAGE_MAXI:
            raise ParametresIncoherents(
                f"trous de {self.percage_fond} mm dans le fond du bac : mettre percage_fond à au plus "
                f"{PERCAGE_MAXI} mm, pour que rien ne s’y coince")

    def _verifier_arrondi(self) -> None:
        mini = self.protection + 1
        maxi = min(self.epaisseur_paroi // 2, self.largeur_ossature) - 1
        if not mini <= self.arrondi <= maxi:
            raise ParametresIncoherents(
                f"arrondi de {self.arrondi} mm impossible sur un bord de {self.epaisseur_paroi} mm couvert de "
                f"{self.protection} mm de métal : mettre arrondi entre {mini} mm et {maxi} mm")

    def _verifier_toit(self) -> None:
        besoin = self.epaisseur_volet + 2 * self.jeu_volet + self.appui_volet
        if self.cloison < besoin:
            raise ParametresIncoherents(
                f"cloison de {self.cloison} mm trop mince pour qu’un volet de {self.epaisseur_volet} mm se tienne "
                f"ouvert au-dessus sans couvrir une case : mettre cloison à au moins {besoin} mm")
        a, demi, fixe = math.radians(PENTE_VOLET_MINI), self.epaisseur_volet / 2, self.sommet - self.axe_volet
        mini = math.ceil(self.bord_recharge + fixe + self.portee_volet * math.tan(a) + demi / math.cos(a))
        if self.sommet < mini:
            raise ParametresIncoherents(
                f"toit trop plat avec un sommet à {self.sommet} mm : mettre sommet à au moins {mini} mm")
        # Plus haut, la béquille serait trop debout pour tenir le volet au vent.
        maxi = math.floor(self.bord_recharge + fixe + 0.85 * self.longueur_bequille - self.attache_bequille)
        if self.sommet > maxi:
            raise ParametresIncoherents(
                f"toit trop pointu avec un sommet à {self.sommet} mm : mettre sommet à au plus {maxi} mm")

    def _verifier_energie(self) -> None:
        """Deux places côte à côte dans le centre fixe, entre ses tasseaux."""
        mini = max(self.energie_longueur + 2 * (self.panneau_centre + self.tasseau_centre),
                   2 * (self.energie_largeur + self.panneau_centre))
        if self.centre < mini:
            raise ParametresIncoherents(
                f"centre fixe de {self.centre} mm trop petit pour la batterie et le boîtier, il en faut {mini} : "
                f"réduire energie_longueur ou energie_largeur, ou mettre cote à au moins "
                f"{self.cote + mini - self.centre} mm")
        maxi = self.bord_recharge - self.dessus_chassis - 2 * self.panneau_centre
        if self.energie_hauteur > maxi:
            raise ParametresIncoherents(
                f"places de la batterie et du boîtier de {self.energie_hauteur} mm trop hautes pour le centre fixe : "
                f"mettre energie_hauteur à au plus {maxi} mm")


MANGEOIRE = Parametres()
