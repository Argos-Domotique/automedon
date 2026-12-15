import {useEffect, useRef, useState, type ReactNode} from 'react';
import BrowserOnly from '@docusaurus/BrowserOnly';
import useBaseUrl from '@docusaurus/useBaseUrl';
import type {Mesh, MeshStandardMaterial, Object3D, Vector3} from 'three';

import {chargerGlbUneFois, ouvrirScene, type Scene3D} from './scene3D';
import styles from './animationAccueil.module.css';

/** Les cotes que le modèle publie dans la scène du .glb (mm). */
type Cotes = {
  cote_mm: number;
  centre_mm: number;
  case_mm: {longueur: number};
  lesque_mm: {longueur: number};
  bac_mm: {fond_avant: number; fond_arriere: number};
};

// Les temps du cycle, en secondes, l’un après l’autre. La chute est ralentie,
// pour se voir.
const FERME = 0.8;
const OUVERTURE = 1.5;
const OUVERT = 1.2;
const FERMETURE = 1.5;
const ATTENTE = 0.6;
const CHUTE = 1;
const POSEE = 2.4;
const EFFACEMENT = 0.5;
const DEBUT_OUVERT = FERME + OUVERTURE;
const DEBUT_CHUTE = DEBUT_OUVERT + OUVERT + FERMETURE + ATTENTE;
const DEBUT_EFFACEMENT = DEBUT_CHUTE + CHUTE + POSEE;
const CYCLE = DEBUT_EFFACEMENT + EFFACEMENT;
// À l’arrêt : la lesque entre sa case et le bac, l’image qui dit le principe.
const IMAGE_FIXE = DEBUT_CHUTE + CHUTE * 0.55;

const borner = (x: number) => Math.min(1, Math.max(0, x));
const lisser = (x: number) => x * x * (3 - 2 * x);

type Instant = {
  /** 0 fermé, 1 ouvert. */
  volet: number;
  /** 0 dans sa case, 1 dans le bac. */
  chute: number;
  /** 0 effacée, 1 pleine : elle quitte le bac à la fin, et revient dans sa case volet ouvert. */
  opacite: number;
};

function instant(temps: number): Instant {
  const t = temps % CYCLE;
  return {
    volet: lisser(borner((t - FERME) / OUVERTURE)) - lisser(borner((t - DEBUT_OUVERT - OUVERT) / FERMETURE)),
    chute: borner((t - DEBUT_CHUTE) / CHUTE),
    opacite: borner((t - DEBUT_OUVERT) / EFFACEMENT) - borner((t - DEBUT_EFFACEMENT) / EFFACEMENT),
  };
}

/** Fait tomber la lesque droit jusqu’au fond du bac, où elle se couche sur la
 *  pente. Ses coins viennent du modèle ; la face 1 regarde vers +z. */
function chuteDe(lesque: Object3D, cotes: Cotes): (part: number) => void {
  const depart = lesque.position.clone();
  const longueur = cotes.lesque_mm.longueur / 1000;
  const {fond_avant: avant, fond_arriere: arriere} = cotes.bac_mm;
  const paroi = (cotes.cote_mm - cotes.centre_mm) / 2 - cotes.case_mm.longueur;
  const pente = (arriere - avant) / cotes.case_mm.longueur;
  const angle = Math.atan(pente);
  // Le bas de la lesque, côté centre, touche le fond le premier.
  const z = depart.z - longueur;
  const fond = (avant + (cotes.cote_mm / 2 - z * 1000 - paroi) * pente) / 1000;
  const CONTACT = 0.75; // la part de la chute où il touche
  return (part) => {
    const tombe = borner(part / CONTACT) ** 2;
    const penche = angle * lisser(borner((part - CONTACT) / (1 - CONTACT)));
    const bas = depart.y + (fond - depart.y) * tombe;
    lesque.position.set(depart.x, bas - longueur * Math.sin(penche), z + longueur * Math.cos(penche));
    lesque.rotation.x = penche;
  };
}

/** Recule la caméra juste assez pour que tous les points tiennent dans la vue. */
function reculer({THREE, camera}: Scene3D, points: Vector3[], centre: Vector3, direction: Vector3): void {
  camera.position.copy(centre).add(direction);
  camera.lookAt(centre);
  const inverse = camera.quaternion.clone().invert();
  const demiV = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  const demiH = demiV * camera.aspect;
  const recul = Math.max(...points.map((point) => {
    const p = point.clone().sub(centre).applyQuaternion(inverse);
    return p.z + Math.max(Math.abs(p.x) / demiH, Math.abs(p.y) / demiV);
  }));
  camera.position.copy(centre).addScaledVector(direction, recul * 1.06);
}

/** Une matière à elle seule pour ces pièces, qu’on peut rendre translucide. */
function separerMatiere(racine: Object3D, opacite: number): MeshStandardMaterial[] {
  const matieres: MeshStandardMaterial[] = [];
  racine.traverse((n) => {
    const maille = n as Mesh;
    if (!maille.isMesh) return;
    const matiere = (maille.material as MeshStandardMaterial).clone();
    matiere.transparent = true;
    matiere.opacity = opacite;
    matiere.depthWrite = opacite === 1;
    maille.material = matiere;
    matieres.push(matiere);
  });
  return matieres;
}

/**
 * Le principe en boucle : le volet de la face 1 s’ouvre et se referme, puis une
 * lesque tombe de sa case dans le bac. Ni trappe ni place réservée : elles
 * restent à choisir. La paroi de devant est translucide, pour voir les cases.
 * La boucle s’arrête hors de l’écran, onglet caché, sur le bouton, ou quand le
 * système demande moins d’animations.
 */
function Animation({url}: {url: string}): ReactNode {
  const canevas = useRef<HTMLCanvasElement>(null);
  const [lecture, setLecture] = useState(() => !window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const enLecture = useRef(lecture);
  const relancer = useRef<() => void>(() => {});
  const [etat, setEtat] = useState<string | null>('Chargement de l’animation…');

  useEffect(() => {
    const reduire = window.matchMedia('(prefers-reduced-motion: reduce)');
    const suivre = () => setLecture(!reduire.matches);
    reduire.addEventListener('change', suivre);
    return () => reduire.removeEventListener('change', suivre);
  }, []);

  useEffect(() => {
    enLecture.current = lecture;
    relancer.current();
  }, [lecture]);

  useEffect(() => {
    const element = canevas.current;
    if (!element) return undefined;
    let abandon = false;
    let nettoyer = () => {};

    (async () => {
      try {
        const vue = await ouvrirScene(element);
        nettoyer = vue.nettoyer;
        if (abandon) {
          nettoyer();
          return;
        }
        const {THREE, scene, camera, controles, dessiner} = vue;
        // On la regarde sans la toucher : un doigt dessus fait défiler la page.
        controles.enabled = false;
        element.style.touchAction = 'auto';
        const gltf = await chargerGlbUneFois(url);
        if (abandon) return;

        const mangeoire = gltf.scene.clone(true);
        const cotes = gltf.scene.userData as Cotes;
        for (const groupe of [...mangeoire.children]) {
          if (/^(Places|Timon)/.test(groupe.name)) mangeoire.remove(groupe);
        }
        const devant = (groupe: string) =>
          mangeoire.getObjectByName(groupe)!.children.filter((n) => /_face_1_\d+$/.test(n.name));
        devant('Parois').forEach((piece) => separerMatiere(piece, 0.16));
        const rangee = devant('Lesques');
        const lesque = rangee[Math.floor(rangee.length / 2)];
        const foin = separerMatiere(lesque, 1);
        const tomber = chuteDe(lesque, cotes);
        scene.add(mangeoire);

        const melangeur = new THREE.AnimationMixer(mangeoire);
        const volet = melangeur.clipAction(gltf.animations.find((a) => a.name.endsWith('face 1'))!).play();
        const ouvrir = (part: number) => {
          volet.time = part * volet.getClip().duration;
          melangeur.update(0);
        };
        const poser = (temps: number) => {
          const {volet: ouverture, chute, opacite} = instant(temps);
          ouvrir(ouverture);
          tomber(chute);
          lesque.visible = opacite > 0;
          foin.forEach((matiere) => {
            matiere.opacity = opacite;
          });
        };

        // Cadrée volet ouvert, pour qu’il ne sorte pas de la vue.
        ouvrir(1);
        const boite = new THREE.Box3().setFromObject(mangeoire);
        const centre = boite.getCenter(new THREE.Vector3());
        const coins = [0, 1, 2, 3, 4, 5, 6, 7].map((k) => new THREE.Vector3(
          k & 1 ? boite.max.x : boite.min.x, k & 2 ? boite.max.y : boite.min.y, k & 4 ? boite.max.z : boite.min.z));
        const direction = new THREE.Vector3(-0.4, 0.22, 1).normalize();
        const soleil = new THREE.DirectionalLight(0xfff4e0, 1.6);
        soleil.target.position.copy(centre);
        soleil.position.copy(centre).add(new THREE.Vector3(-1, 2.5, 3));
        scene.add(soleil, soleil.target);

        let temps = enLecture.current ? 0 : IMAGE_FIXE;
        let precedent: number | null = null;
        let image = 0;
        let visible = true;
        const tourne = () => enLecture.current && visible && !document.hidden;
        const boucle = (maintenant: number) => {
          image = 0;
          if (!tourne()) {
            precedent = null;
            return;
          }
          if (precedent !== null) temps += Math.min((maintenant - precedent) / 1000, 0.1);
          precedent = maintenant;
          poser(temps);
          dessiner();
          image = requestAnimationFrame(boucle);
        };
        relancer.current = () => {
          if (tourne() && !image) image = requestAnimationFrame(boucle);
        };
        const reprendre = () => relancer.current();
        document.addEventListener('visibilitychange', reprendre);
        const ecran = new IntersectionObserver(([entree]) => {
          visible = entree.isIntersecting;
          reprendre();
        });
        ecran.observe(element);
        const cadrage = new ResizeObserver(() => {
          const {clientWidth: l, clientHeight: h} = element;
          if (l === 0 || h === 0) return;
          camera.aspect = l / h;
          reculer(vue, coins, centre, direction);
          vue.ajuster();
        });
        cadrage.observe(element);
        poser(temps);
        setEtat(null);
        reprendre();

        nettoyer = () => {
          cancelAnimationFrame(image);
          document.removeEventListener('visibilitychange', reprendre);
          ecran.disconnect();
          cadrage.disconnect();
          vue.nettoyer();
        };
      } catch {
        if (!abandon) setEtat('L’animation n’a pas pu être chargée.');
      }
    })();

    return () => {
      abandon = true;
      relancer.current = () => {};
      nettoyer();
    };
  }, [url]);

  return (
    <div className={styles.animation}>
      <canvas
        ref={canevas}
        className={`${styles.canevas} ${etat ? '' : styles.pret}`}
        role="img"
        aria-label="Un volet du toit s’ouvre puis se referme, et une lesque de foin tombe de sa case dans le bac."
      />
      {etat && <div className={styles.etat}>{etat}</div>}
      {!etat && (
        <button type="button" className={styles.lecture} onClick={() => setLecture((l) => !l)}>
          {lecture ? 'Pause' : 'Lecture'}
        </button>
      )}
    </div>
  );
}

/** `src` : le .glb de la mangeoire sous static/, ex. « /mangeoire/mangeoire.glb ». */
export default function AnimationAccueil({src}: {src: string}): ReactNode {
  const url = useBaseUrl(src);
  return (
    <BrowserOnly fallback={<div className={styles.animation} />}>{() => <Animation url={url} />}</BrowserOnly>
  );
}
