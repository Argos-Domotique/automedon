import {useState, type ReactNode} from 'react';
import Link from '@docusaurus/Link';

import Apercu3D from './Apercu3D';
import stylesApercu from './apercu3D.module.css';
import {useCsv, type Ligne} from './csv';
import type {Donnees} from './scene3D';
import styles from './tableauPieces.module.css';

type Props = {
  /** Chemin du CSV sous static/, ex. « /mangeoire/pieces.csv ». */
  src: string;
  /** La vue 3D du même modèle : chaque pièce s’y voit seule. */
  modele: string;
};

// Valeurs du CSV (modele/mangeoire/chiffrage.py).
const SANS_PRIX = 'sans prix';
const PIECES = 'Pièces';
const QUINCAILLERIE = 'Quincaillerie';
const OUTILLAGE = 'Outillage';
const A_CHOISIR = 'À choisir';
const SOUS_TOTAL = 'Sous-total';
const TOTAL = 'Total';

type Colonne = {cle: string; titre: string; nombre?: boolean; rendu?: (l: Ligne) => ReactNode};

const euros = (valeur: string) => (valeur && valeur !== SANS_PRIX ? `${valeur}\u00a0€` : valeur);

function date(iso: string): string {
  const [a, m, j] = iso.split('-');
  return a && m && j ? `${j}/${m}/${a}` : iso;
}

/** « 4 plaques de 2500 × 1220 mm à 78,93 € », ou la ligne qui porte l’achat. */
function achat(l: Ligne): ReactNode {
  if (l.achete_avec) return `avec «\u00a0${l.achete_avec}\u00a0»`;
  if (!l.quantite_achat) return '';
  const prix = l.prix_unitaire_eur && l.quantite_achat !== '1' ? ` à ${euros(l.prix_unitaire_eur)}` : '';
  return `${l.quantite_achat} ${l.unite_achat}${prix}`;
}

/** La pièce, et en dessous ce qu’il faut en couper. */
function piece(l: Ligne): ReactNode {
  return (
    <>
      <strong>{l.designation}</strong>
      <br />
      <small>
        {l.section}
        {/ mm, \d+ × \d+$/.test(l.section) ? '' : `, longueur ${l.longueur_mm} mm`}
      </small>
    </>
  );
}

function vendeur(l: Ligne): ReactNode {
  if (!l.lien) return l.signalement;
  return (
    <a href={l.lien} target="_blank" rel="noopener noreferrer">
      {l.vendeur}
    </a>
  );
}

/** Le repère d’un article de quincaillerie, qui mène à sa fiche. */
function repere(l: Ligne): ReactNode {
  return (
    <Link to={`/docs/mangeoire/catalogue-de-quincaillerie#fiche-${l.reference}`} title="Voir sa fiche" className={styles.repere}>
      <code>{l.reference}</code>
    </Link>
  );
}

const ARTICLE: Colonne = {cle: 'article', titre: 'Article à acheter'};
const ACHAT: Colonne = {cle: 'achat', titre: 'Achat', rendu: achat};
const MONTANT: Colonne = {cle: 'montant', titre: 'Montant', nombre: true, rendu: (l) => euros(l.montant_eur)};
const LIEN: Colonne = {cle: 'lien', titre: 'Vendeur', rendu: vendeur};
const RELEVE: Colonne = {cle: 'releve', titre: 'Relevé le', nombre: true, rendu: (l) => date(l.date_releve)};

type Partie = {categorie: string; titre: string; colonnes: Colonne[]};

/** Les parties de la liste, dans l’ordre. `voir` ouvre une pièce en 3D. */
function parties(voir: Colonne): Partie[] {
  return [
    {
      categorie: PIECES,
      titre: 'Pièces',
      colonnes: [
        {cle: 'designation', titre: 'Pièce', rendu: piece},
        voir,
        {cle: 'quantite', titre: 'Qté', nombre: true},
        ARTICLE,
        ACHAT,
        MONTANT,
        LIEN,
        RELEVE,
      ],
    },
    {
      categorie: QUINCAILLERIE,
      titre: 'Quincaillerie',
      colonnes: [
        {cle: 'designation', titre: 'Usage'},
        {cle: 'reference', titre: 'Repère', rendu: repere},
        ARTICLE,
        {cle: 'besoin', titre: 'Besoin', nombre: true, rendu: (l) => (l.mesure === 'm' ? `${l.besoin} m` : l.besoin)},
        ACHAT,
        MONTANT,
        LIEN,
        RELEVE,
      ],
    },
    {
      categorie: OUTILLAGE,
      titre: 'Outillage, à part (hors du total)',
      colonnes: [{cle: 'designation', titre: 'Usage'}, ARTICLE, MONTANT, LIEN, RELEVE],
    },
    {
      categorie: A_CHOISIR,
      titre: 'À choisir, sans prix (hors du total)',
      colonnes: [
        {cle: 'article', titre: 'Ce qui reste à choisir'},
        {cle: 'quantite', titre: 'Qté', nombre: true},
        {cle: 'section', titre: 'Place gardée (mm)'},
        voir,
      ],
    },
  ];
}

function Tableau({lignes, colonnes}: {lignes: Ligne[]; colonnes: Colonne[]}): ReactNode {
  return (
    <div className={styles.defilement}>
      <table>
        <thead>
          <tr>
            {colonnes.map((c) => (
              <th key={c.cle}>{c.titre}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {lignes.map((l, i) => (
            <tr key={i} className={l.signalement === SANS_PRIX ? styles.sansPrix : undefined}>
              {colonnes.map((c) => (
                <td key={c.cle} className={c.nombre ? styles.nombre : undefined}>
                  {c.rendu ? c.rendu(l) : l[c.cle]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Les nœuds de la vue 3D qui sont la pièce d’une ligne : même désignation,
 *  section, matériau et longueur (les extras de modele/mangeoire/export.py). */
const estLaPiece = (l: Ligne) => (d: Donnees) =>
  d.designation === l.designation &&
  d.section === l.section &&
  d.materiau === l.materiau &&
  String(d.longueur_mm) === l.longueur_mm;

function FichePiece({l}: {l: Ligne}): ReactNode {
  return (
    <dl className={stylesApercu.fiche}>
      <dt>Groupe</dt>
      <dd>{l.groupe}</dd>
      <dt>Section</dt>
      <dd>{l.section}</dd>
      <dt>Matériau</dt>
      <dd>{l.materiau}</dd>
      <dt>Longueur</dt>
      <dd>{l.longueur_mm} mm</dd>
      <dt>Quantité</dt>
      <dd>{l.quantite}</dd>
    </dl>
  );
}

/**
 * La liste d’achat, lue dans le CSV que génère le modèle : le total (pièces et
 * quincaillerie) daté du relevé de prix le plus ancien, l’outillage à part, puis
 * une partie repliée par catégorie. Une ligne sans prix est surlignée et le
 * total se dit alors partiel ; ce qui reste à choisir est annoncé hors du total.
 */
export default function TableauPieces({src, modele}: Props): ReactNode {
  const lignes = useCsv(src);
  const [ouverte, setOuverte] = useState<Ligne | null>(null);
  if (lignes === 'erreur') return <p>La liste d’achat n’a pas pu être chargée.</p>;
  if (!lignes) return <p>Chargement de la liste d’achat…</p>;

  const total = lignes.find((l) => l.categorie === TOTAL);
  const sousTotal = (categorie: string) =>
    lignes.find((l) => l.categorie === SOUS_TOTAL && l.designation === categorie);
  const outillage = sousTotal(OUTILLAGE);
  const sansPrix = lignes.filter((l) => l.montant_eur === SANS_PRIX);
  const voir: Colonne = {
    cle: 'vue',
    titre: '3D',
    // Les moteurs n’ont pas encore de place dans le modèle.
    rendu: (l) =>
      l.section && (
        <button
          type="button"
          className={stylesApercu.bouton}
          aria-label={`Voir en 3D : ${l.designation}, ${l.section}`}
          onClick={() => setOuverte(l)}>
          Voir
        </button>
      ),
  };
  return (
    <>
      {total && (
        <p className={styles.total}>
          {total.signalement ? 'Total partiel' : 'Total'} : {euros(total.montant_eur)} TTC, pièces et quincaillerie, hors
          livraison. Prix relevés au plus tôt le {date(total.date_releve)}.
          {outillage && <> Outillage, à part : {euros(outillage.montant_eur)} TTC.</>}
        </p>
      )}
      {sansPrix.length > 0 && (
        <p>
          À ajouter, prix non connu : {sansPrix.map((l) => `${l.designation} (${l.quantite ?? l.besoin})`).join(', ')}.
        </p>
      )}
      {parties(voir).map(({categorie, titre, colonnes}) => {
        const partie = lignes.filter((l) => l.categorie === categorie);
        const somme = sousTotal(categorie);
        return (
          <details key={categorie}>
            <summary>
              {titre} : {partie.length} lignes{somme && <>, {euros(somme.montant_eur)}</>}
            </summary>
            <Tableau lignes={partie} colonnes={colonnes} />
          </details>
        );
      })}
      {ouverte && (
        <Apercu3D
          src={modele}
          titre={ouverte.designation}
          garder={estLaPiece(ouverte)}
          onFermer={() => setOuverte(null)}>
          <FichePiece l={ouverte} />
        </Apercu3D>
      )}
    </>
  );
}
