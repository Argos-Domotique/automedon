# Contexte du projet

**À lire en premier par tout agent qui travaille dans ce dépôt.** Pourquoi le projet existe, ce qui est décidé et pourquoi, ce qui reste ouvert.

**Tenir ce fichier à jour.** Une décision qui change un choix ci-dessous met ce fichier à jour dans le même commit. Une décision remplacée reste citée avec ce qui l’a remplacée.

**Dépôt public.** Ne jamais écrire ici l’adresse, les coordonnées, le numéro de parcelle ou toute donnée qui localise le terrain ou identifie son propriétaire.

## Pourquoi ce projet

Des chevaux au pré sont nourris à la main, matin et soir, tous les jours : couper les cordes d’une botte, séparer les lesques, en donner une à chaque cheval. Cela demande une présence constante. Automedon garde la coupe et le remplissage à la main, mais les regroupe en une recharge tous les quelques jours.

## Décidé le 14 décembre 2026

- **On part des lesques, pas des jours.** Une botte donne entre 10 et 15 lesques : la mangeoire se dimensionne en nombre de cases, et l’autonomie s’en déduit.
- **Un cube à quatre faces.** Un cheval par face : ils mangent à angle droit et se gênent moins que côte à côte. Un cheval dominant peut quand même faire le tour : à observer à la mise en service.
- **1,50 m de côté pour commencer**, soit 2,25 m². ~~2,20 m (4,84 m², 40 lesques)~~ : trop gros pour un premier essai. Le modèle est paramétrique, des tailles plus grandes viendront ensuite, toujours sous 5 m².
- **Une lesque debout par case cloisonnée, sur un seul étage** ([ADR 0001](adr/0001-une-lesque-debout-par-case.md)).
- **Les cordes sont coupées à la main.** Les couper automatiquement serait complexe, et une ficelle avalée est dangereuse pour un cheval.
- **De 1 à 4 chevaux sans changer la mangeoire.** Le programme choisit les faces à ouvrir : avec 2 chevaux, deux faces opposées, puis les deux autres quand les premières sont vides.
- **Deux repas à heures fixes**, matin et soir, une lesque par cheval. Le calcul de la ration et le réglage des quantités sont hors périmètre ; ils viendront peut-être avec un contrôleur.
- **Déplacement à la main, à plusieurs**, dans le pré seulement. Les roues doivent porter la charge sur l’herbe et permettre de diriger la mangeoire.
- **En cas de panne, les trappes restent fermées**, un voyant le signale et chaque trappe s’ouvre à la main.
- **Autonome** : sans prise de courant ni internet. ArgOS lira l’état et changera les réglages plus tard ; sans lui, la mangeoire continue seule.

## Décidé à l’ouverture de `plans-mangeoire` (14 décembre 2026)

- **Un bac par face, rentré sous les cases**, sans barreaux, et un bord de recharge à 1,65 m ([ADR 0002](adr/0002-bac-rentre-sous-les-cases.md)). Le « cube » fait donc 1,50 × 1,50 m au sol et environ 1,80 m de haut, toit fermé.
- **Lesque de 46 × 36 × 10 cm**, l’épaisseur étant estimée à l’œil par le propriétaire. On garde 6 cases de 15 cm par face : le foin gonfle une fois les cordes coupées.
- **Structure en douglas et contreplaqué extérieur**, vissée et boulonnée, sans soudure ; métal sur les bords que les chevaux peuvent ronger.
- **Quatre roues gonflables d’environ 40 cm**, l’avant dirigé par un timon amovible : de petites roues pivotantes s’enfonceraient dans l’herbe molle.
- **Roues avant sur fusées pivotantes**, reliées par une barre et un palonnier, braquées de 30° au plus. Un essieu avant entier qui pivote au milieu aurait dépassé du carré une fois braqué. Des cales serrées sur les roues arrière plutôt qu’un frein : rien à régler ni à gripper dehors.
- **Contreplaqué okoumé et peuplier (450 kg/m³)** : le modèle calcule environ 291 kg à vide et 338 kg chargée, réserve de 34 kg comprise pour les trappes et l’énergie. Un tout okoumé (500 kg/m³) ajouterait environ 11 kg et prendrait presque toute la marge.
- **Liste d’achat aux prix tenus à la main**, datés, chez des vendeurs français (`modele/prix.csv`). Un article introuvable est signalé, jamais estimé ; les trappes, les moteurs et l’énergie sont « à choisir » et hors du total.
- **Plans A3 tirés du modèle** : toutes les cotes et tous les trous de boulons s’y lisent. Les trous des vis à bois et des rivets se tracent au montage ; ceux des leviers de fusée attendent la fusée achetée.
- **Une première notice de montage dès cette version** (ajoutée le 15 décembre 2026), avec une image par étape comme dans thyra : écrire l’ordre de montage peut révéler une pièce impossible à poser avant d’acheter. Elle sera reprise dans `guide-montage`, après le banc d’essai.
- **Toit en quatre volets**, un par rangée, autour du centre fixe.
- **350 kg au plus, foin compris**, pour un déplacement à 2 ou 3 sur un pré plat et sec.
- **Chevaux de 1,35 à 1,70 m au garrot, jusqu’à 900 kg.** Poneys, poulains et très grands chevaux de trait ne sont pas garantis.
- **Modèle et site repris de thyra** : FreeCAD piloté par Python, livrables vérifiés par la CI, et la même structure de site.

## La réserve, en chiffres

Hypothèses : parois de 5 cm, cases de 50 cm de long et 15 cm de large, une rangée le long de chaque face.

| Côté du cube | Surface | Lesques | 4 chevaux | 2 chevaux |
| --- | --- | --- | --- | --- |
| **1,50 m** | **2,25 m²** | **24** | **3 jours** | **6 jours** |
| 1,80 m | 3,24 m² | 32 | 4 jours | 8 jours |
| 2,20 m | 4,84 m² | 40 | 5 jours | 10 jours |

## Contraintes du terrain

Le terrain est en zone rouge d’un plan de prévention du risque inondation (PPRi).

- Sous 5 m² d’emprise, une construction est en général dispensée de formalité d’urbanisme, mais cette dispense ne lève pas les règles du PPRi, qui interdit par principe les constructions nouvelles.
- La mangeoire reste donc un engin vraiment mobile : aucun ancrage, aucune dalle, déplacée avant une crue. Aucun texte trouvé ne tranche le cas d’une mangeoire sur roues : **à confirmer en mairie**.
- L’électronique et la batterie sont placées en hauteur.

## Ouvert à ce jour

- **Dimensions réelles d’une lesque**, surtout l’épaisseur des plus gonflées : à mesurer sur une dizaine de lesques avant `banc-essai`.
- **Glissement du foin** sur le fond incliné du bac (`banc-essai`).
- **Place du panneau solaire** : à 1,50 m, le centre fixe du toit ne fait qu’environ 40 × 40 cm. S’il ne suffit pas, le panneau va sur un volet ou sur un support à part (`choix-energie`).
- **Fusées des roues avant** : aucun modèle trouvé à la cote (axe de 20 mm, 185 mm de long). La ligne reste sans prix dans la liste d’achat, et le total partiel. À trouver, à faire tourner par un atelier, ou à redessiner.
- **Moyeu des roues** : la roue retenue (400 × 85 mm, axe de 20 mm, 210 kg) a un moyeu de 155 mm, contre 100 mm dans le modèle. Les axes sont à revoir avant de couper quoi que ce soit.
- **Poids du contreplaqué** : le panneau de la liste d’achat est donné pour 500 kg/m³, le modèle en compte 450. La mangeoire chargée passerait de 338 à 350 kg, sans marge : trouver plus léger ou gagner du poids ailleurs.
- **Mécanisme des trappes** (`choix-trappe`).
- **Réponse de la mairie** sur la mangeoire mobile en zone inondable.

## L’écosystème ArgOS

Organisation GitHub **Argos-Domotique**, un dépôt par appareil : [ArgOS](https://github.com/Argos-Domotique/ArgOS) (la plateforme), [alektor](https://github.com/Argos-Domotique/alektor) (le poulailler), [thyra](https://github.com/Argos-Domotique/thyra) (la porte). Un appareil est **autonome** ; ArgOS le supervise et modifie ses réglages.

Méthode : le pack `agents/`. Pas de SonarQube ni de suivi d’avancement HTML ; documentation Docusaurus sur GitHub Pages, comme alektor.
