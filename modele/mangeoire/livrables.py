"""Écrit les livrables du modèle dans un dossier : la vue 3D (mangeoire.glb),
les cotes que le modèle publie, poids compris (cotes.json), la liste d’achat
chiffrée (pieces.csv), le catalogue de sa quincaillerie (catalogue.json pour
les fiches, catalogue.glb pour les modèles 3D) et les plans A3 (plan-<clé>.pdf,
avec leur aperçu plan-<clé>.svg)."""

from __future__ import annotations

import json
from pathlib import Path

from mangeoire import catalogue
from mangeoire.chiffrage import chiffrer, csv_chiffrage
from mangeoire.cotes import cotes
from mangeoire.export import glb
from mangeoire.modele import construire
from mangeoire.planches import planches
from mangeoire.poids import peser
from mangeoire.prix import table_versionnee
from parametres import MANGEOIRE, Parametres

NOM_GLB = "mangeoire.glb"
NOM_COTES = "cotes.json"
NOM_PIECES = "pieces.csv"
NOM_CATALOGUE = "catalogue.json"
NOM_CATALOGUE_GLB = "catalogue.glb"


def ecrire_livrables(dossier: Path, parametres: Parametres = MANGEOIRE) -> list[Path]:
    """Une mangeoire trop lourde, une pièce sans ligne d’achat ou sans plan, une
    planche illisible ou un article de quincaillerie sans fiche sont refusés
    avant d’écrire quoi que ce soit."""
    modele = construire(parametres)
    poids = peser(modele)
    poids.verifier()
    chiffrage = chiffrer(modele.pieces, table_versionnee())
    fiches = catalogue.fiches(chiffrage)
    publie = {**cotes(parametres), "poids_kg": poids.publie()}
    contenus = {
        NOM_GLB: glb(modele),
        NOM_COTES: (json.dumps(publie, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        NOM_PIECES: csv_chiffrage(chiffrage).encode("utf-8"),
        NOM_CATALOGUE: catalogue.json_catalogue(fiches).encode("utf-8"),
        NOM_CATALOGUE_GLB: catalogue.glb(fiches),
    }
    for cle, planche in planches(modele).items():
        contenus[f"plan-{cle}.pdf"] = planche.octets()
        contenus[f"plan-{cle}.svg"] = planche.svg().encode("utf-8")
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, octets in contenus.items():
        (dossier / nom).write_bytes(octets)
    return [dossier / nom for nom in contenus]
