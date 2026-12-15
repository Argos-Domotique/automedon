# Automedon

**La mangeoire à foin automatique d’ArgOS.**

Automedon est une mangeoire sur roues pour des chevaux au pré. Matin et soir, à heures fixes, elle fait tomber une lesque de foin par cheval, sans prise de courant ni internet. On la recharge tous les quelques jours au lieu de venir couper une botte à chaque repas. À terme, elle rejoindra [ArgOS](https://github.com/Argos-Domotique/ArgOS), la plateforme domotique auto-hébergée, qui affichera son état et changera ses réglages.

Le nom vient du grec *Αὐτομέδων* : Automédon est l’écuyer d’Achille, qui s’occupe de ses chevaux immortels, Xanthos et Balios.

<!-- sync:avancement-feuille-de-route -->
<p align="center">
  <a href="docs/dev/feuille-de-route/feuille-de-route-dev.md"><img src="docs/img/avancement-feuille-de-route.svg" alt="Feuille de route : 0 % (0 versions livrées sur 8, 8 restantes)" width="760" /></a>
</p>
<p align="center">
  <b>Ouvrable maintenant</b><br />
  Plans de la mangeoire <i>(Prochaine)</i>
</p>
<p align="center">
  <a href="docs/dev/feuille-de-route/feuille-de-route-dev.md"><img src="https://img.shields.io/badge/ouvrables-1-1b6b3a?style=for-the-badge" alt="1 versions ouvrables" /></a>
  <a href="docs/dev/feuille-de-route/feuille-de-route-dev.md"><img src="https://img.shields.io/badge/bloqu%C3%A9es-7-1e3a5f?style=for-the-badge" alt="7 versions bloquées" /></a>
  <a href="docs/dev/feuille-de-route/feuille-de-route-dev.md"><img src="https://img.shields.io/badge/feuille_de_route-%E2%86%92-0f2338?style=for-the-badge" alt="Toute la feuille de route" /></a>
</p>
<!-- /sync:avancement-feuille-de-route -->

## Où en est le projet

Rien n’est encore construit. Le modèle 3D montre déjà le châssis, les parois, les quatre bacs, le centre fixe, les 24 cases, le toit à quatre volets, les roues et le timon ([Vue 3D](https://argos-domotique.github.io/automedon/docs/mangeoire/vue-3d)), et en calcule le poids ; la [liste d’achat](https://argos-domotique.github.io/automedon/docs/mangeoire/liste-des-pieces) est chiffrée, avec une [fiche par article de quincaillerie](https://argos-domotique.github.io/automedon/docs/mangeoire/catalogue-de-quincaillerie). Les [plans A3 cotés](https://argos-domotique.github.io/automedon/docs/mangeoire/plans) donnent chaque pièce à découper et à percer. Pour changer une cote et tout régénérer : [`modele/README.md`](modele/README.md).

## La mangeoire en bref

| Élément | Choix de départ |
| --- | --- |
| Forme | Un cube d’environ 1,50 m de côté, sur roues, sans ancrage au sol |
| Chevaux | De 1 à 4, un par face |
| Réserve | 24 lesques (6 par face), soit 3 jours pour 4 chevaux ou 6 jours pour 2 |
| Rangement | Chaque lesque debout dans sa case cloisonnée, avec une trappe dessous |
| Recharge | À la main, par le haut : les cordes des bottes sont coupées et retirées avant |
| Repas | Matin et soir, à heures fixes, une lesque par cheval |
| Énergie | Panneau solaire et batterie |
| Déplacement | À la main, à plusieurs, dans le pré |
| En cas de panne | Les trappes restent fermées, un voyant le signale, et on les ouvre à la main |

La réserve suppose des cases de 15 cm de large ; elle changera avec l’épaisseur réelle des lesques. Les raisons de ces choix : [`docs/contexte.md`](docs/contexte.md). Le vocabulaire : [`docs/glossaire.md`](docs/glossaire.md).

**Automedon ne remplace pas une visite.** Tant qu’elle n’est pas reliée à ArgOS, personne n’est prévenu à distance d’une panne : il faut passer voir les chevaux chaque jour.

## Démarrer

La documentation se lit sur [argos-domotique.github.io/automedon](https://argos-domotique.github.io/automedon/).

Le dépôt suit le cycle du pack `agents/` (voir [`AGENTS.md`](AGENTS.md)) :

1. **« Augmente la feuille de route de dev »** (`/afr`) pour planifier une version.
2. **« Ouvre la version »** pour la spécifier et créer ses tickets.
3. `/implement` sur chaque ticket, puis **« Finalise la version »**.
