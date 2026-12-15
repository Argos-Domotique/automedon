# Plans de la mangeoire

Nom : `plans-mangeoire`
Type : documentation (pas de Release)

## Problème

Le propriétaire veut construire une mangeoire à foin automatique sur roues, mais elle n’existe que comme intention : pas de cotes vérifiées, pas de plans, pas de liste de pièces, pas de prix, pas de poids. Il ne peut ni juger son allure, ni acheter, ni découper. Les versions suivantes (`choix-trappe`, `choix-energie`, `banc-essai`) attendent de connaître la taille des cases et la place disponible.

## Solution

Un modèle 3D paramétrique de la mangeoire, piloté par un seul fichier de paramètres, donne la vue 3D, les plans 2D cotés et la liste d’achat chiffrée, publiés sur le site de documentation. Le site reprend la structure de celui de [thyra](https://github.com/Argos-Domotique/thyra). La trappe, son moteur, l’énergie et le boîtier ont leur place réservée, sans être choisis.

### Dimensions

Cotes de départ, toutes dans le fichier de paramètres. Elles viennent d’un croquis en coupe validé au cadrage (variante « bac rentré », rehaussée de 10 cm).

| Élément | Cote |
| --- | --- |
| Côté au sol | 150 cm ; aucun bac ne dépasse |
| Parois | 5 cm |
| Lesque | 46 × 36 × 10 cm, **estimée à l’œil, à mesurer** sur une dizaine de lesques avant `banc-essai` |
| Case | 50 cm de long, au pas de 15 cm, 37 cm de haut |
| Cases | 24, 6 par face |
| Centre fixe | 40 × 40 cm |
| Place réservée à la trappe | 15 cm sous la case (hypothèse, confirmée par `choix-trappe`) |
| Bord de recharge | 165 cm du sol |
| Toit fermé | environ 180 cm |
| Bord du bac | 62 cm du sol |
| Ouverture pour la tête | 51 cm de haut |
| Fond du bac | de 52 cm (devant) à 77 cm (derrière), soit environ 27° |
| Roues | environ 40 cm de diamètre |

- Les quatre rangées sont disposées en moulinet autour du centre : 90 cm de cases + 50 cm de rangée voisine + 2 parois de 5 cm = 150 cm.
- Le pas de 15 cm comprend la cloison : le jeu réel autour de la lesque est affiché par le modèle.
- Une lesque tombée, posée debout sur le fond du bac, reste sous la place réservée à la trappe, qui peut donc se refermer.

### Construction

- **Structure** en douglas et contreplaqué extérieur, vissée et boulonnée, sans soudure. Les bords que les chevaux peuvent ronger sont protégés par du métal aux arêtes arrondies.
- **Un bac par face**, rentré sous les cases, sans barreaux, à fond incliné vers le cheval et percé pour l’eau, au bord arrondi ([ADR 0002](../adr/0002-bac-rentre-sous-les-cases.md)).
- **Toit** : quatre volets en pente, un par rangée, articulés autour du centre fixe. Chacun se bloque ouvert contre le vent et se verrouille fermé. La recharge se fait depuis le sol ; une personne petite peut avoir besoin d’une marche.
- **Roues** : quatre roues gonflables sous le cube, l’avant dirigé par un timon qu’on retire une fois la mangeoire en place, un frein ou des cales. Leur charge admissible couvre le poids total avec une marge.
- **Poids** : 350 kg au plus, foin compris, réserve pour les trappes et l’énergie comprise, pour un déplacement à 2 ou 3 sur un pré plat et sec.
- **Places réservées** : sous chaque case pour la trappe ; en hauteur et hors de portée des chevaux pour la batterie et le boîtier ; sur le toit pour le panneau solaire.

### Montage

Une notice « Monter la mangeoire », sur le principe de celle de thyra, dit dans quel ordre assembler les pièces de la liste d’achat.

- **Pas à pas** : des étapes découpées en sous-étapes, une à la fois, avec « Précédent » et « Suivant ».
- **Chaque sous-étape** donne ses gestes, ses pièces et leur nombre, sa visserie et ses outils. Chaque pièce se voit en 3D et mène à sa page d’achat ; chaque article de quincaillerie mène aussi à sa fiche.
- **Une image par sous-étape**, dessinée depuis le modèle : les pièces à poser en couleur, celles déjà montées en gris, la visserie à sa place avec son repère et son nombre.
- **Rien d’oublié** : chaque pièce à construire est posée une fois, et toute la visserie comptée dans la liste d’achat sert.
- **Ce qui reste ouvert est dit à son étape** : trappes et énergie « à choisir », fusées des roues avant introuvables, moyeu des roues plus long que prévu.

Cette notice est provisoire : `guide-montage` la reprendra après le banc d’essai, avec les trappes et l’énergie.

### Chevaux

Conçue pour des chevaux de 1,35 à 1,70 m au garrot, jusqu’à 900 kg (camargues et comtois compris). Poneys, poulains et très grands chevaux de trait ne sont pas garantis. Pour tous : aucun bord coupant, aucune vis saillante, aucun espace accessible où un sabot ou une tête puisse se coincer.

### Site

Mêmes menu, accueil, pages et composants que thyra, aux couleurs d’Automedon :

- **Menu** : Accueil, « La mangeoire », Glossaire, GitHub. Les pages Features, Changelog, Feuille de route, Bugs et ADR quittent le site ; leurs fichiers restent dans le dépôt.
- **Accueil** : une animation du modèle 3D, un titre et une phrase, puis la vue 3D à manipuler, et rien d’autre. L’animation ouvre un volet et fait tomber une lesque dans un bac ; la trappe n’y est pas dessinée.
- **La mangeoire** : Présentation, Vue 3D, Plans, Liste des pièces, Catalogue de quincaillerie, Monter la mangeoire. Les pages électroniques arriveront avec leurs versions, aux mêmes places que dans thyra.
- Les pages s’adressent au propriétaire : elles ne disent ni d’où viennent les données ni comment les régénérer.

La Présentation dit clairement que rien n’est encore construit, que la mangeoire ne remplace pas une visite quotidienne, et que deux lesques par jour ne suffisent pas forcément à un cheval sans herbe.

## User stories

1. En tant que propriétaire, je vois la mangeoire en 3D sur le site, afin de juger son allure et son encombrement avant de la construire.
2. En tant que propriétaire, je masque des groupes de pièces dans la vue 3D (toit, parois, cases, bacs, roues), afin de comprendre l’intérieur.
3. En tant que propriétaire, je vois dès l’accueil une lesque tomber dans un bac, afin de comprendre le principe sans lire.
4. En tant que propriétaire, je télécharge des plans A3 cotés et j’en vois l’aperçu dans la page, afin de découper les pièces moi-même.
5. En tant que propriétaire, je lis une liste d’achat complète (pièces, quincaillerie, outillage), avec un lien vers un vendeur français et un prix daté, afin de tout commander depuis cette liste.
6. En tant que propriétaire, je vois les trappes, les moteurs et l’énergie signalés « à choisir » et hors du total, afin de ne pas croire le prix complet.
7. En tant que propriétaire, je vois signalée une pièce sans prix, afin de ne pas la compter à zéro.
8. En tant que propriétaire, je vois chaque pièce en 3D depuis la liste, afin de la reconnaître.
9. En tant que propriétaire, je trouve une fiche par article de quincaillerie (cotes, matière, norme), afin de l’acheter ailleurs ou à l’unité.
10. En tant que propriétaire, je lis le poids à vide et chargé, afin de savoir à combien la déplacer.
11. En tant que propriétaire, je recharge depuis le sol en ouvrant un volet qui ne se referme pas au vent, afin de remplir une rangée en sécurité.
12. En tant que propriétaire, je dirige la mangeoire par un timon amovible et je l’immobilise, afin qu’elle reste en place et que rien ne blesse un cheval.
13. En tant que propriétaire, je change la taille d’une lesque, le nombre de cases ou le côté du cube dans un seul fichier et je régénère tout, afin d’adapter la mangeoire à mes vraies mesures.
14. En tant que propriétaire, je suis averti quand des paramètres ne tiennent pas ensemble (cases trop larges pour le côté, lesque plus épaisse que la case, lesque tombée qui bloque la trappe, poids dépassé), afin de ne pas dessiner une mangeoire impossible.
15. En tant que propriétaire, je lis pour quels chevaux elle est conçue et ce qu’elle ne garantit pas, afin de ne pas mettre un cheval en danger.
16. En tant que propriétaire, je lis que la ration peut demander un complément, afin de ne pas sous-nourrir un cheval.
17. En tant que cheval au pré, je mange à une hauteur convenable sans bord coupant ni espace où me coincer, afin de ne pas me blesser.
18. En tant que responsable de `choix-trappe` ou `choix-energie`, je lis la place réservée dans le modèle, afin de choisir des pièces qui y entrent.
19. En tant que mainteneur, je sais que la CI échoue si un livrable commité ne correspond plus au modèle, afin que le site ne mente pas.
20. En tant que lecteur, je retrouve la même navigation que sur le site de thyra, afin de passer d’un appareil d’ArgOS à l’autre sans me perdre.
21. En tant que propriétaire, je suis le montage étape par étape, avec les pièces, la visserie et les outils de chacune et le lien pour les acheter, afin de savoir dans quel ordre assembler ce que j’ai commandé.
22. En tant que propriétaire, je vois à chaque étape une image des pièces à poser et de leurs vis, afin de monter sans deviner.

## Décisions d’implémentation

- Modèle FreeCAD 26.3 piloté par Python, sur l’architecture de thyra : un fichier de paramètres, un script de génération lancé par `freecadcmd`, des modules pour les pièces, les cotes, le dessin, le chiffrage, le catalogue et l’export.
- Les outils utiles de thyra sont **copiés et adaptés**, sans bibliothèque partagée : export glTF déterministe, planches et PDF déterministes, lecture des prix, comparaison des livrables.
- Livrables commités avec le site : `.glb`, plans PDF et leurs aperçus SVG, liste chiffrée CSV, catalogue JSON et `.glb`.
- Prix tenus à la main dans un fichier versionné, avec la date de chaque relevé ; le total est daté du relevé le plus ancien.
- Le poids est calculé depuis les volumes et les densités des matériaux, plus le poids des pièces du commerce, le foin et une réserve pour les trappes et l’énergie.
- Un seul préréglage : 1,50 m. Le modèle reste paramétrique.
- Les composants du site (vue 3D, aperçus de plans, tableau des pièces, catalogue, accueil) sont repris de thyra et renommés pour la mangeoire. Les fichiers du site gérés par le pack ne sont pas modifiés.
- La notice de montage et ses images sont des livrables du modèle, générés et comparés comme les autres ; le module de notice et le composant de thyra sont copiés et adaptés.
- Un workflow CI régénère les livrables, lance les tests et compare, comme celui de thyra.

## Tests

- Deux points d’entrée seulement : **les livrables générés** (et les cotes que le modèle publie) sous `freecadcmd`, et **le build du site**. On vérifie ce qui sort, pas les fonctions internes.
- Modèle : cotes clés, 24 cases sans chevauchement, jeu autour de la lesque, lesque tombée sous la place de la trappe, places réservées libres de toute pièce, poids sous 350 kg, charge des roues, paramètres incohérents refusés, aucune pièce hors des 150 cm au sol roues comprises (timon retiré).
- Chiffrage : pièce sans prix signalée, lignes « à choisir » hors total, chaque pièce du modèle reliée à une ligne d’achat, total daté.
- Notice : chaque pièce à construire posée une seule fois, visserie égale à celle de la liste d’achat, une image par sous-étape ; un oubli arrête la génération.
- Livrables : deux générations identiques ; comparaison avec les fichiers commités (CSV, JSON, SVG et PDF octet pour octet, `.glb` par leur contenu).
- Site : le build Docusaurus passe, liens cassés refusés.
- Modèle à suivre : les tests du dossier `modele/` de thyra.

## Hors périmètre

- Le mécanisme des trappes, leur verrou et leur moteur → `choix-trappe`.
- Le panneau solaire, la batterie, la carte et le boîtier → `choix-energie`.
- L’essai avec du vrai foin, dont le glissement dans le bac → `banc-essai`.
- La notice définitive, avec les trappes et l’énergie, sa vue 3D de l’assemblage et son PDF → `guide-montage`.
- Les autres tailles, l’attelage, le réglage des quantités et le nombre de repas par jour → Plus tard.
- Le calcul de la ration ; les normes et la fabrication en série.

## Changements apportés aux versions antérieures

Aucun.
