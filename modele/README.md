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
| `prix.csv` | **Les prix, tenus à la main** : une ligne par article, avec son vendeur, son lien et la date du relevé. |
| `mangeoire/prix.py` | Lit `prix.csv` et refuse une ligne incomplète : pas de prix sans lien ni date. |
| `mangeoire/chiffrage.py` | La liste d’achat : l’article que demande chaque pièce (`REGLES`), la quincaillerie comptée sur le modèle, les outils, et ce qui reste à choisir. Une pièce sans règle arrête la génération. |
| `mangeoire/catalogue.py` | Le catalogue de quincaillerie : une fiche par article de la liste d’achat (cotes, matière, norme, mots de recherche) et son modèle 3D, dessiné depuis les cotes. Un article sans fiche arrête la génération. |
| `mangeoire/debit.py` | Combien de barres et de plaques entières il faut pour y découper les pièces. |
| `mangeoire/commun.py` | Ce que ces modules partagent : groupes, matériaux, repère d’une face. |
| `mangeoire/cotes.py` | Les cotes que le modèle publie, dont le jeu réel autour de la lesque. |
| `mangeoire/piece.py` | Une pièce : forme FreeCAD (pavé ou profilé) et débit ; `Collecte` les range par groupe et les nomme. Une pièce qui suit un volet porte son mouvement, de fermé à ouvert. |
| `mangeoire/export.py` | La vue 3D glTF binaire, déterministe ; un rendu par matériau (`MATERIAUX`), une animation par volet. |
| `mangeoire/planches.py` | Les huit plans A3 (`PLANCHES`) : vues d’assemblage, et une fiche par pièce à découper ou à percer (`FICHES`). Une pièce sans fiche arrête la génération. |
| `mangeoire/dessin.py` | Projette les pièces, pose les cotes et les textes là où rien ne les gêne, range les vues sur la page. Une cote sans place libre arrête la génération. |
| `mangeoire/pdf.py` | Écrit une planche en PDF et en SVG, toujours avec les mêmes octets. |
| `mangeoire/livrables.py` | Écrit `mangeoire.glb`, `cotes.json`, `pieces.csv`, `catalogue.json`, `catalogue.glb` et les plans (`plan-<clé>.pdf` et `.svg`). |
| `comparer_livrables.py` | Compare les livrables commités à une régénération : les `.glb` par ce qu’ils disent du modèle, à 2 mm près, le reste octet pour octet. |

`pas_case` est un minimum : si la rangée a plus de place que n’en demandent ses cases, elles se la partagent. Passer de 6 à 5 cases les élargit donc de 150 à 180 mm.

Le fond du bac, la lesque et la trappe se tiennent : `fond_arriere` + la hauteur de la lesque ne dépasse pas le bas de la place réservée à la trappe. Avec les cotes de départ il n’y a **aucune marge** (770 + 360 = 1130 mm) : une lesque mesurée plus haute demandera de baisser `fond_arriere` ou de monter `bord_recharge`.

Un volet ouvert se tient debout à l’aplomb d’une cloison, la seule bande qui ne couvre aucune case : `epaisseur_volet` (8 mm) + deux jeux (1 mm) + l’appui du volet voisin (2 mm) = `cloison` (12 mm), **sans marge**. Un volet plus épais demandera une cloison plus épaisse, donc moins de jeu autour des lesques.

Les pièces de la direction portent leur mouvement elles aussi, d’une butée à l’autre, sans être animées dans la vue 3D.

Le poids suppose un contreplaqué okoumé et peuplier à 450 kg/m³ : c’est lui, plus que les roues, qui décide des 350 kg. Un panneau plus lourd se déclare dans `densite_contreplaque`. Celui de la liste d’achat est donné pour 500 kg/m³ : la mangeoire chargée passerait à 350 kg, sans marge.

Les lesques et les groupes « Places des trappes » et « Places de l’énergie » (matériau « Place réservée ») ne sont pas des pièces à construire. Les places donnent les lignes « à choisir » de la liste d’achat, sans prix et hors du total ; les lesques n’y figurent pas.

## Mettre un prix à jour

Ouvrir le lien de la ligne dans `prix.csv`, corriger `prix_unitaire_eur` et `date_releve`, puis régénérer. Un prix est TTC et s’entend pour une unité d’achat : la boîte, la barre, la plaque.

- `mesure` dit comment le besoin se compte : `u` (à la pièce), `m` (au mètre) ou `plaque`. `contenu` dit ce que contient l’unité d’achat : `100` vis, `3` m, une plaque de `2500x1220`.
- **Un article introuvable** garde sa ligne, avec prix, date, vendeur et lien vides : la liste le signale et le total se dit partiel. Ne jamais estimer un prix.
- **Une pièce nouvelle, ou dont la section change**, demande sa règle dans `REGLES`.
- **Une pièce nouvelle à découper ou à percer** demande aussi sa fiche dans `FICHES` (`mangeoire/planches.py`), et une planche nouvelle sa ligne dans `docs-site/src/components/ApercusPlans.tsx`.
- **Un article de quincaillerie nouveau** demande sa fiche dans `CATALOGUE` (`mangeoire/catalogue.py`). Ses cotes viennent de la norme ou de la page du vendeur ; ce que ni l’une ni l’autre ne donne ne s’invente pas.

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

Le site construit se vérifie à part : `node --test scripts/site-publie.test.mjs scripts/accueil.test.mjs scripts/vue-3d.test.mjs scripts/liste-achat.test.mjs scripts/catalogue.test.mjs scripts/plans.test.mjs`.
