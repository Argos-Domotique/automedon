/** Des millimètres du modèle en centimètres lisibles. Espace insécable : le
 *  nombre ne se sépare pas de son unité. */
export const cm = (mm: number): string => `${(mm / 10).toLocaleString('fr-FR')} cm`;
