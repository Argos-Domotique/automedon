"""La table de prix, tenue à la main et versionnée (modele/prix.csv). Copiée de
thyra (modele/porte/prix.py), avec le format des plaques et les articles sans prix.

Une ligne par article : sa référence, ce qu’on achète, comment le besoin se
mesure (u : à la pièce, m : au mètre, plaque : à découper dans une plaque), ce
que contient une unité d’achat (100 vis par boîte, 3 m par barre, 2500x1220 mm
par plaque), le prix TTC d’une unité d’achat, la date du relevé, le vendeur et
le lien vers l’article. Aucun prix n’est récupéré automatiquement : on relève,
on corrige la ligne, sa date et son lien, on régénère.

Un article introuvable se garde avec son prix, sa date, son vendeur et son lien
vides : le chiffrage le signale. Jamais de prix sans lien ni date.
"""

from __future__ import annotations

import csv
import datetime
import io
import re
from dataclasses import dataclass
from pathlib import Path

PRIX = Path(__file__).resolve().parents[1] / "prix.csv"

COLONNES = [
    "reference", "article", "mesure", "contenu", "unite_achat",
    "prix_unitaire_eur", "date_releve", "vendeur", "lien",
]
MESURES = ("u", "m", "plaque")


class TablePrixInvalide(ValueError):
    """Une ligne de la table de prix ne peut pas être lue."""


@dataclass(frozen=True)
class Article:
    reference: str
    article: str
    mesure: str  # u, m ou plaque : comment le besoin se compte
    contenu: float  # pièces ou mètres par unité d’achat ; 1 pour une plaque
    plaque_mm: tuple[int, int] | None  # longueur et largeur d’une plaque
    unite_achat: str  # ex. « boîte de 100 », « m »
    prix_unitaire: float | None = None  # euros TTC par unité d’achat ; None : sans prix
    date_releve: datetime.date | None = None
    vendeur: str = ""
    lien: str = ""


def _nombre(texte: str) -> float:
    """0 si ce n’est pas un nombre : l’appelant refuse ce qui n’est pas > 0."""
    try:
        return float(texte.strip().replace(",", "."))
    except ValueError:
        return 0


def _article(n: int, ligne: dict[str, str]) -> Article:
    ligne = {c: (ligne[c] or "").strip() for c in COLONNES}
    ref = ligne["reference"]

    def refus(quoi: str) -> TablePrixInvalide:
        return TablePrixInvalide(f"prix.csv, ligne {n} ({ref or 'sans référence'}) : {quoi}")

    for colonne in ("reference", "article", "unite_achat"):
        if not ligne[colonne]:
            raise refus(f"colonne « {colonne} » vide")
    mesure, contenu, plaque = ligne["mesure"], 1.0, None
    if mesure not in MESURES:
        raise refus(f"mesure « {mesure} » inconnue ({', '.join(MESURES)})")
    if mesure == "plaque":
        format_ = re.fullmatch(r"([1-9]\d*)x([1-9]\d*)", ligne["contenu"])
        if not format_:
            raise refus(f"contenu « {ligne['contenu']} » invalide (une plaque s’écrit 2500x1220)")
        plaque = (int(format_[1]), int(format_[2]))
    else:
        contenu = _nombre(ligne["contenu"])
        if not contenu > 0:
            raise refus(f"contenu « {ligne['contenu']} » invalide (> 0)")

    prix = date = None
    releve = ("prix_unitaire_eur", "date_releve", "vendeur", "lien")
    if any(ligne[c] for c in releve):  # tout, ou rien
        prix = _nombre(ligne["prix_unitaire_eur"])
        if not prix > 0:
            raise refus(f"prix « {ligne['prix_unitaire_eur']} » invalide (euros, > 0)")
        try:
            date = datetime.date.fromisoformat(ligne["date_releve"])
        except ValueError:
            raise refus(f"date « {ligne['date_releve']} » invalide (AAAA-MM-JJ)") from None
        if not ligne["vendeur"]:
            raise refus("vendeur vide")
        if not re.fullmatch(r"https://\S+", ligne["lien"]):
            raise refus(f"lien « {ligne['lien']} » invalide (https://…, sans espace)")
    return Article(ref, ligne["article"], mesure, contenu, plaque, ligne["unite_achat"],
                   prix, date, ligne["vendeur"], ligne["lien"])


def lire_prix(texte: str) -> dict[str, Article]:
    """La table de prix, par référence. Refuse une ligne invalide ou une
    référence en double, en disant laquelle."""
    lecteur = csv.DictReader(io.StringIO(texte), delimiter=";")
    if lecteur.fieldnames != COLONNES:
        raise TablePrixInvalide(
            f"prix.csv : colonnes attendues {';'.join(COLONNES)}, "
            f"lues {';'.join(lecteur.fieldnames or [])}")
    table: dict[str, Article] = {}
    for n, ligne in enumerate(lecteur, start=2):
        if None in ligne:
            raise TablePrixInvalide(f"prix.csv, ligne {n} : trop de colonnes")
        article = _article(n, ligne)
        if article.reference in table:
            raise TablePrixInvalide(f"prix.csv, ligne {n} : référence {article.reference} en double")
        table[article.reference] = article
    return table


def table_versionnee() -> dict[str, Article]:
    return lire_prix(PRIX.read_text("utf-8"))
