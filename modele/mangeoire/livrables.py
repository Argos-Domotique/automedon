"""Écrit les livrables du modèle dans un dossier : la vue 3D (mangeoire.glb)
et les cotes que le modèle publie (cotes.json)."""

from __future__ import annotations

import json
from pathlib import Path

from mangeoire.cotes import cotes
from mangeoire.export import glb
from mangeoire.modele import construire
from parametres import MANGEOIRE, Parametres

NOM_GLB = "mangeoire.glb"
NOM_COTES = "cotes.json"


def ecrire_livrables(dossier: Path, parametres: Parametres = MANGEOIRE) -> list[Path]:
    contenus = {
        NOM_GLB: glb(construire(parametres)),
        NOM_COTES: (json.dumps(cotes(parametres), ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    }
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, octets in contenus.items():
        (dossier / nom).write_bytes(octets)
    return [dossier / nom for nom in contenus]
