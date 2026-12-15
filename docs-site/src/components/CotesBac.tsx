import type {ReactNode} from 'react';

import cotes from '@site/static/mangeoire/cotes.json';

import {cm} from './cm';

/** Les hauteurs du bac telles que le modèle les publie : le tableau ne peut
 *  pas contredire la vue 3D. */
export default function CotesBac(): ReactNode {
  const {bac_mm: bac, place_trappe_mm: trappe} = cotes;
  const lignes: [string, string][] = [
    ['Bord du bac, depuis le sol', cm(bac.bord)],
    ['Ouverture pour la tête', cm(bac.ouverture_tete)],
    ['Fond, côté cheval', cm(bac.fond_avant)],
    ['Fond, côté centre', cm(bac.fond_arriere)],
    ['Pente du fond', `environ ${bac.pente_degres}°`],
    ['Place gardée pour chaque trappe', cm(trappe)],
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
