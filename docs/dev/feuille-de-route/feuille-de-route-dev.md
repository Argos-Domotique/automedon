# Feuille de route de dev

Automedon, la mangeoire à foin automatique et mobile d’ArgOS. Rien ne nourrit les chevaux sans surveillance avant que le banc d’essai et le programme soient validés. Contexte et décisions : [`docs/contexte.md`](../../contexte.md).

## Déjà livré

## Prochaine : Plans de la mangeoire

**État.** Ouvrable.

**Nom.** `plans-mangeoire`

**Type.** documentation

**N° prévu.** Aucun (pas de Release).

**Objectif.** Le propriétaire voit sa mangeoire avant de la construire : un modèle piloté par un seul fichier de paramètres (taille d’une lesque, nombre de cases, côté du cube) donne la vue 3D, les plans 2D cotés et la liste des pièces chiffrée, publiés sur la documentation. Le cube de 1,50 m de côté, ses quatre faces, ses cases, son toit ouvrant et ses roues, assez solides pour porter la charge et la diriger à la main, y sont dessinés ; la trappe, son moteur et l’énergie ont leur place réservée. Une première notice montre, étape par étape et en images, comment assembler la structure.

**Bloquée par.** Aucune.

**À trancher au grilling.** Les dimensions réelles des lesques, mesurées sur plusieurs bottes ; le type de roues et la direction ; l’accès au toit pour recharger.

**Hors périmètre.**

- Le mécanisme des trappes → `choix-trappe`.
- Le panneau solaire, la batterie et la carte → `choix-energie`.
- La notice définitive, avec les trappes et l’énergie → `guide-montage`.
- Les tailles plus grandes et l’attelage → Plus tard.

## Ensuite : Choisir la trappe et son moteur

**État.** Bloquée : il reste **plans-mangeoire**.

**Nom.** `choix-trappe`

**Type.** documentation

**N° prévu.** Aucun (pas de Release).

**Objectif.** Le propriétaire sait comment chaque lesque tombe et quoi commander : un comparatif mène au choix de la trappe, de son verrou et de son moteur, sûrs pour les chevaux et économes en énergie. Ils sont dessinés dans les plans à la place réservée et entrent dans la liste des pièces chiffrée.

**Bloquée par.**

- **plans-mangeoire** — la taille des cases et la place disponible sous elles ne sont pas encore fixées.

**Hors périmètre.**

- L’essai avec du vrai foin → `banc-essai`.

## Ensuite : Choisir l’énergie et le boîtier

**État.** Bloquée : il reste **choix-trappe**.

**Nom.** `choix-energie`

**Type.** documentation

**N° prévu.** Aucun (pas de Release).

**Objectif.** La mangeoire vit sans prise de courant : le panneau solaire, la batterie et la carte de commande sont choisis d’après la consommation des trappes et le soleil d’hiver, puis dessinés dans les plans, hors de portée des chevaux, et chiffrés.

**Bloquée par.**

- **choix-trappe** — la consommation à couvrir dépend du moteur des trappes.

**Hors périmètre.**

- Le programme de la carte → `programme-autonome`.

## Ensuite : Banc d’essai d’une face

**État.** Bloquée : il reste **choix-trappe** et **choix-energie**.

**Nom.** `banc-essai`

**Type.** analyse

**N° prévu.** Aucun (pas de Release).

**Objectif.** Avant de construire la mangeoire entière, une seule face à l’échelle 1 prouve que de vraies lesques tombent à chaque fois, sans coincer, même avec du foin humide ou mal coupé. Les plans sont corrigés si l’essai le demande.

**Bloquée par.**

- **choix-trappe** — la trappe et son moteur à essayer ne sont pas encore choisis.
- **choix-energie** — la face s’essaie avec la batterie et la carte choisies.

**Hors périmètre.**

- Le programme complet → `programme-autonome`.

## Ensuite : Guide de montage

**État.** Bloquée : il reste **choix-energie** et **banc-essai**.

**Nom.** `guide-montage`

**Type.** documentation

**N° prévu.** Aucun (pas de Release).

**Objectif.** Le propriétaire construit la mangeoire entière pas à pas, sur le site ou en PDF : la première notice, limitée à la structure, est corrigée après le banc d’essai et complétée des trappes, de l’énergie et d’une vue 3D de l’assemblage à chaque étape.

**Bloquée par.**

- **choix-energie** — le guide monte le matériel réel, énergie et boîtier compris.
- **banc-essai** — les plans peuvent encore changer après l’essai.

**Hors périmètre.**

- Le montage de l’attelage → Plus tard.

## Ensuite : Programme autonome

**État.** Bloquée : il reste **choix-energie** et **banc-essai**.

**Nom.** `programme-autonome`

**Type.** mineure

**N° prévu.** **0.1.0**

**Objectif.** La mangeoire nourrit matin et soir sans internet : à deux heures fixes réglées par le propriétaire, une lesque tombe pour chaque cheval (de 1 à 4) ; le programme choisit les cases à ouvrir, dit combien de jours il reste et signale une trappe bloquée.

**Bloquée par.**

- **choix-energie** — la carte à programmer n’est pas encore choisie.
- **banc-essai** — le programme s’éprouve sur la face du banc d’essai.

**Hors périmètre.**

- Le réglage des quantités → Plus tard.
- Le pilotage à distance → `connexion-argos`.

## Ensuite : Mise en service au pré

**État.** Bloquée : il reste **guide-montage** et **programme-autonome**.

**Nom.** `mise-en-service`

**Type.** majeure

**N° prévu.** **1.0.0**

**Objectif.** La mangeoire construite nourrit les chevaux au pré : elle tourne d’abord sous surveillance, le temps de vérifier que chaque cheval mange sa part sans être chassé et que le soleil suffit, puis elle remplace la distribution à la main.

**Bloquée par.**

- **guide-montage** — la mangeoire se construit avec le guide.
- **programme-autonome** — les repas ne tombent pas seuls sans le programme.

**Hors périmètre.**

- L’alerte à distance → `connexion-argos`.

## Ensuite : Connexion à ArgOS

**État.** Bloquée : il reste **mise-en-service**.

**Nom.** `connexion-argos`

**Type.** mineure

**N° prévu.** **1.1.0**

**Objectif.** Depuis ArgOS, le propriétaire voit les repas servis et les jours restants, change les réglages et reçoit une alerte si une trappe se bloque ou si le foin manque. Sans réseau, la mangeoire continue seule.

**Bloquée par.**

- **mise-en-service** — la mangeoire doit d’abord faire ses preuves seule.

**À trancher au grilling.** La portée du wifi jusqu’au pré ; ce qu’ArgOS propose alors pour parler à un appareil.

**Hors périmètre.**

- Les caméras sur le pré → ArgOS.

## Plus tard (pas encore planifié)

### Mangeoires plus grandes

Proposer des cubes de 1,80 m (32 lesques) et de 2,20 m (40 lesques), toujours sous 5 m², quand celui de 1,50 m a fait ses preuves.

### Réglage des quantités

Adapter le nombre de lesques par repas et les horaires à la saison ou à l’herbe disponible, avec un futur contrôleur.

### Attelage

Tirer la mangeoire avec un véhicule plutôt qu’à la main.

### Détection du foin restant

Mesurer les cases vraiment pleines au lieu de compter les repas servis.

### Caméra sur la mangeoire

Voir les chevaux manger depuis ArgOS.
