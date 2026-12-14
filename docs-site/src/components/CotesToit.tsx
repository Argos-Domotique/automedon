import type {ReactNode} from 'react';

import cotes from '@site/static/mangeoire/cotes.json';

import {cm} from './cm';

type Place = {longueur: number; largeur: number; hauteur: number};

const place = ({longueur, largeur, hauteur}: Place): string =>
  `${[longueur, largeur, hauteur].map((mm) => (mm / 10).toLocaleString('fr-FR')).join(' × ')} cm`;

/** Les cotes du toit et des places de l’énergie telles que le modèle les
 *  publie : le tableau ne peut pas contredire la vue 3D. */
export default function CotesToit(): ReactNode {
  const {toit_mm: toit, places_energie_mm: places} = cotes;
  const lignes: [string, string][] = [
    ['Hauteur, toit fermé', cm(toit.sommet)],
    ['Hauteur, volets ouverts', cm(toit.ouvert)],
    ['Pente des volets', `environ ${toit.pente_degres}°`],
    ['Place gardée pour le panneau solaire', place(places.panneau)],
    ['Place gardée pour la batterie', place(places.batterie)],
    ['Place gardée pour le boîtier', place(places.boitier)],
  ];
  return (
    <table>
      <thead>
        <tr>
          <th>Cote</th>
          <th>Valeur</th>
        </tr>
      </thead>
      <tbody>
        {lignes.map(([nom, valeur]) => (
          <tr key={nom}>
            <th scope="row">{nom}</th>
            <td>{valeur}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
