import type {ReactNode} from 'react';
import Link from '@docusaurus/Link';
import Layout from '@theme/Layout';
import Heading from '@theme/Heading';

import AnimationAccueil from '../components/AnimationAccueil';
import Vue3D from '../components/Vue3D';
import styles from './accueil.module.css';

const MODELE = '/mangeoire/mangeoire.glb';

export default function Home(): ReactNode {
  return (
    <Layout
      title="Accueil"
      description="Automedon, une mangeoire à foin automatique sur roues pour des chevaux au pré, à construire soi-même.">
      <main className={`container margin-vert--lg ${styles.page}`}>
        <AnimationAccueil src={MODELE} />
        <div className={styles.titre}>
          <Heading as="h1">Automedon</Heading>
          <p className={styles.chapeau}>
            Une mangeoire à foin automatique sur roues, à construire soi-même : matin et soir, elle
            fait tomber une lesque par cheval.
          </p>
        </div>
        <Vue3D src={MODELE} seule />
        <p>
          <Link to="/docs/mangeoire/vue-3d">La page Vue 3D</Link>
        </p>
      </main>
    </Layout>
  );
}
