import {useState, type ReactNode} from 'react';
import fiches from '@site/static/mangeoire/catalogue.json';

import Apercu3D from './Apercu3D';
import stylesApercu from './apercu3D.module.css';
import styles from './catalogueQuincaillerie.module.css';

// Les fiches et leurs modèles sont écrits par modele/mangeoire/catalogue.py.
type Fiche = (typeof fiches)[number];

const norme = (f: Fiche) => f.norme || 'Aucune : fiez-vous aux cotes';

function Article({f, onVoir}: {f: Fiche; onVoir: () => void}): ReactNode {
  return (
    <section id={`fiche-${f.reference}`} className={styles.fiche}>
      <header className={styles.entete}>
        <h2 className={styles.titre}>{f.designation}</h2>
        <code>{f.reference}</code>
        <button
          type="button"
          className={stylesApercu.bouton}
          aria-label={`Voir en 3D : ${f.designation}`}
          onClick={onVoir}>
          Voir en 3D
        </button>
      </header>
      <dl className={styles.champs}>
        <dt>Cotes</dt>
        <dd>
          <ul className={styles.cotes}>
            {f.cotes.map((c) => (
              <li key={c.cote}>
                {c.cote} : {c.valeur}
              </li>
            ))}
          </ul>
        </dd>
        <dt>Matière</dt>
        <dd>{f.matiere}</dd>
        <dt>Norme</dt>
        <dd>{norme(f)}</dd>
        <dt>Pour le chercher ailleurs</dt>
        <dd>
          <code>{f.recherche}</code>
        </dd>
        {f.lien && (
          <>
            <dt>Dans la liste d’achat</dt>
            <dd>
              <a href={f.lien} target="_blank" rel="noopener noreferrer">
                {f.article}
              </a>
              , chez {f.vendeur} ({f.unite_achat})
            </dd>
          </>
        )}
      </dl>
    </section>
  );
}

/**
 * Le catalogue de quincaillerie : une fiche par article de la liste d’achat, à
 * l’ancre « #fiche-<repère> » où mène la liste ; « Voir en 3D » ouvre son modèle.
 */
export default function CatalogueQuincaillerie(): ReactNode {
  const [ouverte, setOuverte] = useState<Fiche | null>(null);
  return (
    <>
      {fiches.map((f) => (
        <Article key={f.reference} f={f} onVoir={() => setOuverte(f)} />
      ))}
      {ouverte && (
        <Apercu3D
          src="/mangeoire/catalogue.glb"
          titre={ouverte.designation}
          garder={(d) => d.reference === ouverte.reference}
          onFermer={() => setOuverte(null)}>
          <dl className={stylesApercu.fiche}>
            {[...ouverte.cotes, {cote: 'Matière', valeur: ouverte.matiere}, {cote: 'Norme', valeur: norme(ouverte)}].map(
              (c) => (
                <div key={c.cote}>
                  <dt>{c.cote}</dt>
                  <dd>{c.valeur}</dd>
                </div>
              ),
            )}
          </dl>
        </Apercu3D>
      )}
    </>
  );
}
