// Ce que le site construit montre au propriétaire.
// (cd docs-site && npm run build) && node --test scripts/site-publie.test.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {test} from 'node:test';
import {fileURLToPath} from 'node:url';

const DEPOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const BUILD = path.join(DEPOT, 'docs-site/build');
// Retirées du site, gardées dans le dépôt : les outils du projet s’en servent.
const RETIREES = ['features', 'changelog', 'feuille-de-route', 'bugs', 'adr'];

const page = (chemin) => fs.readFileSync(path.join(BUILD, chemin, 'index.html'), 'utf8');

/** Texte lu à l’écran, sans balises ni variantes d’espaces. */
function texte(html) {
  return html
    .replace(/<(script|style)\b[\s\S]*?<\/\1>/g, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&#x27;|&#39;/g, '’')
    .replace(/&nbsp;|\u00a0/g, ' ')
    .replace(/\s+/g, ' ');
}

/** Contenu propre à la page, hors menu et pied de page. */
const principal = (html) => html.match(/<main[\s\S]*<\/main>/)[0];

/** Chemins des pages publiées, lus dans le plan du site. */
function pagesPubliees() {
  const plan = fs.readFileSync(path.join(BUILD, 'sitemap.xml'), 'utf8');
  return [...plan.matchAll(/<loc>https:\/\/[^/]+\/automedon\/([^<]*)<\/loc>/g)].map((m) => m[1]).sort();
}

test('le menu montre Accueil, La mangeoire, Glossaire et GitHub, et rien d’autre', () => {
  const menu = page('').match(/<nav[^>]*class="[^"]*navbar[\s\S]*?<\/nav>/)[0];
  const entrees = [...menu.matchAll(/<a[^>]*class="[^"]*navbar__link[^"]*"[^>]*>([\s\S]*?)<\/a>/g)];
  assert.deepEqual(entrees.map((m) => texte(m[1]).trim()), ['Accueil', 'La mangeoire', 'Glossaire', 'GitHub']);
});

test('le site ne publie que l’accueil, La mangeoire et le glossaire', () => {
  const autres = pagesPubliees().filter((p) => !/^$|^docs\/glossaire$|^docs\/mangeoire\//.test(p));
  assert.deepEqual(autres, []);
  assert.ok(pagesPubliees().includes('docs/mangeoire/presentation'));
  for (const dossier of RETIREES) {
    assert.ok(!fs.existsSync(path.join(BUILD, 'docs', dossier)), dossier);
  }
});

test('les fichiers des pages retirées restent dans le dépôt', () => {
  for (const dossier of RETIREES) {
    const pages = fs.readdirSync(path.join(DEPOT, 'docs', dossier)).filter((f) => /\.mdx?$/.test(f));
    assert.ok(pages.length > 0, dossier);
  }
});

test('l’accueil tient en une animation, un titre, une phrase, la vue 3D et un lien vers sa page', () => {
  const accueil = principal(page(''));
  assert.match(texte(accueil), /^ *Automedon [^.]+\. La page Vue 3D *$/);
  assert.equal(accueil.match(/<h[1-6]/g).length, 1);
  assert.deepEqual([...accueil.matchAll(/href="([^"]+)"/g)].map((m) => m[1]), ['/automedon/docs/mangeoire/vue-3d']);
});

test('la Présentation donne les dimensions, la réserve et les chevaux prévus', () => {
  const lu = texte(principal(page('docs/mangeoire/presentation')));
  for (const attendu of [/1,50 × 1,50 m/, /1,80 m/, /24 lesques/, /1,35 à 1,70 m au garrot/, /jusqu’à 900 kg/]) {
    assert.match(lu, attendu);
  }
  const nonGarantis = lu.match(/[^.]*pas garanti[^.]*\./i)?.[0] ?? '';
  for (const cheval of [/poneys/i, /poulains/i, /très grands chevaux de trait/i]) {
    assert.match(nonGarantis, cheval);
  }
});

test('la Présentation dit ses limites : rien de construit, visite quotidienne, ration à compléter', () => {
  const lu = texte(principal(page('docs/mangeoire/presentation')));
  assert.match(lu, /rien n’est encore construit/i);
  assert.match(lu, /visite quotidienne/i);
  assert.match(lu, /deux lesques par jour ne suffisent pas forcément[^.]*sans herbe/i);
});

test('la Présentation donne le poids à vide et chargé, et dit comment la déplacer', () => {
  const lu = texte(principal(page('docs/mangeoire/presentation')));
  const {poids_kg: poids} = JSON.parse(fs.readFileSync(path.join(BUILD, 'mangeoire/cotes.json'), 'utf8'));
  assert.ok(poids.vide < poids.charge && poids.charge <= 350);
  assert.ok(lu.includes(`Poids à vide environ ${poids.vide} kg`), lu);
  assert.ok(lu.includes(`Poids chargé, avec ses 24 lesques environ ${poids.charge} kg`), lu);
  assert.ok(lu.includes(`${poids.roues_admissible} kg, soit ${poids.roues_marge_pourcent} % de marge`), lu);
  assert.match(lu, /plutôt vide, à 2 ou 3, sur un pré plat et sec/);
});

test('la page Vue 3D décrit chaque groupe du modèle et donne le jeu réel autour de la lesque', () => {
  const html = principal(page('docs/mangeoire/vue-3d'));
  const lu = texte(html);
  const octets = fs.readFileSync(path.join(BUILD, 'mangeoire/mangeoire.glb'));
  const gltf = JSON.parse(octets.subarray(20, 20 + octets.readUInt32LE(12)).toString('utf8'));
  const groupes = gltf.scenes[0].nodes.map((n) => gltf.nodes[n].name);
  const decrits = [...html.matchAll(/<tr[^>]*><td[^>]*>([\s\S]*?)<\/td>/g)].map((m) => texte(m[1]).trim());
  assert.deepEqual(decrits, groupes);
  const jeu = gltf.scenes[0].extras.jeu_mm.epaisseur / 10;
  assert.ok(lu.includes(`reste ${String(jeu).replace('.', ',')} cm de jeu`), lu);
  assert.match(lu, /Lesque \(à mesurer\)/);
});

test('la page Vue 3D donne les hauteurs du bac et la place de la trappe', () => {
  const lu = texte(principal(page('docs/mangeoire/vue-3d')));
  for (const attendu of [/Bord du bac, depuis le sol 62 cm/, /Ouverture pour la tête 51 cm/,
    /Fond, côté cheval 52 cm/, /Fond, côté centre 77 cm/, /Place gardée pour chaque trappe 15 cm/]) {
    assert.match(lu, attendu);
  }
});

test('la page Vue 3D donne les hauteurs du toit et les places de l’énergie', () => {
  const lu = texte(principal(page('docs/mangeoire/vue-3d')));
  for (const attendu of [/Hauteur, toit fermé 180 cm/, /Hauteur, volets ouverts 231,4 cm/,
    /panneau solaire 36 × 36 × 3 cm/, /batterie 28 × 18 × 23 cm/, /boîtier 28 × 18 × 23 cm/]) {
    assert.match(lu, attendu);
  }
});

test('la page Plans montre l’aperçu de chaque planche et donne son PDF', () => {
  const html = principal(page('docs/mangeoire/plans'));
  const cles = fs.readdirSync(path.join(BUILD, 'mangeoire')).map((f) => f.match(/^plan-(.+)\.pdf$/)?.[1])
    .filter(Boolean).sort();
  assert.equal(cles.length, 8);
  const lus = (motif) => [...html.matchAll(motif)].map((m) => m[1]);
  assert.deepEqual(lus(/<img[^>]*src="\/automedon\/mangeoire\/plan-([^"]+)\.svg"/g), cles);
  assert.deepEqual(lus(/<a[^>]*href="\/automedon\/mangeoire\/plan-([^"]+)\.pdf"/g), cles);
  const titres = lus(/<figcaption[^>]*><strong>([^<]+)<\/strong>/g);
  for (const [i, cle] of cles.entries()) {
    const svg = fs.readFileSync(path.join(BUILD, `mangeoire/plan-${cle}.svg`), 'utf8');
    const [reference, ...titre] = titres[i].split(' ');
    for (const attendu of [reference, titre.join(' ')]) assert.ok(svg.includes(`>${attendu}</text>`), attendu);
  }
});

test('la Liste d’achat se télécharge en CSV et dit ce qui reste hors du total', () => {
  const html = principal(page('docs/mangeoire/liste-des-pieces'));
  const lien = html.match(/href="\/automedon\/(mangeoire\/[^"]+\.csv)"/)[1];
  assert.match(fs.readFileSync(path.join(BUILD, lien), 'utf8'), /^categorie;/);
  const horsTotal = texte(html).match(/Ce qui n’est pas dans le total.*?À vérifier avant de commander/)[0];
  for (const attendu of [/trappes/, /moteurs/, /panneau solaire/, /batterie/, /boîtier/, /outils/]) {
    assert.match(horsTotal, attendu);
  }
});

test('le catalogue donne une fiche complète par article de quincaillerie de la liste', () => {
  const html = principal(page('docs/mangeoire/catalogue-de-quincaillerie'));
  const liste = fs.readFileSync(path.join(BUILD, 'mangeoire/pieces.csv'), 'utf8').split('\n')
    .map((l) => l.split(';')).filter((l) => l[0] === 'Quincaillerie').map((l) => l[11]);
  assert.ok(liste.length > 10);
  const fiches = new Map([...html.matchAll(/<section id="fiche-([^"]+)"[\s\S]*?<\/section>/g)].map((m) => [m[1], texte(m[0])]));
  assert.deepEqual([...fiches.keys()], liste);
  for (const [reference, lu] of fiches) {
    for (const attendu of [/Cotes/, /Matière/, /Norme/, /Pour le chercher ailleurs/]) assert.match(lu, attendu, reference);
  }
  assert.match(fiches.get('ECROU-FREIN-M10'), /Norme DIN 985/);
  assert.match(fiches.get('HUILE-DE-LIN'), /Norme Aucune/);
});
