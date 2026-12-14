"""Le seul fichier de paramètres de la mangeoire.

Change une cote ci-dessous, puis relance la génération :

    freecadcmd modele/generer.py

Toutes les cotes sont en millimètres entiers. Des cotes qui ne tiennent pas
ensemble sont refusées avec un message qui dit quoi corriger.
"""

from __future__ import annotations

from dataclasses import dataclass, fields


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

    # Bois : une paroi est une ossature entre deux peaux de contreplaqué, lisse
    # des deux côtés pour que rien n’accroche le foin ni un cheval.
    peau_paroi: int = 10
    largeur_ossature: int = 40
    longeron_largeur: int = 60
    longeron_hauteur: int = 80
    panneau_centre: int = 15
    tasseau_centre: int = 40

    def __post_init__(self):
        _verifier_entiers(self)
        self._verifier_paroi()
        self._verifier_rangees()
        self._verifier_lesque()
        self._verifier_hauteurs()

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


MANGEOIRE = Parametres()
