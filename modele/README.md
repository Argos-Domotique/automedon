# Modèle FreeCAD

Le modèle paramétrique de la mangeoire, en Python, piloté par FreeCAD, sur l’architecture de [thyra](https://github.com/Argos-Domotique/thyra).

| Fichier | Rôle |
| --- | --- |
| `parametres.py` | **Le seul fichier de paramètres** : la lesque (à mesurer), le côté, les cases par face, les hauteurs, le bac, le toit, les places de l’énergie, les épaisseurs de bois et de métal, les roues, les densités et le poids à ne pas dépasser. Des cotes qui ne tiennent pas ensemble sont refusées, avec ce qu’il faut corriger. |
| `generer.py` | Script `freecadcmd` : régénère les livrables. |
| `mangeoire/modele.py` | Construit la mangeoire : châssis, parois, bacs, centre fixe, cases en moulinet, places réservées aux trappes et lesques. |
| `mangeoire/toit.py` | Le toit : volets, charnières, béquilles, verrous, pignons et chapeau ; et les places du panneau, de la batterie et du boîtier. |
| `mangeoire/roues.py` | Le train roulant : jambes, essieux, direction et ses butées, roues, timon et cales. |
| `mangeoire/poids.py` | Le poids à vide et chargé, et la marge des roues ; une mangeoire trop lourde, ou trop lourde pour ses roues, est refusée à la génération. |
| `mangeoire/commun.py` | Ce que ces modules partagent : groupes, matériaux, repère d’une face. |
| `mangeoire/cotes.py` | Les cotes que le modèle publie, dont le jeu réel autour de la lesque. |
| `mangeoire/piece.py` | Une pièce : forme FreeCAD (pavé ou profilé) et débit ; `Collecte` les range par groupe et les nomme. Une pièce qui suit un volet porte son mouvement, de fermé à ouvert. |
| `mangeoire/export.py` | La vue 3D glTF binaire, déterministe ; un rendu par matériau (`MATERIAUX`), une animation par volet. |
| `mangeoire/livrables.py` | Écrit `mangeoire.glb` et `cotes.json`. |
| `comparer_livrables.py` | Compare les livrables commités à une régénération : les `.glb` par ce qu’ils disent du modèle, à 2 mm près, le reste octet pour octet. |

`pas_case` est un minimum : si la rangée a plus de place que n’en demandent ses cases, elles se la partagent. Passer de 6 à 5 cases les élargit donc de 150 à 180 mm.

Le fond du bac, la lesque et la trappe se tiennent : `fond_arriere` + la hauteur de la lesque ne dépasse pas le bas de la place réservée à la trappe. Avec les cotes de départ il n’y a **aucune marge** (770 + 360 = 1130 mm) : une lesque mesurée plus haute demandera de baisser `fond_arriere` ou de monter `bord_recharge`.

Un volet ouvert se tient debout à l’aplomb d’une cloison, la seule bande qui ne couvre aucune case : `epaisseur_volet` (8 mm) + deux jeux (1 mm) + l’appui du volet voisin (2 mm) = `cloison` (12 mm), **sans marge**. Un volet plus épais demandera une cloison plus épaisse, donc moins de jeu autour des lesques.

Les pièces de la direction portent leur mouvement elles aussi, d’une butée à l’autre, sans être animées dans la vue 3D.

Le poids suppose un contreplaqué okoumé et peuplier à 450 kg/m³ : c’est lui, plus que les roues, qui décide des 350 kg. Un panneau plus lourd se déclare dans `densite_contreplaque`.

Les lesques et les groupes « Places des trappes » et « Places de l’énergie » (matériau « Place réservée ») ne sont pas des pièces à construire : rien à acheter.

## Régénérer

FreeCAD 26.3 (même version que la CI) :

```bash
freecadcmd modele/generer.py
```

Sous macOS : `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd modele/generer.py`.

Les livrables vont dans `docs-site/static/mangeoire/` : **commite-les**. La CI (`.github/workflows/modele.yml`) relance le script et les tests, et échoue s’ils ne correspondent plus au modèle.

## Tests

Les tests tournent avec le Python de FreeCAD. Une fois, créer le venv depuis lui :

```bash
/Applications/FreeCAD.app/Contents/Resources/bin/python -m venv --system-site-packages modele/.venv
modele/.venv/bin/python -m pip install pytest
```

Puis `/t`, ou `cd modele && .venv/bin/python -m pytest`. `tests/conftest.py` relance la suite sous `freecadcmd`, comme la CI (`AUTOMEDON_SANS_FREECADCMD=1` garde le venv).

Le site construit se vérifie à part : `node --test scripts/site-publie.test.mjs scripts/vue-3d.test.mjs`.
