"""Les cotes que le modèle publie (cotes.json, et la scène de la vue 3D)."""

from __future__ import annotations

import math

from mangeoire.commun import FACES
from parametres import Parametres


def cotes(p: Parametres) -> dict:
    """Le jeu est celui qui reste autour de la lesque, cloison déduite, les
    deux côtés réunis."""
    lesque = p.lesque
    energie = {"longueur": p.energie_longueur, "largeur": p.energie_largeur, "hauteur": p.energie_hauteur}
    return {
        "cote_mm": p.cote,
        "centre_mm": p.centre,
        "bord_recharge_mm": p.bord_recharge,
        "cases": p.cases_par_face * len(FACES),
        "cases_par_face": p.cases_par_face,
        "pas_case_mm": p.pas_reel,
        "cloison_mm": p.cloison,
        "case_mm": {"longueur": p.longueur_case, "hauteur": p.hauteur_case, "largeur": p.largeur_case},
        "lesque_mm": {"longueur": lesque.longueur, "hauteur": lesque.hauteur, "epaisseur": lesque.epaisseur},
        "lesque_a_mesurer": lesque.a_mesurer,
        "jeu_mm": {
            "epaisseur": p.largeur_case - lesque.epaisseur,
            "longueur": p.longueur_case - lesque.longueur,
            "hauteur": p.hauteur_case - lesque.hauteur,
        },
        "place_trappe_mm": p.place_trappe,
        "bac_mm": {
            "bord": p.bord_bac,
            "ouverture_tete": p.ouverture_tete,
            "fond_avant": p.fond_avant,
            "fond_arriere": p.fond_arriere,
            "pente_degres": round(math.degrees(math.atan(p.pente_fond))),
        },
        "toit_mm": {
            "sommet": p.sommet,
            "ouvert": round(p.sommet_ouvert),
            "pente_degres": round(math.degrees(p.angle_volet)),
        },
        "roues": {
            "diametre_mm": p.diametre_roue,
            "largeur_mm": p.largeur_roue,
            "braquage_degres": p.braquage,
        },
        "places_energie_mm": {
            "panneau": {"longueur": p.cote_panneau, "largeur": p.cote_panneau, "hauteur": p.place_panneau},
            "batterie": energie,
            "boitier": energie,
        },
    }
