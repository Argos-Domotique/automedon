// La Liste d’achat se lit et chaque pièce s’y voit en 3D depuis sa ligne.
// (cd docs-site && npm run build) && node --test scripts/liste-achat.test.mjs
// Navigateur : npx playwright install chromium, ou CHROMIUM=<exécutable déjà présent>.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {after, before, test} from 'node:test';

import {ouvrirSite} from './site-servi.mjs';

let site;
let page;
const erreurs = [];

before(async () => {
  site = await ouvrirSite();
  page = await site.navigateur.newPage();
  page.on('pageerror', (e) => erreurs.push(e.message));
  await page.goto(`${site.adresse}/docs/mangeoire/liste-des-pieces`);
  await page.getByText(/^Total/).first().waitFor();
});

after(() => site?.fermer());

const partie = (nom) => page.locator('details', {has: page.locator('summary', {hasText: nom})});
const deplier = async (nom) => {
  const bloc = partie(nom);
  if ((await bloc.getAttribute('open')) === null) await bloc.locator('summary').click();
  return bloc;
};

test('le total est partiel, daté, et nomme ce qui n’a pas de prix', async () => {
  const lu = await page.locator('main').innerText();
  assert.match(lu, /Total partiel : \d+,\d\d\s€ TTC.*relevés au plus tôt le \d\d\/\d\d\/\d{4}/);
  assert.match(lu, /prix non connu : Fusée pivotante \(2\)/);
});

test('les quatre parties sont là, chaque ligne achetée mène à son vendeur', async () => {
  const titres = await page.locator('summary').allInnerTexts();
  assert.deepEqual(titres.map((t) => t.split(/ ?[:,]/)[0]), ['Pièces', 'Quincaillerie', 'Outillage', 'À choisir']);
  for (const nom of ['Pièces', 'Quincaillerie', 'Outillage']) {
    const lignes = (await deplier(nom)).locator('tbody tr');
    const sansLien = (await lignes.filter({hasNot: page.locator('a[href^="https://"]')}).allInnerTexts());
    assert.ok((await lignes.count()) > 10, nom);
    assert.ok(sansLien.every((l) => l.includes('Fusée pivotante')), sansLien.join('\n'));
  }
  assert.doesNotMatch(await (await deplier('À choisir')).innerText(), /€/);
});

test('chaque pièce s’ouvre en 3D depuis sa ligne, avec une image à elle', async () => {
  const lignes = (await deplier('Pièces')).locator('tbody tr');
  const boutons = lignes.getByRole('button', {name: /^Voir en 3D/});
  assert.equal(await boutons.count(), await lignes.count());
  const images = new Set();
  for (const nom of ['Longeron', 'Pneu', 'Fond du bac']) {
    await lignes.getByRole('button', {name: new RegExp(`^Voir en 3D : ${nom},`)}).click();
    const fenetre = page.getByRole('dialog', {name: nom});
    await fenetre.locator('dl').waitFor();
    await fenetre.getByText('Chargement de la vue 3D…').waitFor({state: 'detached'});
    assert.doesNotMatch(await fenetre.innerText(), /Rien à montrer|n’a pas pu/);
    images.add(createHash('sha256').update(await fenetre.locator('canvas').screenshot()).digest('hex'));
    await fenetre.getByRole('button', {name: 'Fermer'}).click();
    await fenetre.waitFor({state: 'detached'});
  }
  assert.equal(images.size, 3);
  assert.deepEqual(erreurs, []);
});
