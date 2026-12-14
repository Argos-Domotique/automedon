import {useEffect, useRef, useState, type ReactNode} from 'react';
import BrowserOnly from '@docusaurus/BrowserOnly';
import useBaseUrl from '@docusaurus/useBaseUrl';

import {cadrer, chargerGlb, ouvrirScene} from './scene3D';
import styles from './vue3D.module.css';

/** Un glTF binaire sous static/, ex. « /mangeoire/mangeoire.glb ». */
type Props = {src: string};

// nom : celui du nœud three.js, unique ; libelle : celui du glTF, avec ses
// espaces (le chargeur les remplace par « _ » dans le nom du nœud).
type Groupe = {nom: string; libelle: string; visible: boolean};

/**
 * Vue 3D de la mangeoire, à faire tourner (glisser), zoomer (molette ou deux
 * doigts) et déplacer (clic droit ou deux doigts). Chaque nœud racine du glTF
 * est un groupe (Châssis, Parois, Cases…) que l’on affiche ou masque. Reprise
 * de thyra, sans le choix du préréglage : la mangeoire n’en a qu’un.
 */
function Visionneuse({url}: {url: string}): ReactNode {
  const canevas = useRef<HTMLCanvasElement>(null);
  const racines = useRef(new Map<string, {visible: boolean}>());
  const rendre = useRef<() => void>(() => {});
  const [groupes, setGroupes] = useState<Groupe[]>([]);
  const [etat, setEtat] = useState<string | null>('Chargement de la vue 3D…');

  useEffect(() => {
    const element = canevas.current;
    if (!element) return undefined;
    let abandon = false;
    let nettoyer = () => {};

    (async () => {
      try {
        const vue = await ouvrirScene(element);
        if (abandon) {
          vue.nettoyer();
          return;
        }
        nettoyer = vue.nettoyer;
        const {THREE, scene, dessiner, ajuster} = vue;
        const soleil = new THREE.DirectionalLight(0xfff4e0, 1.6);
        scene.add(soleil, soleil.target);
        rendre.current = dessiner;
        const gltf = await chargerGlb(url);
        if (abandon) return;
        scene.add(gltf.scene);
        const libelle = (n: {name: string}) => {
          const indice = gltf.parser.associations.get(n as never)?.nodes;
          return (indice !== undefined && gltf.parser.json.nodes?.[indice]?.name) || n.name;
        };
        racines.current = new Map(gltf.scene.children.map((n) => [n.name, n]));
        setGroupes(gltf.scene.children.map((n) => ({nom: n.name, libelle: libelle(n), visible: true})));
        // D’assez haut pour voir les cases par le dessus ouvert.
        const {centre, taille} = cadrer(vue, gltf.scene, [0.65, 0.75, 0.85], 1.2);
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
      nettoyer();
    };
  }, [url]);

  const basculer = ({nom, visible}: Groupe) => {
    const noeud = racines.current.get(nom);
    if (noeud) noeud.visible = !visible;
    setGroupes((avant) => avant.map((g) => (g.nom === nom ? {...g, visible: !visible} : g)));
    requestAnimationFrame(() => rendre.current());
  };

  return (
    <div className={`${styles.vue} ${styles.cadre}`}>
      <canvas ref={canevas} className={styles.canevas} aria-label="Vue 3D de la mangeoire" />
      {groupes.length > 0 && (
        <fieldset className={styles.groupes} aria-label="Pièces à afficher">
          {groupes.map((g) => (
            <label key={g.nom}>
              <input type="checkbox" checked={g.visible} onChange={() => basculer(g)} />
              {g.libelle}
            </label>
          ))}
        </fieldset>
      )}
      {etat && <div className={styles.etat}>{etat}</div>}
    </div>
  );
}

export default function Vue3D({src}: Props): ReactNode {
  const url = useBaseUrl(src);
  return (
    <BrowserOnly fallback={<div className={`${styles.vue} ${styles.cadre}`} />}>
      {() => <Visionneuse url={url} />}
    </BrowserOnly>
  );
}
