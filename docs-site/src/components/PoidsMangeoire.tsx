import type {ReactNode} from 'react';

import cotes from '@site/static/mangeoire/cotes.json';

// Espace insécable : le nombre ne se sépare pas de son unité.
const kg = (valeur: number): string => `${valeur} kg`;

/** Le poids tel que le modèle le calcule : le tableau ne peut pas contredire
 *  la mangeoire dessinée. */
export default function PoidsMangeoire(): ReactNode {
  const {poids_kg: poids} = cotes;
  const lignes: [string, string][] = [
    ['Poids à vide', `environ ${kg(poids.vide)}`],
    [`Poids chargé, avec ses ${cotes.cases} lesques`, `environ ${kg(poids.charge)}`],
    ['Poids à ne pas dépasser, foin compris', kg(poids.maxi)],
    ['Charge que portent les quatre roues', `${kg(poids.roues_admissible)}, soit ${poids.roues_marge_pourcent} % de marge`],
  ];
  return (
    <table>
      <thead>
        <tr>
          <th>Poids</th>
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
