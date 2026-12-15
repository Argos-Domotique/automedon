"""La liste d’achat chiffrée de la mangeoire : pièces, quincaillerie, outillage
et ce qui reste à choisir, au prix de la table tenue à la main (prix.csv).
Adaptée de thyra (modele/porte/chiffrage.py).

- Les pièces identiques (groupe, désignation, section, matériau, longueur) font
  une ligne. REGLES dit quel article elles demandent et comment elles s’y
  débitent ; une pièce sans règle arrête la génération (`PieceSansLigne`).
- Ce qui se vend en barre ou en plaque s’achète entier : les pièces d’une même
  référence, toutes lignes confondues, y sont rangées par `debit`. La ligne qui
  en demande le plus porte l’achat, les autres disent avec laquelle elles sont
  achetées.
- La quincaillerie est comptée sur le modèle (REGLES_QUINCAILLERIE) puis
  arrondie à la boîte ; l’outillage a son sous-total, hors du total.
- Les places réservées donnent les lignes « à choisir » : ni article, ni prix,
  hors du total.
- Un article sans prix est signalé, jamais compté à zéro : le total se dit
  partiel.
"""

from __future__ import annotations

import csv
import datetime
import io
import math
import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace

from mangeoire.debit import barres_necessaires, plaques_necessaires
from mangeoire.piece import Piece
from mangeoire.prix import Article

PIECES, QUINCAILLERIE, OUTILLAGE, A_CHOISIR = CATEGORIES = (
    "Pièces", "Quincaillerie", "Outillage", "À choisir")
ACHATS = (PIECES, QUINCAILLERIE)  # ce que le total compte
SANS_PRIX = "sans prix"
CHUTES = 1.1  # sur ce qui se vend coupé à la longueur
# mm entre deux vis, le long des deux grands bords : les plans le disent aussi.
PAS_VIS_PANNEAUX = 150
PAS_VIS_PROFILES = 200

COLONNES = [
    "categorie", "groupe", "designation", "section", "materiau", "longueur_mm", "quantite",
    "besoin", "mesure", "quantite_achat", "unite_achat", "reference", "article",
    "prix_unitaire_eur", "montant_eur", "date_releve", "vendeur", "lien", "achete_avec", "signalement",
]


class PieceSansLigne(ValueError):
    """Une pièce du modèle n’a pas de ligne d’achat."""


class DebitImpossible(ValueError):
    """Une pièce ne tient pas dans l’article où elle doit être débitée."""


def _cotes(piece: Piece) -> list[tuple[float, float]]:
    """« Contreplaqué 10 mm, 1400 × 480 » : une pièce de 1400 × 480."""
    longueur, largeur = re.search(r"(\d+) × (\d+)$", piece.section).groups()
    return [(int(longueur), int(largeur))]


def _entiere(piece: Piece) -> list[float]:
    return [piece.longueur_mm]


# Une pièce pliée, à plat : ses côtés mesurés dehors, moins une épaisseur par pli.
# Un tour complet autour d’un axe de 4, en tôle de 2 : 19 mm.
FLANS: dict[str, Callable[[Piece], tuple[float, float]]] = {
    # Deux bouts et le bord du bas pliés à 8 mm, le haut roulé.
    "Tôle de volet": lambda p: (_cotes(p)[0][0] + 2 * 6, _cotes(p)[0][1] - 4 + 19 + 6),
    "Chapeau": lambda p: (_cotes(p)[0][0] + 2 * 5, _cotes(p)[0][1] + 2 * 5),
    "Protection de pignon": lambda p: (p.longueur_mm, 20 + 9 - 2),
    "Patte de charnière": lambda p: (p.longueur_mm + 19, 40),
    "Chape de béquille": lambda p: (p.longueur_mm, 12 + 2 * (15 - 2)),
    "Sabot de béquille": lambda p: (p.longueur_mm, 12 + 2 * (20 - 2)),
    "Gâche": lambda p: (p.longueur_mm, 9 + 6.5 - 2),
    "Chape de fusée": lambda p: (96 + 2 * (65 - 8), p.longueur_mm),
    "Chape de timon": lambda p: (50 + 2 * (58 - 5), p.longueur_mm),
}


def _flan(piece: Piece) -> list[tuple[float, float]]:
    return [FLANS[piece.designation](piece)]


@dataclass(frozen=True)
class Regle:
    """L’article que demande une pièce. `{longueur}` dans la référence : la
    pièce s’achète déjà coupée, une référence par longueur."""
    designation: str
    section: str  # expression régulière, sur toute la section
    reference: str
    mesure: str = "u"
    debit: Callable[[Piece], list] | None = None  # longueurs, ou rectangles dans une plaque
    pieces: int = 1  # articles par pièce, à la pièce
    avec: str = ""  # vendue avec la ligne de cette désignation

    def correspond(self, piece: Piece) -> bool:
        return piece.designation == self.designation and re.fullmatch(self.section, piece.section) is not None


def _barre(designation: str, section: str, reference: str, debit=_entiere) -> Regle:
    return Regle(designation, section, reference, "m", debit)


def _plaque(designation: str, section: str, reference: str, debit=_cotes) -> Regle:
    return Regle(designation, section, reference, "plaque", debit)


_U, _DIMS = r"U 50 × 40 × 2", r"\d+ × \d+"

REGLES: list[Regle] = [
    _barre("Longeron", "60 × 80", "DOUGLAS-60x80"),
    _barre("Traverse", "60 × 80", "DOUGLAS-60x80"),
    _barre("Poteau", "46 × 48", "DOUGLAS-50x50"),
    _barre("Lisse basse", "46 × 38", "DOUGLAS-50x50"),
    _barre("Montant de joue", "46 × 38", "DOUGLAS-50x50"),
    _barre("Lisse haute", "30 × 40", "DOUGLAS-35x55"),
    _barre("Montant", "30 × 40", "DOUGLAS-35x55"),
    _barre("Lisse de joue", "30 × 40", "DOUGLAS-35x55"),
    _barre("Montant de joue", "30 × 40", "DOUGLAS-35x55"),
    _barre("Égouttoir", "Coin de 20 × 25", "DOUGLAS-35x55"),
    _barre("Lambourde", "40 × 60", "DOUGLAS-40x60"),
    _barre("Raidisseur", "40 × 40", "DOUGLAS-45x45"),
    _barre("Tasseau du centre", "40 × 40", "DOUGLAS-45x45"),
    _barre("Bord du bac", "50 × 118", "DOUGLAS-55x165"),
    # Deux épaisseurs de 55 collées font les 90 mm du coin.
    _barre("Cale", "Coin de 112 × 90", "DOUGLAS-55x165", lambda p: [p.longueur_mm] * 2),

    _plaque("Peau extérieure", f"Contreplaqué 10 mm, {_DIMS}", "CP-10"),
    _plaque("Peau intérieure", f"Contreplaqué 10 mm, {_DIMS}", "CP-10"),
    _plaque("Peau extérieure de joue", f"Contreplaqué 10 mm, {_DIMS}", "CP-10"),
    _plaque("Peau intérieure de joue", f"Contreplaqué 10 mm, {_DIMS}", "CP-10"),
    # Le 20 mm ne se vend pas dans ce contreplaqué : deux épaisseurs de 10 collées.
    _plaque("Rive", f"Contreplaqué 20 mm, {_DIMS}", "CP-10", lambda p: _cotes(p) * 2),
    _plaque("Cloison", f"Contreplaqué 12 mm, {_DIMS}", "CP-12"),
    _plaque("Séparation", f"Contreplaqué 12 mm, {_DIMS}", "CP-12"),
    _plaque("Pignon", f"Contreplaqué 12 mm, {_DIMS}", "CP-12"),
    _plaque("Fond du bac", f"Contreplaqué 15 mm, {_DIMS}", "CP-15"),
    _plaque("Panneau du centre", f"Contreplaqué 15 mm, {_DIMS}", "CP-15"),
    _plaque("Tablette", f"Contreplaqué 15 mm, {_DIMS}", "CP-15"),
    _plaque("Panneau de volet", f"Contreplaqué 6 mm, {_DIMS}", "CP-6"),

    Regle("Protection de poteau", "U 50 × 50 × 2", "ALU-U-50x50x50-{longueur}"),
    Regle("Protection de paroi", _U, "ALU-U-40x50x40-{longueur}"),
    Regle("Protection du bord", _U, "ALU-U-40x50x40-{longueur}"),
    Regle("Protection de joue", _U, "ALU-U-40x50x40-{longueur}"),
    _plaque("Tôle de volet", f"Tôle 2 mm, {_DIMS}", "ALU-TOLE-2", _flan),
    _plaque("Chapeau", f"Tôle 2 mm, {_DIMS}", "ALU-TOLE-2", _flan),
    _plaque("Protection de pignon", "Cornière 20 × 9 × 2", "ALU-TOLE-2", _flan),
    _plaque("Chape de béquille", "U 12 × 15 × 2", "ALU-TOLE-2", _flan),
    _plaque("Sabot de béquille", "U 12 × 20 × 2", "ALU-TOLE-2", _flan),
    _barre("Béquille", "Plat 12 × 6", "ALU-PLAT-20x5"),
    _plaque("Patte de charnière", "Plat 40 × 2", "INOX-TOLE-2", _flan),
    _plaque("Gâche", "Cornière 9 × 6 × 2", "INOX-TOLE-2", _flan),
    _barre("Axe de volet", "Rond Ø 4", "INOX-ROND-4"),
    Regle("Axe de béquille", "Rond Ø 6", "AXE-6x15"),
    Regle("Goupille de béquille", "Rond Ø 6", "AXE-6x20"),
    Regle("Verrou", "Quart de tour Ø 20", "VERROU-CARRE-7"),

    _barre("Jambe", "Tube 50 × 50 × 3", "ACIER-TUBE-50x50x3"),
    _barre("Traverse de direction", "Tube 50 × 50 × 3", "ACIER-TUBE-50x50x3"),
    _barre("Contrevent", "Plat 25 × 5", "ACIER-PLAT-25x5"),
    _barre("Axe arrière", "Rond Ø 20", "ACIER-ROND-20"),
    Regle("Bague d’essieu", "Bague Ø 30, axe Ø 20", "BAGUE-20"),
    Regle("Arrêt de roue", "Bague Ø 30, axe Ø 20", "BAGUE-20"),
    Regle("Bague de fusée", "Bague Ø 30, axe Ø 20", "BAGUE-20", pieces=2),
    Regle("Pneu", r"Ø \d+ × \d+", "ROUE-400"),
    Regle("Jante", r"Ø \d+, axe Ø 20", "ROUE-400", avec="Pneu"),
    # Les chapes sont des plats à faire plier.
    _barre("Chape de fusée", "U 96 × 65 × 8", "ACIER-PLAT-50x8", lambda p: [_flan(p)[0][0]]),
    _barre("Chape de timon", "U 50 × 58 × 5", "ACIER-PLAT-50x5", lambda p: [_flan(p)[0][0]]),
    Regle("Fusée pivotante", "Axe Ø 20, pivot Ø 16", "FUSEE-20"),
    _barre("Levier de fusée", "Plat 30 × 8", "ACIER-PLAT-30x8"),
    _barre("Équerre", "Cornière 45 × 45 × 5", "ACIER-CORNIERE-45x45"),
    _barre("Butée de direction", "Rond Ø 16", "ACIER-ROND-16"),
    _barre("Platine de direction", "Tôle 6 mm", "ACIER-PLAT-150x6"),
    Regle("Pivot de direction", "Boulon Ø 16", "BOULON-M16x80"),
    _barre("Palonnier", "Plat 50 × 8", "ACIER-PLAT-50x8"),
    Regle("Axe de barre", "Rond Ø 10", "AXE-10x30"),
    _barre("Barre de direction", "Plat 20 × 8", "ACIER-PLAT-20x8"),
    _barre("Tige de cales", "Tige filetée M10", "TIGE-M10"),
    _barre("Timon", "Tube 40 × 40 × 3", "ALU-TUBE-40x40x3"),
    _barre("Poignée de timon", "Tube Ø 30 × 2", "ALU-TUBE-30x2"),
    Regle("Broche de timon", "Broche à clip Ø 12", "AXE-12x75"),
]

# Les places réservées, et ce qui reste à y choisir.
RESTE_A_CHOISIR = {
    "Place de la trappe": "La trappe de chaque case",
    "Place du panneau solaire": "Le panneau solaire",
    "Place de la batterie": "La batterie",
    "Place du boîtier": "Le boîtier et son électronique",
}
# Sans place dans le modèle : dits quand même, pour que la liste n’en cache aucun.
SANS_PLACE = (("Moteurs des trappes", "Les moteurs, avec le mécanisme des trappes"),)
PAS_UN_ACHAT = ("Lesque",)

Compte = Callable[[list[Piece]], float]


def _par_piece(**combien: int) -> Compte:
    """`_par_piece(Cloison=4)` : 4 par cloison. « _ » vaut une espace."""
    par = {nom.replace("_", " "): k for nom, k in combien.items()}
    return lambda pieces: sum(par.get(p.designation, 0) for p in pieces)


def _bords(pas: int, *designations: str) -> Compte:
    """Une tous les `pas` mm sur les deux grands bords de chaque pièce."""
    return lambda pieces: sum(2 * math.ceil(p.longueur_mm / pas) for p in pieces if p.designation in designations)


def _tour(*designations: str) -> Compte:
    """Le tour des pièces, en mètres."""
    return lambda pieces: sum(2 * sum(_cotes(p)[0]) for p in pieces if p.designation in designations) / 1000


def _somme(*comptes: Compte) -> Compte:
    return lambda pieces: sum(compte(pieces) for compte in comptes)


def _un(pieces: list[Piece]) -> float:
    return 1


# Un des deux boulons d’une chape de fusée serre aussi l’équerre.
_BOULONS_LONGS = _par_piece(Jambe=2)
_BOULONS = _par_piece(**{"Contrevent": 1, "Chape_de_fusée": 2, "Équerre": 1, "Platine_de_direction": 4})
_VIS_M10 = _par_piece(**{"Chape_de_timon": 2, "Levier_de_fusée": 2})
_BOUTS_DE_TIGE = _par_piece(Tige_de_cales=2)
_TOUS_LES_BOULONS = _somme(_BOULONS_LONGS, _BOULONS, _VIS_M10)


@dataclass(frozen=True)
class RegleQuincaillerie:
    usage: str
    reference: str
    compte: Compte


Q = RegleQuincaillerie
REGLES_QUINCAILLERIE: list[RegleQuincaillerie] = [
    Q("Châssis, poteaux et pieds des contrevents", "VIS-6x100", _par_piece(Traverse=4, Poteau=2, Contrevent=1)),
    Q("Ossature des parois, des joues, des bacs et du centre", "VIS-5x80", _par_piece(
        Montant=2, Lisse_basse=4, Lisse_haute=2, Montant_de_joue=2, Lisse_de_joue=2, Lambourde=3,
        Raidisseur=2, Bord_du_bac=4, Tasseau_du_centre=3)),
    Q("Contreplaqués sur l’ossature", "VIS-4x40", _somme(
        _bords(PAS_VIS_PANNEAUX, "Peau extérieure", "Peau intérieure", "Peau extérieure de joue", "Peau intérieure de joue",
               "Fond du bac", "Panneau du centre", "Séparation"),
        _par_piece(Tablette=4))),
    Q("Cloisons, pignons, rives et protections en aluminium", "VIS-4x30", _somme(
        _bords(PAS_VIS_PROFILES, "Protection de poteau", "Protection de paroi", "Protection du bord", "Protection de joue"),
        _par_piece(Cloison=4, Pignon=4, Rive=4, Égouttoir=4, Gâche=1, Sabot_de_béquille=2, Protection_de_pignon=2))),
    Q("Charnières et chapes de béquille sur les volets", "RIVET-4,8x10",
      _par_piece(Patte_de_charnière=2, Chape_de_béquille=2)),
    Q("Tôle collée sur le panneau de chaque volet", "MASTIC-COLLE", _tour("Tôle de volet")),
    Q("Clé des verrous du toit", "CLE-CARRE-7", _un),
    Q("Jambes sur les traverses", "BOULON-M10x140", _BOULONS_LONGS),
    Q("Contrevents, chapes de fusée, équerres et platine", "BOULON-M10x80", _BOULONS),
    Q("Chape du timon et leviers de fusée", "VIS-M10x30", _VIS_M10),
    Q("Boulons du train roulant", "ECROU-FREIN-M10", _TOUS_LES_BOULONS),
    Q("Boulons du train roulant et tiges des cales", "RONDELLE-M10",
      lambda pieces: 2 * _TOUS_LES_BOULONS(pieces) + _BOUTS_DE_TIGE(pieces)),
    Q("Serrage des cales", "ECROU-OREILLES-M10", _BOUTS_DE_TIGE),
    Q("Pivot de direction", "ECROU-FREIN-M16", _par_piece(Pivot_de_direction=1)),
    Q("Pivot de direction", "RONDELLE-M16", _par_piece(Pivot_de_direction=2)),
    Q("Axes des béquilles, de la direction et du timon", "GOUPILLE-BETA-2,5", _par_piece(
        Axe_de_béquille=1, Goupille_de_béquille=1, Axe_de_barre=1, Broche_de_timon=1)),
    Q("Protéger de la rouille l’acier brut, coupé et percé", "AEROSOL-GALVA", _un),
    Q("Protéger le bois et les chants du contreplaqué", "HUILE-DE-LIN", _un),
]

REGLES_OUTILS: list[tuple[str, str]] = [
    ("Couper les bois et les panneaux, refendre à la cote", "SCIE-CIRCULAIRE"),
    ("Couper l’acier, l’aluminium et l’inox", "SCIE-METAUX"),
    ("Percer et visser", "PERCEUSE-VISSEUSE"),
    ("Percer le métal et le bois", "FORETS"),
    ("Percer les trous des verrous et des roues", "FORETS-ETAGES"),
    ("Visser les vis Torx", "EMBOUTS"),
    ("Serrer les boulons", "CLES-MIXTES"),
    ("Ébavurer les coupes et les trous", "EBAVUREUR"),
    ("Poser les rivets", "PINCE-RIVETS"),
    ("Poser le mastic-colle", "PISTOLET-MASTIC"),
    ("Arrondir les bords du bois", "PONCAGE"),
    ("Mesurer", "METRE-RUBAN"),
    ("Tracer d’équerre", "EQUERRE"),
    ("Pointer les trous avant de percer", "POINTEAU"),
    ("Tenir les pièces pendant le vissage et le collage", "SERRE-JOINTS"),
    ("Vérifier l’aplomb et le niveau", "NIVEAU"),
]


@dataclass(frozen=True)
class Ligne:
    categorie: str
    designation: str  # la pièce, ou l’usage
    article: Article | None = None
    reference: str = ""
    texte: str = ""  # ce que dit la colonne « article » quand il n’y en a pas
    groupe: str = ""
    section: str = ""
    materiau: str = ""
    longueur_mm: int | None = None
    quantite: int | None = None  # pièces du modèle
    besoin: float | None = None
    mesure: str = ""
    quantite_achat: float | None = None
    achete_avec: str = ""  # désignation de la ligne qui porte l’achat

    @property
    def sans_prix(self) -> bool:
        return self.categorie != A_CHOISIR and (self.article is None or self.article.prix_unitaire is None)

    @property
    def montant(self) -> float | None:
        """None : sans prix, à choisir, ou acheté avec une autre ligne."""
        if self.achete_avec or self.categorie == A_CHOISIR or self.sans_prix:
            return None
        return round(self.quantite_achat * self.article.prix_unitaire, 2)

    @property
    def signalement(self) -> str:
        if self.categorie == A_CHOISIR:
            return "à choisir"
        return SANS_PRIX if self.sans_prix else ""


@dataclass(frozen=True)
class Chiffrage:
    lignes: tuple[Ligne, ...]

    def _de(self, *categories: str) -> list[Ligne]:
        return [l for l in self.lignes if l.categorie in categories]

    def montant(self, *categories: str) -> float:
        return round(sum(l.montant or 0 for l in self._de(*categories)), 2)

    def sans_prix(self, *categories: str) -> list[Ligne]:
        return [l for l in self._de(*categories) if l.sans_prix]

    def date_releve(self, *categories: str) -> datetime.date | None:
        """Le relevé le plus ancien des prix comptés."""
        return min((l.article.date_releve for l in self._de(*categories) if l.montant is not None), default=None)

    @property
    def total(self) -> float:
        return self.montant(*ACHATS)


def _regle(piece: Piece, regles: list[Regle]) -> Regle | None:
    return next((r for r in regles if r.correspond(piece)), None)


def a_faconner(piece: Piece) -> bool:
    """Vrai pour une pièce à découper ou à percer, faux pour ce qui s’achète
    fini ou n’est pas à acheter."""
    regle = _regle(piece, REGLES)
    return regle is not None and (regle.debit is not None or "{longueur}" in regle.reference)


def _ligne_piece(piece: Piece, quantite: int, regle: Regle, prix: dict[str, Article]) -> tuple[Ligne, list]:
    """La ligne, sans son achat, et ce qu’elle demande à débiter."""
    reference = regle.reference.format(longueur=piece.longueur_mm)
    article = prix.get(reference)
    if article and article.mesure != regle.mesure:
        raise DebitImpossible(f"{reference} se compte en « {article.mesure} », et « {regle.mesure} » est attendu")
    morceaux = regle.debit(piece) * quantite if regle.debit else []
    besoin = {"u": quantite * regle.pieces, "m": sum(morceaux) / 1000 if regle.mesure == "m" else 0,
              "plaque": len(morceaux)}[regle.mesure]
    return Ligne(PIECES, piece.designation, article, reference, reference if article is None else "",
                 piece.groupe, piece.section, piece.materiau, piece.longueur_mm, quantite, besoin,
                 "morceaux" if regle.mesure == "plaque" else regle.mesure, achete_avec=regle.avec), morceaux


def _coupe_a_la_longueur(article: Article) -> bool:
    return article.mesure == "m" and article.unite_achat == "m"


def _achat(article: Article, besoin: float) -> int:
    return math.ceil(round(besoin / article.contenu, 6))


def _poids(ligne: Ligne, morceaux: list) -> float:
    """Ce qu’une ligne demande de son article : surface, longueur ou nombre."""
    return sum(a * b for a, b in morceaux) if ligne.mesure == "morceaux" else ligne.besoin


def _acheter(article: Article, lignes: list[tuple[Ligne, list]]) -> list[float]:
    """Ce que chaque ligne de cet article achète : la première porte l’achat de
    ce qui se partage, les autres en ont 0."""
    if _coupe_a_la_longueur(article):
        return [math.ceil(round(ligne.besoin * CHUTES * 100, 6)) / 100 for ligne, _ in lignes]
    if article.mesure == "u":
        quantite = _achat(article, sum(ligne.besoin for ligne, _ in lignes))
    else:
        morceaux = [m for _, demande in lignes for m in demande]
        try:
            if article.mesure == "m":
                quantite = barres_necessaires(morceaux, article.contenu * 1000)
            else:
                quantite = plaques_necessaires(morceaux, article.plaque_mm)
        except ValueError as erreur:
            raise DebitImpossible(f"{article.reference} : {erreur}") from None
    return [quantite] + [0] * (len(lignes) - 1)


def _pieces(pieces: list[Piece], prix: dict[str, Article], regles: list[Regle]) -> list[Ligne]:
    quantites = Counter((p.groupe, p.designation, p.section, p.materiau, p.longueur_mm) for p in pieces)
    exemples = {(p.groupe, p.designation, p.section, p.materiau, p.longueur_mm): p for p in pieces}
    orphelines = [p for p in exemples.values() if _regle(p, regles) is None]
    if orphelines:
        noms = ", ".join(f"« {p.designation} » ({p.section})" for p in orphelines)
        raise PieceSansLigne(f"sans ligne d’achat : {noms}. Ajouter leur règle dans mangeoire/chiffrage.py")
    lignes = [_ligne_piece(p, quantites[cle], _regle(p, regles), prix) for cle, p in exemples.items()]

    resultat = [ligne for ligne, _ in lignes]
    par_reference: dict[str, list[int]] = {}
    for i, (ligne, _) in enumerate(lignes):
        if ligne.article is not None and not ligne.achete_avec:
            par_reference.setdefault(ligne.reference, []).append(i)
    for indices in par_reference.values():
        indices.sort(key=lambda i: -_poids(*lignes[i]))
        achats = _acheter(lignes[indices[0]][0].article, [lignes[i] for i in indices])
        for i, achat in zip(indices, achats):
            avec = "" if achat else lignes[indices[0]][0].designation
            resultat[i] = replace(lignes[i][0], quantite_achat=achat or None, achete_avec=avec)
    return resultat


def _a_choisir(places: list[Piece]) -> list[Ligne]:
    quantites = Counter(p.designation for p in places)
    exemples = {p.designation: p for p in places}
    lignes = [Ligne(A_CHOISIR, nom, texte=RESTE_A_CHOISIR[nom], groupe=p.groupe, section=p.section,
                    materiau=p.materiau, longueur_mm=p.longueur_mm, quantite=quantites[nom])
              for nom, p in exemples.items()]
    return lignes + [Ligne(A_CHOISIR, nom, texte=texte) for nom, texte in SANS_PLACE]


def _article_compte(categorie: str, usage: str, reference: str, besoin: float, prix: dict[str, Article]) -> Ligne:
    article = prix.get(reference)
    return Ligne(categorie, usage, article, reference, reference if article is None else "", besoin=besoin,
                 mesure=article.mesure if article else "u",
                 quantite_achat=_achat(article, besoin) if article else None)


def chiffrer(pieces: Iterable[Piece], prix: dict[str, Article], regles: list[Regle] = REGLES,
             quincaillerie: list[RegleQuincaillerie] = REGLES_QUINCAILLERIE,
             outils: list[tuple[str, str]] = REGLES_OUTILS) -> Chiffrage:
    """Refuse une pièce sans ligne (`PieceSansLigne`)."""
    pieces = list(pieces)
    places = [p for p in pieces if p.designation in RESTE_A_CHOISIR]
    a_construire = [p for p in pieces if p.designation not in RESTE_A_CHOISIR and p.designation not in PAS_UN_ACHAT]
    comptes = [(q, q.compte(a_construire)) for q in quincaillerie]
    return Chiffrage((
        *_pieces(a_construire, prix, regles),
        *(_article_compte(QUINCAILLERIE, q.usage, q.reference, besoin, prix) for q, besoin in comptes if besoin),
        *(_article_compte(OUTILLAGE, usage, reference, 1, prix) for usage, reference in outils),
        *_a_choisir(places),
    ))


def _nombre(x: float | None) -> str:
    if x is None:
        return ""
    return f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _euros(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def unite_accordee(unite: str, quantite: float) -> str:
    """« 3 plaques de 2500 × 1220 mm » : le premier mot prend la marque du pluriel."""
    nom, espace, suite = unite.partition(" ")
    if quantite < 2 or nom == "m" or nom.endswith(("s", "x")):
        return unite
    return nom + ("x" if nom.endswith("au") else "s") + espace + suite


def _rangee(l: Ligne) -> dict[str, str]:
    a = l.article
    montant = SANS_PRIX if l.sans_prix and not l.achete_avec else "" if l.montant is None else _euros(l.montant)
    return {
        "categorie": l.categorie, "groupe": l.groupe, "designation": l.designation, "section": l.section,
        "materiau": l.materiau, "longueur_mm": _nombre(l.longueur_mm), "quantite": _nombre(l.quantite),
        "besoin": _nombre(l.besoin), "mesure": l.mesure, "quantite_achat": _nombre(l.quantite_achat),
        "unite_achat": unite_accordee(a.unite_achat, l.quantite_achat) if a and l.quantite_achat else "",
        "reference": l.reference, "article": a.article if a else l.texte,
        "prix_unitaire_eur": _euros(a.prix_unitaire) if a and a.prix_unitaire else "",
        "montant_eur": montant,
        "date_releve": a.date_releve.isoformat() if a and a.date_releve else "",
        "vendeur": a.vendeur if a else "", "lien": a.lien if a else "",
        "achete_avec": l.achete_avec, "signalement": l.signalement,
    }


def csv_chiffrage(chiffrage: Chiffrage) -> str:
    """La liste, puis un sous-total par catégorie chiffrée et le total des achats."""
    def somme(categorie: str, designation: str, *categories: str) -> dict[str, str]:
        partiel = bool(chiffrage.sans_prix(*categories))
        date = chiffrage.date_releve(*categories)
        return {"categorie": categorie, "designation": designation,
                "montant_eur": _euros(chiffrage.montant(*categories)),
                "date_releve": date.isoformat() if date else "", "signalement": "partiel" if partiel else ""}

    texte = io.StringIO()
    auteur = csv.DictWriter(texte, COLONNES, restval="", delimiter=";", lineterminator="\n")
    auteur.writeheader()
    auteur.writerows(_rangee(l) for l in chiffrage.lignes)
    auteur.writerows(somme("Sous-total", c, c) for c in (PIECES, QUINCAILLERIE, OUTILLAGE))
    auteur.writerow(somme("Total", "Pièces et quincaillerie", *ACHATS))
    return texte.getvalue()
