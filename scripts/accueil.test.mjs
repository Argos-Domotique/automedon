// L’accueil montre le principe : un volet s’ouvre et se referme, puis une lesque tombe dans le bac.
// (cd docs-site && npm run build) && node --test scripts/accueil.test.mjs
// Navigateur : npx playwright install chromium, ou CHROMIUM=<exécutable déjà présent>.
import assert from 'node:assert/strict';
import {after, before, test} from 'node:test';

import {devices, ouvrirSite} from './site-servi.mjs';

const PAS = 100; // ms de l’animation entre deux images regardées

let site;
let lecteur; // une page à part, dont l’horloge n’est pas arrêtée, pour lire les images

before(async () => {
  site = await ouvrirSite();
  lecteur = await site.navigateur.newPage();
});

after(() => site?.fermer());

/** Le .glb du site, le foin en vert pur et les places réservées en magenta :
 *  deux couleurs que rien d’autre n’a, pour les retrouver dans l’image. */
function colorer(octets) {
  const longueur = octets.readUInt32LE(12);
  const gltf = JSON.parse(octets.subarray(20, 20 + longueur).toString('utf8'));
  for (const materiau of gltf.materials) {
    const couleur = {Foin: [0, 1, 0, 1], 'Place réservée': [1, 0, 1, 1]}[materiau.name];
    if (!couleur) continue;
    materiau.pbrMetallicRoughness.baseColorFactor = couleur;
    delete materiau.alphaMode;
  }
  const texte = Buffer.from(JSON.stringify(gltf));
  assert.ok(texte.length <= longueur);
  const sortie = Buffer.from(octets);
  sortie.fill(' ', 20, 20 + longueur);
  texte.copy(sortie, 20);
  return sortie;
}

async function ouvrir(options = {}) {
  const contexte = await site.navigateur.newContext(options);
  const page = await contexte.newPage();
  const erreurs = [];
  page.on('pageerror', (e) => erreurs.push(e.message));
  await page.route('**/mangeoire.glb', async (route) => {
    const reponse = await route.fetch();
    await route.fulfill({response: reponse, body: colorer(await reponse.body())});
  });
  await page.clock.install();
  await page.goto(`${site.adresse}/`);
  const animation = page.getByRole('img', {name: /volet/});
  await page.getByRole('button', {name: /^(Pause|Lecture)$/}).waitFor();
  await page.waitForTimeout(800); // l’image apparaît en fondu
  await page.clock.pauseAt(Date.now() + 60_000);
  /** Ce que montre l’animation, en parts de sa hauteur : le haut de la
   *  mangeoire et le bas du foin ; et s’il y a du magenta. */
  const regarder = async () => {
    const png = (await animation.screenshot()).toString('base64');
    return lecteur.evaluate(async (donnees) => {
      const image = new Image();
      image.src = `data:image/png;base64,${donnees}`;
      await image.decode();
      const {width: l, height: h} = image;
      const contexte2d = Object.assign(document.createElement('canvas'), {width: l, height: h}).getContext('2d');
      contexte2d.drawImage(image, 0, 0);
      const pixels = contexte2d.getImageData(0, 0, l, h).data;
      const fond = pixels.slice(4 * (l >> 1), 4 * (l >> 1) + 3);
      let [haut, foin, magenta] = [null, null, false];
      for (let y = 0; y < h; y += 1) {
        let [pleins, verts] = [0, 0];
        for (let x = Math.round(l * 0.05); x < l * 0.95; x += 1) {
          const [r, g, b] = pixels.slice(4 * (y * l + x), 4 * (y * l + x) + 3);
          if (Math.abs(r - fond[0]) + Math.abs(g - fond[1]) + Math.abs(b - fond[2]) > 40) pleins += 1;
          if (g > 60 && g > 2 * r && g > 2 * b) verts += 1;
          if (r > 60 && r > 2 * g && b > 2 * g) magenta = true;
        }
        if (pleins > 3 && haut === null) haut = y / h;
        if (verts > 3) foin = y / h;
      }
      return {haut, foin, magenta};
    }, png);
  };
  const avancer = () => page.clock.fastForward(PAS);
  return {page, animation, regarder, avancer, erreurs};
}

test('un volet s’ouvre et se referme, puis une lesque tombe de sa case dans le bac', async () => {
  const {regarder, avancer, erreurs} = await ouvrir();
  const images = [];
  for (let i = 0; i < 130; i += 1) {
    images.push(await regarder());
    await avancer();
  }
  assert.ok(images.every((i) => i.haut !== null && i.foin !== null));
  assert.ok(images.every((i) => !i.magenta), 'aucune place de trappe n’est dessinée');

  const ferme = Math.max(...images.map((i) => i.haut));
  const rangee = Math.min(...images.map((i) => i.foin));
  const ouvert = (i) => i.haut < ferme - 0.02;
  const tombee = (i) => i.foin > rangee + 0.02;
  assert.ok(images.some((i) => i.haut < ferme - 0.08), 'le volet se lève');
  assert.ok(images.some((i) => i.foin > rangee + 0.15), 'la lesque descend');
  assert.ok(!images.some((i) => ouvert(i) && tombee(i)), 'l’un après l’autre');

  // Depuis l’ouverture : ouvert, refermé, puis la lesque descend sans remonter et se pose.
  const debut = images.findIndex((i, k) => k > 0 && ouvert(i) && !ouvert(images[k - 1]));
  const suite = images.slice(debut);
  const chute = suite.findIndex(tombee);
  assert.ok(debut > 0 && chute > 0);
  assert.ok(!ouvert(suite[chute - 1]), 'le volet est refermé avant la chute');
  const fin = suite.findIndex((i, k) => k > chute && !tombee(i));
  const descente = suite.slice(chute, fin === -1 ? undefined : fin).map((i) => i.foin);
  const pose = descente.filter((y) => Math.abs(y - Math.max(...descente)) < 0.01);
  assert.ok(descente.slice(0, 8).every((y, k, t) => k === 0 || y >= t[k - 1] - 0.005), descente.join(' '));
  assert.ok(pose.length * PAS >= 1000, 'elle reste posée dans le bac');
  assert.deepEqual(erreurs, []);
});

test('le bouton arrête l’animation, puis la relance', async () => {
  const {page, animation, avancer} = await ouvrir();
  const image = async () => (await animation.screenshot()).toString('base64');
  const bouge = async () => {
    const depart = await image();
    for (let i = 0; i < 25; i += 1) {
      await avancer();
      if ((await image()) !== depart) return true;
    }
    return false;
  };
  assert.ok(await bouge());
  await page.getByRole('button', {name: 'Pause'}).click();
  await avancer();
  assert.ok(!(await bouge()));
  await page.getByRole('button', {name: 'Lecture'}).click();
  assert.ok(await bouge());
});

test('avec moins d’animations, elle reste à l’arrêt, même si on le demande en cours de route', async () => {
  for (const enRoute of [false, true]) {
    const {page, animation, avancer} = await ouvrir({reducedMotion: enRoute ? 'no-preference' : 'reduce'});
    if (enRoute) {
      await page.getByRole('button', {name: 'Pause'}).waitFor();
      await page.emulateMedia({reducedMotion: 'reduce'});
    }
    await page.getByRole('button', {name: 'Lecture'}).waitFor();
    await avancer();
    const depart = (await animation.screenshot()).toString('base64');
    for (let i = 0; i < 30; i += 1) await avancer();
    assert.equal((await animation.screenshot()).toString('base64'), depart);
  }
});

/** Ce que montre la vue à manipuler, une fois l’image stable. */
async function imageVue(page) {
  await page.waitForTimeout(300);
  return (await page.getByLabel('Vue 3D de la mangeoire').screenshot()).toString('base64');
}

test('la vue 3D se tourne, et la molette fait défiler la page tant qu’on ne l’a pas prise en main', async () => {
  const page = await site.navigateur.newPage({reducedMotion: 'reduce'});
  await page.goto(`${site.adresse}/`);
  const vue = page.getByLabel('Vue 3D de la mangeoire');
  await page.getByText(/Chargement/).first().waitFor({state: 'detached'});
  await page.getByText(/Chargement/).waitFor({state: 'detached'});
  await vue.scrollIntoViewIfNeeded();
  const depart = await imageVue(page);
  let {x, y, width, height} = await vue.boundingBox();
  await page.mouse.move(x + width / 2, y + height / 2);
  await page.mouse.wheel(0, -200);
  await page.waitForTimeout(300);
  const apres = await vue.boundingBox();
  assert.ok(apres.y > y + 50, 'la page défile');
  assert.equal(await imageVue(page), depart);
  ({x, y, width, height} = await vue.boundingBox());
  await page.mouse.move(x + width / 2, y + 60);
  await page.mouse.down();
  await page.mouse.move(x + width / 2 + 120, y + 60, {steps: 5});
  await page.mouse.up();
  const tournee = await imageVue(page);
  assert.notEqual(tournee, depart);
  const defilement = await page.evaluate(() => window.scrollY);
  await page.mouse.wheel(0, -200);
  assert.notEqual(await imageVue(page), tournee);
  assert.equal(await page.evaluate(() => window.scrollY), defilement);
});

test('au téléphone, tout tient dans la largeur, et un doigt sur la vue fait encore défiler la page', async () => {
  const contexte = await site.navigateur.newContext({...devices['Pixel 7'], reducedMotion: 'reduce'});
  const page = await contexte.newPage();
  await page.goto(`${site.adresse}/`);
  await page.getByText(/Chargement/).first().waitFor({state: 'detached'});
  await page.getByText(/Chargement/).waitFor({state: 'detached'});
  const {width: ecran, height: hauteur} = page.viewportSize();
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth) <= ecran);
  const vue = page.getByLabel('Vue 3D de la mangeoire');
  for (const element of [page.getByRole('img', {name: /volet/}), vue, page.getByRole('heading', {level: 1}),
    page.getByRole('main').getByRole('link', {name: /Vue 3D/})]) {
    const boite = await element.boundingBox();
    assert.ok(boite.x >= 0 && boite.x + boite.width <= ecran && boite.height < hauteur * 0.8);
  }
  const doigt = await contexte.newCDPSession(page);
  const glisser = async (dx, dy) => {
    await vue.scrollIntoViewIfNeeded();
    const b = await vue.boundingBox();
    const [x, y] = [b.x + b.width / 2, b.y + b.height / 2];
    const toucher = (type, points) => doigt.send('Input.dispatchTouchEvent', {type, touchPoints: points});
    await toucher('touchStart', [{x, y}]);
    for (let pas = 1; pas <= 6; pas += 1) await toucher('touchMove', [{x: x + pas * dx, y: y + pas * dy}]);
    await toucher('touchEnd', []);
    await page.waitForTimeout(300);
  };
  await vue.scrollIntoViewIfNeeded();
  const avant = await page.evaluate(() => window.scrollY);
  await glisser(0, 20);
  assert.ok(await page.evaluate(() => window.scrollY) < avant - 40, 'la page défile');
  const depart = await imageVue(page);
  await glisser(20, 0);
  assert.notEqual(await imageVue(page), depart, 'la vue tourne');
});
