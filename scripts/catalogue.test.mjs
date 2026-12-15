// Le repère d’un article mène à sa fiche, et chaque article se voit en 3D.
// (cd docs-site && npm run build) && node --test scripts/catalogue.test.mjs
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
});

after(() => site?.fermer());

test('dans la liste d’achat, le repère de chaque article de quincaillerie mène à sa fiche', async () => {
  await page.goto(`${site.adresse}/docs/mangeoire/liste-des-pieces`);
  const partie = page.locator('details', {has: page.locator('summary', {hasText: 'Quincaillerie'})});
  await partie.locator('summary').click();
  const reperes = partie.locator('tbody tr a[href*="/catalogue-de-quincaillerie#fiche-"]');
  assert.equal(await reperes.count(), await partie.locator('tbody tr').count());
  const ancres = await reperes.evaluateAll((liens) => liens.map((a) => decodeURIComponent(a.hash.slice(1))));

  await partie.getByRole('link', {name: 'GOUPILLE-BETA-2,5'}).click();
  const fiche = page.locator('[id="fiche-GOUPILLE-BETA-2,5"]');
  await fiche.waitFor();
  await page.waitForFunction((id) => {
    const {top, bottom} = document.getElementById(id).getBoundingClientRect();
    return top >= 0 && bottom <= window.innerHeight;
  }, 'fiche-GOUPILLE-BETA-2,5');
  for (const ancre of ancres) assert.equal(await page.locator(`[id="${ancre}"]`).count(), 1, ancre);
});

test('chaque article s’ouvre en 3D depuis sa fiche, avec une image à lui', async () => {
  await page.goto(`${site.adresse}/docs/mangeoire/catalogue-de-quincaillerie`);
  const fiches = page.locator('section[id^="fiche-"]');
  const nombre = await fiches.count();
  assert.ok(nombre > 10);
  const images = new Set();
  for (let i = 0; i < nombre; i++) {
    const titre = await fiches.nth(i).getByRole('heading').innerText();
    await fiches.nth(i).getByRole('button', {name: /^Voir en 3D/}).click();
    const fenetre = page.getByRole('dialog', {name: titre});
    await fenetre.getByText('Chargement de la vue 3D…').waitFor({state: 'detached'});
    assert.doesNotMatch(await fenetre.innerText(), /Rien à montrer|n’a pas pu/, titre);
    const image = await fenetre.locator('canvas').screenshot(
      process.env.CAPTURES ? {path: `${process.env.CAPTURES}/${i}.png`} : {});
    images.add(createHash('sha256').update(image).digest('hex'));
    await fenetre.getByRole('button', {name: 'Fermer'}).click();
    await fenetre.waitFor({state: 'detached'});
  }
  assert.equal(images.size, nombre);
  assert.deepEqual(erreurs, []);
});
