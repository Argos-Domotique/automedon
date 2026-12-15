import {useEffect, useRef, useState, type ReactNode} from 'react';
import useBaseUrl from '@docusaurus/useBaseUrl';
import styles from './apercusPlans.module.css';

// Une planche par fichier « plan-<clé> », en SVG pour l’aperçu et en PDF pour
// imprimer. La liste suit PLANCHES (modele/mangeoire/planches.py) ;
// scripts/site-publie.test.mjs le vérifie.
const PLANCHES = [
  {cle: '1-ensemble', titre: 'Ensemble'},
  {cle: '2-structure', titre: 'Structure'},
  {cle: '3-cases', titre: 'Cases et cloisons'},
  {cle: '4-bacs', titre: 'Bacs'},
  {cle: '5-toit', titre: 'Toit'},
  {cle: '6-ferrures-du-toit', titre: 'Ferrures du toit'},
  {cle: '7-chassis', titre: 'Châssis et roues'},
  {cle: '8-direction', titre: 'Direction et timon'},
];

const ZOOMS = [1, 2, 3];

type Plan = {titre: string; apercu: string; pdf: string};

function Agrandi({plan, onFermer}: {plan: Plan; onFermer: () => void}): ReactNode {
  const fenetre = useRef<HTMLDialogElement>(null);
  const [zoom, setZoom] = useState(1);
  useEffect(() => {
    const dialogue = fenetre.current;
    if (dialogue && !dialogue.open) dialogue.showModal();
  }, []);
  return (
    <dialog
      ref={fenetre}
      className={styles.fenetre}
      aria-label={plan.titre}
      onClose={onFermer}
      onClick={(e) => e.target === e.currentTarget && onFermer()}>
      <header className={styles.entete}>
        <h3 className={styles.titre}>{plan.titre}</h3>
        <div className={styles.outils}>
          {ZOOMS.map((z) => (
            <button
              key={z}
              type="button"
              className={styles.bouton}
              aria-pressed={zoom === z}
              onClick={() => setZoom(z)}>
              {`× ${z}`}
            </button>
          ))}
          <a className={styles.bouton} href={plan.pdf} target="_blank" rel="noopener">
            PDF
          </a>
          <button type="button" className={styles.fermer} aria-label="Fermer" onClick={onFermer}>
            ×
          </button>
        </div>
      </header>
      <div className={styles.defilement}>
        <img src={plan.apercu} alt={plan.titre} style={{width: `${zoom * 100}%`}} className={styles.agrandi} />
      </div>
    </dialog>
  );
}

function Apercu({plan}: {plan: Plan}): ReactNode {
  const [ouvert, setOuvert] = useState(false);
  return (
    <figure className={styles.plan}>
      <button
        type="button"
        className={styles.vignette}
        title="Agrandir le plan"
        onClick={() => setOuvert(true)}>
        <img src={plan.apercu} alt={plan.titre} loading="lazy" />
      </button>
      <figcaption className={styles.legende}>
        <strong>{plan.titre}</strong>
        <span className={styles.liens}>
          <button type="button" className={styles.bouton} onClick={() => setOuvert(true)}>
            Agrandir
          </button>
          <a className={styles.bouton} href={plan.pdf} target="_blank" rel="noopener">
            Ouvrir le PDF
          </a>
        </span>
      </figcaption>
      {ouvert && <Agrandi plan={plan} onFermer={() => setOuvert(false)} />}
    </figure>
  );
}

/**
 * Les plans A3, chacun en aperçu dans la page : un clic l’agrandit (à la
 * largeur de l’écran, × 2, × 3), le lien ouvre son PDF.
 */
export default function ApercusPlans(): ReactNode {
  const base = useBaseUrl('/mangeoire/');
  return (
    <div className={styles.plans}>
      {PLANCHES.map(({cle, titre}, i) => (
        <Apercu
          key={cle}
          plan={{
            titre: `${i + 1}/${PLANCHES.length} ${titre}`,
            apercu: `${base}plan-${cle}.svg`,
            pdf: `${base}plan-${cle}.pdf`,
          }}
        />
      ))}
    </div>
  );
}
