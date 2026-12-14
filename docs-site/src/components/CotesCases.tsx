import type {ReactNode} from 'react';

import cotes from '@site/static/mangeoire/cotes.json';

// Espace insécable : le nombre ne se sépare pas de son unité.
const cm = (mm: number) => `${(mm / 10).toLocaleString('fr-FR')}\u00a0cm`;

/** Les cotes des cases et le jeu autour de la lesque, tels que le modèle les
 *  publie : le tableau ne peut pas contredire la vue 3D. */
export default function CotesCases(): ReactNode {
  const {case_mm: place, lesque_mm: lesque, jeu_mm: jeu} = cotes;
  const lignes: [string, number, number, number][] = [
    ['Épaisseur', place.largeur, lesque.epaisseur, jeu.epaisseur],
    ['Longueur', place.longueur, lesque.longueur, jeu.longueur],
    ['Hauteur', place.hauteur, lesque.hauteur, jeu.hauteur],
  ];
  return (
    <>
      <p>
        La mangeoire a {cotes.cases} cases, {cotes.cases_par_face} par face, une tous
        les {cm(cotes.pas_case_mm)}. Une fois la cloison de {cm(cotes.cloison_mm)} déduite, il
        reste {cm(jeu.epaisseur)} de jeu dans l’épaisseur de la lesque.
      </p>
      <table>
        <thead>
          <tr>
            <th />
            <th>Place dans la case</th>
            <th>Lesque{cotes.lesque_a_mesurer && ' (à mesurer)'}</th>
            <th>Jeu</th>
          </tr>
        </thead>
        <tbody>
          {lignes.map(([nom, ...valeurs]) => (
            <tr key={nom}>
              <th scope="row">{nom}</th>
              {valeurs.map((v, i) => (
                <td key={i}>{cm(v)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
