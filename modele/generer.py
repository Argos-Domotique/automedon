"""Régénère les livrables du modèle depuis parametres.py.

    freecadcmd modele/generer.py

Écrit dans docs-site/static/mangeoire/ (publié avec la documentation) la vue 3D
glTF binaire (mangeoire.glb) et les cotes du modèle (cotes.json). Ces fichiers
sont commités ; la CI relance ce script et échoue s’ils ne correspondent plus
au modèle.

freecadcmd importe ce fichier comme un module (pas en __main__) et rend 0 même
sur une exception : on sort donc explicitement avec un code d’erreur.
"""

import os
import sys
import traceback
from pathlib import Path

ICI = Path(__file__).resolve().parent
SORTIE = ICI.parent / "docs-site" / "static" / "mangeoire"

sys.path.insert(0, str(ICI))


def main() -> int:
    try:
        import parametres  # des cotes incohérentes sont refusées dès l’import
    except ValueError as erreur:
        sys.stderr.write(f"parametres.py : {erreur}\n")
        return 2
    from mangeoire.livrables import ecrire_livrables

    try:
        chemins = ecrire_livrables(SORTIE)
    except parametres.ParametresIncoherents as erreur:  # trop lourde
        sys.stderr.write(f"parametres.py : {erreur}\n")
        return 2
    for chemin in chemins:
        sys.stderr.write(f"écrit {chemin.relative_to(ICI.parent)}\n")
    return 0


try:
    code = main()
except Exception:
    traceback.print_exc()
    code = 1
sys.stderr.flush()
sys.stdout.flush()
os._exit(code)
