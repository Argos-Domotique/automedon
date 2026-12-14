// La Vue 3D se manipule à la souris et au doigt, masque chaque groupe et ouvre le toit.
// (cd docs-site && npm run build) && node --test scripts/vue-3d.test.mjs
// Navigateur : npx playwright install chromium, ou CHROMIUM=<exécutable déjà présent>.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import {createRequire} from 'node:module';
import path from 'node:path';
import {after, before, test} from 'node:test';
import {fileURLToPath} from 'node:url';

const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../docs-site');
const BUILD = path.join(SITE, 'build');
const {chromium, devices} = createRequire(path.join(SITE, 'package.json'))('playwright');
const TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml'};

let serveur;
let navigateur;
let adresse;

before(async () => {
  serveur = http.createServer((requete, reponse) => {
    const chemin = decodeURIComponent(new URL(requete.url, 'http://x').pathname).replace(/^\/automedon/, '');
    const fichier = [chemin, `${chemin}/index.html`]
      .map((c) => path.join(BUILD, c))
      .find((f) => f.startsWith(BUILD) && fs.statSync(f, {throwIfNoEntry: false})?.isFile());
    if (!fichier) return reponse.writeHead(404).end();
    reponse.writeHead(200, {'Content-Type': TYPES[path.extname(fichier)] ?? 'application/octet-stream'});
    return fs.createReadStream(fichier).pipe(reponse);
  });
  await new Promise((pret) => serveur.listen(0, '127.0.0.1', pret));
  adresse = `http://127.0.0.1:${serveur.address().port}/automedon/docs/mangeoire/vue-3d`;
  navigateur = await chromium.launch({executablePath: process.env.CHROMIUM, args: ['--enable-unsafe-swiftshader']});
});

after(async () => {
  await navigateur?.close();
  serveur?.close();
});

async function ouvrir(options = {}) {
  const contexte = await navigateur.newContext(options);
  const page = await contexte.newPage();
  const erreurs = [];
  page.on('pageerror', (e) => erreurs.push(e.message));
  await page.goto(adresse);
  await page.getByRole('checkbox').first().waitFor();
  const canevas = page.locator('canvas');
  await canevas.scrollIntoViewIfNeeded();
  /** Empreinte de ce que montre la vue, cases à cocher cachées, une fois l’image stable. */
  const image = async () => {
    await page.waitForTimeout(300);
    const png = await canevas.screenshot({mask: [page.locator('fieldset'), page.getByRole('button', {name: /le toit$/})]});
    return createHash('sha256').update(png).digest('hex');
  };
  return {page, contexte, canevas, image, erreurs};
}

test('à la souris : glisser tourne la vue, la molette zoome', async () => {
  const {page, canevas, image, erreurs} = await ouvrir();
  const {x, y, width, height} = await canevas.boundingBox();
  const [cx, cy] = [x + width * 0.6, y + height / 2];
  const depart = await image();
  assert.equal(await image(), depart);
  await page.mouse.move(cx, cy);
  await page.mouse.down();
  await page.mouse.move(cx + 120, cy, {steps: 5});
  await page.mouse.up();
  const tournee = await image();
  assert.notEqual(tournee, depart);
  await page.mouse.wheel(0, -400);
  assert.notEqual(await image(), tournee);
  assert.deepEqual(erreurs, []);
});

/** Ouvre ou ferme le toit, et attend la fin du mouvement. */
async function actionner(page, nom) {
  await page.getByRole('button', {name: nom}).click();
  await page.waitForTimeout(2000);
}

test('le bouton ouvre le toit, puis le referme', async () => {
  const {page, image, erreurs} = await ouvrir();
  const ferme = await image();
  await actionner(page, 'Ouvrir le toit');
  const ouvert = await image();
  assert.notEqual(ouvert, ferme);
  await actionner(page, 'Fermer le toit');
  assert.equal(await image(), ferme);
  await page.getByRole('button', {name: 'Ouvrir le toit'}).waitFor();
  assert.deepEqual(erreurs, []);
});

test('sans animation si le lecteur n’en veut pas, le toit s’ouvre d’un coup', async () => {
  const {page, image} = await ouvrir({reducedMotion: 'reduce'});
  const ferme = await image();
  await page.getByRole('button', {name: 'Ouvrir le toit'}).click();
  const ouvert = await image();
  assert.notEqual(ouvert, ferme);
  assert.equal(await image(), ouvert);
});

test('chaque case à cocher masque puis réaffiche son groupe', async () => {
  const {page, image} = await ouvrir();
  const cases = page.getByRole('checkbox');
  const noms = await page.locator('fieldset label').allTextContents();
  assert.deepEqual(noms, ['Châssis', 'Parois', 'Bacs', 'Centre fixe', 'Cases', 'Toit', 'Roues', 'Timon',
    'Places des trappes', 'Places de l’énergie', 'Lesques']);
  const basculer = async (nom, avant) => {
    const boite = cases.nth(noms.indexOf(nom));
    await boite.uncheck();
    assert.notEqual(await image(), avant, nom);
    await boite.check();
    assert.equal(await image(), avant, nom);
  };
  // Ouverts, les volets cachent la place du panneau ; fermés, les cases et les lesques.
  const [cachee, dessus] = ['Places des trappes', 'Places de l’énergie'];
  await basculer(dessus, await image());
  await actionner(page, 'Ouvrir le toit');
  const plein = await image();
  for (const nom of noms.filter((n) => n !== cachee && n !== dessus)) await basculer(nom, plein);
  // Les parois cachent la place des trappes : la page dit de les masquer d’abord.
  await cases.nth(noms.indexOf('Parois')).uncheck();
  await basculer(cachee, await image());
});

test('au téléphone : un doigt tourne la vue, et les cases à cocher ne la cachent pas', async () => {
  const {page, contexte, canevas, image} = await ouvrir(devices['Pixel 7']);
  const vue = await canevas.boundingBox();
  const cases = await page.locator('fieldset').boundingBox();
  assert.ok(cases.y >= vue.y + vue.height - 1, 'les cases à cocher sont sous la vue');
  assert.ok(vue.x >= 0 && vue.x + vue.width <= page.viewportSize().width, 'la vue tient dans l’écran');
  const depart = await image();
  const doigt = await contexte.newCDPSession(page);
  const [x, y] = [vue.x + vue.width / 2, vue.y + vue.height / 2];
  const toucher = (type, points) => doigt.send('Input.dispatchTouchEvent', {type, touchPoints: points});
  await toucher('touchStart', [{x, y}]);
  for (let pas = 1; pas <= 5; pas += 1) await toucher('touchMove', [{x: x + pas * 20, y}]);
  await toucher('touchEnd', []);
  assert.notEqual(await image(), depart);
});
