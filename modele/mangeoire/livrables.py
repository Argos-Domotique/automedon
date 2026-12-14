"""Écrit les livrables du modèle dans un dossier : la vue 3D (mangeoire.glb)
et les cotes que le modèle publie, poids compris (cotes.json)."""

from __future__ import annotations

import json
from pathlib import Path

from mangeoire.cotes import cotes
from mangeoire.export import glb
from mangeoire.modele import construire
from mangeoire.poids import peser
from parametres import MANGEOIRE, Parametres

NOM_GLB = "mangeoire.glb"
NOM_COTES = "cotes.json"


def ecrire_livrables(dossier: Path, parametres: Parametres = MANGEOIRE) -> list[Path]:
    """Une mangeoire trop lourde est refusée avant d’écrire quoi que ce soit."""
    modele = construire(parametres)
    poids = peser(modele)
    poids.verifier()
    publie = {**cotes(parametres), "poids_kg": poids.publie()}
    contenus = {
        NOM_GLB: glb(modele),
        NOM_COTES: (json.dumps(publie, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    }
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, octets in contenus.items():
        (dossier / nom).write_bytes(octets)
    return [dossier / nom for nom in contenus]
