"""Écrit les livrables du modèle dans un dossier : la vue 3D (mangeoire.glb),
les cotes que le modèle publie, poids compris (cotes.json), et la liste d’achat
chiffrée (pieces.csv)."""

from __future__ import annotations

import json
from pathlib import Path

from mangeoire.chiffrage import chiffrer, csv_chiffrage
from mangeoire.cotes import cotes
from mangeoire.export import glb
from mangeoire.modele import construire
from mangeoire.poids import peser
from mangeoire.prix import table_versionnee
from parametres import MANGEOIRE, Parametres

NOM_GLB = "mangeoire.glb"
NOM_COTES = "cotes.json"
NOM_PIECES = "pieces.csv"


def ecrire_livrables(dossier: Path, parametres: Parametres = MANGEOIRE) -> list[Path]:
    """Une mangeoire trop lourde, ou une pièce sans ligne d’achat, est refusée
    avant d’écrire quoi que ce soit."""
    modele = construire(parametres)
    poids = peser(modele)
    poids.verifier()
    liste = csv_chiffrage(chiffrer(modele.pieces, table_versionnee()))
    publie = {**cotes(parametres), "poids_kg": poids.publie()}
    contenus = {
        NOM_GLB: glb(modele),
        NOM_COTES: (json.dumps(publie, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        NOM_PIECES: liste.encode("utf-8"),
    }
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, octets in contenus.items():
        (dossier / nom).write_bytes(octets)
    return [dossier / nom for nom in contenus]
