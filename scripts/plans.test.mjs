// Un plan s’agrandit depuis la page Plans, et son PDF se télécharge.
// (cd docs-site && npm run build) && node --test scripts/plans.test.mjs
// Navigateur : npx playwright install chromium, ou CHROMIUM=<exécutable déjà présent>.
import assert from 'node:assert/strict';
import {after, before, test} from 'node:test';

import {ouvrirSite} from './site-servi.mjs';

let site;
let page;
const erreurs = [];

before(async () => {
  site = await ouvrirSite();
  page = await site.navigateur.newPage();
  page.on('pageerror', (e) => erreurs.push(e.message));
  await page.goto(`${site.adresse}/docs/mangeoire/plans`);
});

after(() => site?.fermer());

test('chaque aperçu s’affiche et son PDF se télécharge', async () => {
  const plans = page.locator('figure');
  assert.equal(await plans.count(), 8);
  for (const plan of await plans.all()) {
    await plan.scrollIntoViewIfNeeded();
    const image = plan.getByRole('img');
    await image.evaluate((img) => img.decode());
    const {width, height} = await image.boundingBox();
    assert.ok(width > 300 && Math.abs(width / height - 420 / 297) < 0.02, `${width} × ${height}`);
    const pdf = await page.request.get(await plan.getByRole('link', {name: 'Ouvrir le PDF'}).evaluate((a) => a.href));
    assert.equal((await pdf.body()).subarray(0, 5).toString(), '%PDF-');
  }
});

test('un clic agrandit le plan, jusqu’à trois fois, et Échap le referme', async () => {
  await page.locator('figure').first().getByTitle('Agrandir le plan').click();
  const fenetre = page.getByRole('dialog', {name: '1/8 Ensemble'});
  const largeur = async () => (await fenetre.getByRole('img').boundingBox()).width;
  const simple = await largeur();
  await fenetre.getByRole('button', {name: '× 3'}).click();
  assert.ok(Math.abs((await largeur()) / simple - 3) < 0.05);
  await page.keyboard.press('Escape');
  await fenetre.waitFor({state: 'detached'});
  assert.deepEqual(erreurs, []);
});
