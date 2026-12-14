import type {ReactNode} from 'react';
import Link from '@docusaurus/Link';
import Layout from '@theme/Layout';
import Heading from '@theme/Heading';

import styles from './accueil.module.css';

export default function Home(): ReactNode {
  return (
    <Layout
      title="Accueil"
      description="Automedon, une mangeoire à foin automatique sur roues pour des chevaux au pré, à construire soi-même.">
      <main className={`container margin-vert--lg ${styles.page}`}>
        <div className={styles.titre}>
          <Heading as="h1">Automedon</Heading>
          <p className={styles.chapeau}>
            Une mangeoire à foin automatique sur roues, à construire soi-même : matin et soir, elle
            fait tomber une lesque par cheval.
          </p>
          <p className={styles.actions}>
            <Link className="button button--primary button--lg" to="/docs/mangeoire/presentation">
              Découvrir la mangeoire
            </Link>
          </p>
        </div>
      </main>
    </Layout>
  );
}
