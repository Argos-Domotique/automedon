"""Les fichiers publiés avec le site, et la commande qui les régénère."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from comparer_livrables import comparer_dossiers
from mangeoire.livrables import ecrire_livrables

DEPOT = Path(__file__).resolve().parents[2]
COMMITES = DEPOT / "docs-site" / "static" / "mangeoire"
PLANS = [f"plan-{cle}.{suffixe}" for cle in (
    "1-ensemble", "2-structure", "3-cases", "4-bacs", "5-toit", "6-ferrures-du-toit", "7-chassis", "8-direction")
    for suffixe in ("pdf", "svg")]
LIVRABLES = ["catalogue.glb", "catalogue.json", "cotes.json", "mangeoire.glb", "pieces.csv", *PLANS]


def test_deux_generations_donnent_les_memes_octets(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    assert sorted(c.name for c in ecrire_livrables(a)) == LIVRABLES
    ecrire_livrables(b)
    for nom in LIVRABLES:
        assert (a / nom).read_bytes() == (b / nom).read_bytes()


def test_les_livrables_commites_correspondent_au_modele(tmp_path):
    """Le même contrôle que la CI."""
    ecrire_livrables(tmp_path)
    assert comparer_dossiers(COMMITES, tmp_path) == []


def _freecadcmd() -> str:
    """Celui qui lance ces tests, sinon celui du Python de FreeCAD."""
    if "freecadcmd" in os.path.basename(sys.executable).lower():
        return sys.executable
    return os.path.join(sys.base_prefix, "bin", "freecadcmd")


def _generer(tmp_path, avant: str, apres: str, nom="parametres.py") -> tuple[subprocess.CompletedProcess, Path]:
    """Lance generer.py dans une copie du dépôt, après avoir changé une ligne
    de ce fichier et rien d’autre."""
    ici = tmp_path / "modele"
    shutil.copytree(DEPOT / "modele", ici, ignore=shutil.ignore_patterns(".venv", "tests", "__pycache__"))
    fichier = ici / nom
    texte = fichier.read_text("utf-8")
    assert texte.count(avant) == 1
    fichier.write_text(texte.replace(avant, apres), "utf-8")
    fini = subprocess.run([_freecadcmd(), str(ici / "generer.py")], capture_output=True, text=True, timeout=120)
    return fini, tmp_path / "docs-site" / "static" / "mangeoire"


def test_changer_le_fichier_de_parametres_suffit_a_changer_la_vue_3d(tmp_path):
    fini, sortie = _generer(tmp_path, "cases_par_face: int = 6", "cases_par_face: int = 5")
    assert fini.returncode == 0, fini.stderr
    ecarts = comparer_dossiers(COMMITES, sortie)
    assert any(e.startswith("mangeoire.glb") for e in ecarts)


def test_des_parametres_incoherents_arretent_la_generation_sans_rien_ecrire(tmp_path):
    fini, sortie = _generer(tmp_path, "cases_par_face: int = 6", "cases_par_face: int = 7")
    assert fini.returncode == 2
    assert "7 cases de 150 mm" in fini.stderr and "Traceback" not in fini.stderr
    assert not sortie.exists()


def test_une_mangeoire_trop_lourde_arrete_la_generation_sans_rien_ecrire(tmp_path):
    fini, sortie = _generer(tmp_path, "reserve_energie: int = 10", "reserve_energie: int = 60")
    assert fini.returncode == 2
    assert "350 kg" in fini.stderr and "Traceback" not in fini.stderr
    assert not sortie.exists()


def test_une_piece_sans_ligne_d_achat_arrete_la_generation_sans_rien_ecrire(tmp_path):
    fini, sortie = _generer(tmp_path, 'Regle("Pneu"', 'Regle("Pneumatique"', "mangeoire/chiffrage.py")
    assert fini.returncode == 2
    assert "sans ligne d’achat : « Pneu »" in fini.stderr and "Traceback" not in fini.stderr
    assert not sortie.exists()


def test_une_piece_a_decouper_sans_plan_arrete_la_generation_sans_rien_ecrire(tmp_path):
    fini, sortie = _generer(tmp_path, '_barre(_S, "Poteau")', '_barre(_S, "Pilier")', "mangeoire/planches.py")
    assert fini.returncode == 2
    assert "plans : sans plan : Poteau" in fini.stderr and "Traceback" not in fini.stderr
    assert not sortie.exists()


def test_une_cote_sans_place_arrete_la_generation_sans_rien_ecrire(tmp_path):
    fini, sortie = _generer(tmp_path, "CORPS = 2.3", "CORPS = 60", "mangeoire/dessin.py")
    assert fini.returncode == 2
    assert fini.stderr.startswith("plans : ") and "Traceback" not in fini.stderr
    assert not sortie.exists()


def test_un_article_de_quincaillerie_sans_fiche_arrete_la_generation_sans_rien_ecrire(tmp_path):
    fini, sortie = _generer(tmp_path, '"GOUPILLE-BETA-2,5": ', '"GOUPILLE-BETA-9": ', "mangeoire/catalogue.py")
    assert fini.returncode == 2
    assert "sans fiche au catalogue : GOUPILLE-BETA-2,5" in fini.stderr and "Traceback" not in fini.stderr
    assert not sortie.exists()
