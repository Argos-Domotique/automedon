"""Le poids de la mangeoire, à vide et chargée, et ce que ses roues portent.

Une pièce pèse son volume fois la densité de sa matière, ou le poids du vendeur
si elle en a un. S’y ajoutent la quincaillerie non dessinée et la réserve pour
les trappes et l’énergie, qui ne sont pas encore choisies. « À vide » veut dire
sans foin : la réserve et le timon y sont.
"""

from __future__ import annotations

from dataclasses import dataclass

from mangeoire.commun import (
    ACIER, ALUMINIUM, CONTREPLAQUE, DOUGLAS, ENERGIE, FACES, FOIN, INOX, LESQUES, TRAPPES)
from mangeoire.modele import Modele
from parametres import MARGE_ROUES, Parametres, ParametresIncoherents

ROUES_PORTEUSES = 4


def _densites(p: Parametres) -> dict[str, int]:
    """En kg/m³. Sans valeur par défaut : un nouveau matériau s’ajoute ici."""
    return {DOUGLAS: p.densite_douglas, CONTREPLAQUE: p.densite_contreplaque, FOIN: p.densite_foin,
            ALUMINIUM: 2700, ACIER: 7850, INOX: 7900}


@dataclass(frozen=True)
class Poids:
    """En kilos, sans arrondi."""
    parametres: Parametres
    materiaux: float
    commerce: float  # les roues et la quincaillerie non dessinée
    foin: float
    reserve: float

    @property
    def vide(self) -> float:
        return self.materiaux + self.commerce + self.reserve

    @property
    def charge(self) -> float:
        return self.vide + self.foin

    @property
    def admissible(self) -> int:
        return ROUES_PORTEUSES * self.parametres.charge_roue

    def verifier(self) -> None:
        p = self.parametres
        if self.charge > p.poids_maxi:
            raise ParametresIncoherents(
                f"mangeoire de {self.charge:.1f} kg foin compris, au-dessus des {p.poids_maxi} kg qu’on déplace à 2 "
                f"ou 3 : réduire cote, cases_par_face, une épaisseur de bois, ou reserve_trappe et reserve_energie")
        mini = int(-(-self.charge * MARGE_ROUES // ROUES_PORTEUSES))
        if p.charge_roue < mini:
            raise ParametresIncoherents(
                f"roues de {p.charge_roue} kg de charge trop faibles pour {self.charge:.0f} kg et leur marge : mettre "
                f"charge_roue à au moins {mini} kg")

    def publie(self) -> dict[str, int]:
        noms = ("vide", "charge", "materiaux", "commerce", "reserve", "foin")
        return {
            **{nom: round(getattr(self, nom)) for nom in noms},
            "maxi": self.parametres.poids_maxi,
            "roues_admissible": self.admissible,
            "roues_marge_pourcent": round(100 * (self.admissible / self.charge - 1)),
        }


def peser(modele: Modele) -> Poids:
    p, densites = modele.parametres, _densites(modele.parametres)
    materiaux = foin = 0.0
    commerce = float(p.poids_quincaillerie)
    for piece in modele.pieces:
        if piece.groupe in (TRAPPES, ENERGIE):
            continue  # des vides à garder : leur poids est dans la réserve
        if piece.poids_kg is not None:
            commerce += piece.poids_kg
            continue
        kilos = piece.locale.Volume * 1e-9 * densites[piece.materiau]
        if piece.groupe == LESQUES:
            foin += kilos
        else:
            materiaux += kilos
    reserve = p.reserve_trappe * p.cases_par_face * len(FACES) + p.reserve_energie
    return Poids(p, materiaux, commerce, foin, reserve)
