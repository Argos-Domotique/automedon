// Le site construit, servi en local, et un navigateur pour l’ouvrir : pour les tests.
// Navigateur : npx playwright install chromium, ou CHROMIUM=<exécutable déjà présent>.
import fs from 'node:fs';
import http from 'node:http';
import {createRequire} from 'node:module';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../docs-site');
const BUILD = path.join(SITE, 'build');
const TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml'};

export const {chromium, devices} = createRequire(path.join(SITE, 'package.json'))('playwright');

/** `adresse` est l’accueil du site, sans barre finale ; `fermer` arrête tout. */
export async function ouvrirSite() {
  const serveur = http.createServer((requete, reponse) => {
    const chemin = decodeURIComponent(new URL(requete.url, 'http://x').pathname).replace(/^\/automedon/, '');
    const fichier = [chemin, `${chemin}/index.html`]
      .map((c) => path.join(BUILD, c))
      .find((f) => f.startsWith(BUILD) && fs.statSync(f, {throwIfNoEntry: false})?.isFile());
    if (!fichier) return reponse.writeHead(404).end();
    reponse.writeHead(200, {'Content-Type': TYPES[path.extname(fichier)] ?? 'application/octet-stream'});
    return fs.createReadStream(fichier).pipe(reponse);
  });
  await new Promise((pret) => serveur.listen(0, '127.0.0.1', pret));
  const navigateur = await chromium.launch({executablePath: process.env.CHROMIUM, args: ['--enable-unsafe-swiftshader']})
    .catch((erreur) => {
      serveur.close();
      throw erreur;
    });
  const fermer = async () => {
    await navigateur.close();
    serveur.close();
  };
  return {adresse: `http://127.0.0.1:${serveur.address().port}/automedon`, navigateur, fermer};
}
