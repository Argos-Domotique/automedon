"""Le site relit la liste d’achat telle que l’écrit mangeoire/chiffrage.py
(csv.DictWriter, « ; », guillemets autour des champs qui contiennent « ; »,
« " » ou un saut de ligne) : docs-site/src/components/lireCsv.mjs. Copié de thyra."""

import csv
import io
import json
import shutil
import subprocess
from pathlib import Path

import pytest

DEPOT = Path(__file__).resolve().parents[2]
LECTEUR = DEPOT / "docs-site" / "src" / "components" / "lireCsv.mjs"
PUBLIEE = DEPOT / "docs-site" / "static" / "mangeoire" / "pieces.csv"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node absent")


def _lire(texte: str) -> list[dict[str, str]]:
    script = (
        f"import {{lireCsv}} from {json.dumps(LECTEUR.as_uri())};"
        "let t='';process.stdin.on('data',d=>t+=d).on('end',()=>"
        "process.stdout.write(JSON.stringify(lireCsv(t))));"
    )
    sortie = subprocess.run(["node", "--input-type=module", "-e", script], input=texte,
                            capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(sortie.stdout)


def test_un_champ_entre_guillemets_garde_ses_points_virgules():
    assert _lire('a;b;c\n1;"x ; y";3\n') == [{"a": "1", "b": "x ; y", "c": "3"}]


def test_guillemets_doubles_et_saut_de_ligne_dans_un_champ():
    lignes = _lire('a;b\n"il dit ""oui""";"deux\nlignes"\n4;\n')
    assert lignes == [{"a": 'il dit "oui"', "b": "deux\nlignes"}, {"a": "4", "b": ""}]


def test_fins_de_ligne_windows():
    assert _lire("a;b\r\n1;2\r\n") == [{"a": "1", "b": "2"}]


def test_chaque_ligne_publiee_est_lue_dans_ses_colonnes():
    texte = PUBLIEE.read_text("utf-8")
    attendu = list(csv.DictReader(io.StringIO(texte), delimiter=";"))
    assert any(";" in l["article"] for l in attendu)
    assert _lire(texte) == attendu
