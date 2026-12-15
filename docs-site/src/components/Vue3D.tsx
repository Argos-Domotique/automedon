import {useEffect, useRef, useState, type ReactNode} from 'react';
import BrowserOnly from '@docusaurus/BrowserOnly';
import useBaseUrl from '@docusaurus/useBaseUrl';

import {cadrer, chargerGlbUneFois, ouvrirScene} from './scene3D';
import styles from './vue3D.module.css';

/** Un glTF binaire sous static/, ex. « /mangeoire/mangeoire.glb ». */
type Props = {
  src: string;
  /** Pour l’accueil : la vue seule, sans cases à cocher ni bouton, qui laisse
   *  défiler la page tant qu’on ne l’a pas prise en main. */
  seule?: boolean;
};

// nom : celui du nœud three.js, unique ; libelle : celui du glTF, avec ses
// espaces (le chargeur les remplace par « _ » dans le nom du nœud).
type Groupe = {nom: string; libelle: string; visible: boolean};

// Durée de l’ouverture du toit (ms).
const DUREE = 1500;

/**
 * Vue 3D de la mangeoire, à faire tourner (glisser), zoomer (molette ou deux
 * doigts) et déplacer (clic droit ou deux doigts). Chaque nœud racine du glTF
 * est un groupe (Châssis, Parois, Cases…) que l’on affiche ou masque. Les
 * animations du glTF, une par volet, ouvrent et ferment le toit. Reprise
 * de thyra, sans le choix du préréglage : la mangeoire n’en a qu’un.
 */
function Visionneuse({url, seule}: {url: string; seule: boolean}): ReactNode {
  const canevas = useRef<HTMLCanvasElement>(null);
  const racines = useRef(new Map<string, {visible: boolean}>());
  const rendre = useRef<() => void>(() => {});
  // Mène le toit jusqu’à ouvert (1) ou fermé (0).
  const bouger = useRef<(cible: number) => void>(() => {});
  const [ouvert, setOuvert] = useState(false);
  const [groupes, setGroupes] = useState<Groupe[]>([]);
  const [etat, setEtat] = useState<string | null>('Chargement de la vue 3D…');

  useEffect(() => {
    const element = canevas.current;
    if (!element) return undefined;
    let abandon = false;
    let nettoyer = () => {};
    let image = 0;

    (async () => {
      try {
        const vue = await ouvrirScene(element);
        if (abandon) {
          vue.nettoyer();
          return;
        }
        nettoyer = vue.nettoyer;
        const {THREE, scene, controles, dessiner, ajuster} = vue;
        if (seule) {
          // La molette ne zoome qu’après un clic sur la vue, et un doigt qui
          // monte ou descend fait défiler la page.
          controles.enableZoom = false;
          element.style.touchAction = 'pan-y';
          element.addEventListener('pointerdown', () => {
            controles.enableZoom = true;
          });
          element.addEventListener('pointerleave', () => {
            controles.enableZoom = false;
          });
        }
        const soleil = new THREE.DirectionalLight(0xfff4e0, 1.6);
        scene.add(soleil, soleil.target);
        rendre.current = dessiner;
        const gltf = await chargerGlbUneFois(url);
        if (abandon) return;
        // Une copie : le fichier chargé sert aussi à l’animation de l’accueil.
        const mangeoire = gltf.scene.clone(true);
        scene.add(mangeoire);
        const libelle = (n: {name: string}) => {
          const indice = gltf.parser.associations.get(n as never)?.nodes;
          return (indice !== undefined && gltf.parser.json.nodes?.[indice]?.name) || n.name;
        };
        racines.current = new Map(mangeoire.children.map((n) => [n.name, n]));
        setGroupes(gltf.scene.children.map((n) => ({nom: n.name, libelle: libelle(n), visible: true})));
        const melangeur = new THREE.AnimationMixer(mangeoire);
        const volets = gltf.animations.map((animation) => melangeur.clipAction(animation).play());
        let ouverture = 0;
        const poser = (valeur: number) => {
          ouverture = valeur;
          volets.forEach((volet) => {
            volet.time = valeur * volet.getClip().duration;
          });
          melangeur.update(0);
        };
        bouger.current = (cible) => {
          cancelAnimationFrame(image);
          const depart = ouverture;
          const duree = window.matchMedia('(prefers-reduced-motion: reduce)').matches
            ? 0
            : DUREE * Math.abs(cible - depart);
          const debut = performance.now();
          const avancer = () => {
            const part = duree ? Math.min(1, Math.max(0, (performance.now() - debut) / duree)) : 1;
            poser(depart + (cible - depart) * part);
            dessiner();
            if (part < 1) image = requestAnimationFrame(avancer);
          };
          avancer();
        };
        // Cadrée toit ouvert, pour que les volets ne sortent pas de la vue, et
        // d’assez haut pour voir alors les cases.
        poser(1);
        const {centre, taille} = cadrer(vue, mangeoire, [0.65, 0.75, 0.85], 1.1);
        poser(0);
        soleil.target.position.copy(centre);
        soleil.position.copy(centre).add(new THREE.Vector3(0.3, 1, 0.9).multiplyScalar(taille));
        setEtat(null);
        ajuster();
      } catch {
        if (!abandon) setEtat('La vue 3D n’a pas pu être chargée.');
      }
    })();

    return () => {
      abandon = true;
      cancelAnimationFrame(image);
      nettoyer();
    };
  }, [url, seule]);

  const basculer = ({nom, visible}: Groupe) => {
    const noeud = racines.current.get(nom);
    if (noeud) noeud.visible = !visible;
    setGroupes((avant) => avant.map((g) => (g.nom === nom ? {...g, visible: !visible} : g)));
    requestAnimationFrame(() => rendre.current());
  };

  const basculerToit = () => {
    bouger.current(ouvert ? 0 : 1);
    setOuvert(!ouvert);
  };

  return (
    <div className={`${styles.vue} ${styles.cadre}`}>
      <canvas ref={canevas} className={styles.canevas} aria-label="Vue 3D de la mangeoire" />
      {!seule && groupes.length > 0 && (
        <fieldset className={styles.groupes} aria-label="Pièces à afficher">
          {groupes.map((g) => (
            <label key={g.nom}>
              <input type="checkbox" checked={g.visible} onChange={() => basculer(g)} />
              {g.libelle}
            </label>
          ))}
        </fieldset>
      )}
      {!seule && groupes.length > 0 && (
        <button type="button" className={`button button--primary ${styles.toit}`} onClick={basculerToit}>
          {ouvert ? 'Fermer le toit' : 'Ouvrir le toit'}
        </button>
      )}
      {etat && <div className={styles.etat}>{etat}</div>}
    </div>
  );
}

export default function Vue3D({src, seule = false}: Props): ReactNode {
  const url = useBaseUrl(src);
  return (
    <BrowserOnly fallback={<div className={`${styles.vue} ${styles.cadre}`} />}>
      {() => <Visionneuse url={url} seule={seule} />}
    </BrowserOnly>
  );
}
