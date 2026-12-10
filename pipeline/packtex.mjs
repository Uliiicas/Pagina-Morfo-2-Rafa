// Empaqueta texturas para la web: WebP en 2K (escritorio) y 1K (celular).
// Uso: node pipeline/packtex.mjs <carpeta_origen> assets/tex/ nombre1 nombre2:1k ...
// Escritorio: color en 2K (o 1K con ":1k", para lo que se ve de lejos), relieve y rugosidad en 1K.
// Celular (_1k): color en 1K, relieve y rugosidad en 512 px. Así la memoria de video no se dispara.
// Cada textura en <carpeta_origen>/<nombre>/ con <nombre>_diff_2k.jpg, _nor_gl_2k.jpg y _rough_2k.jpg
// (descarga de Poly Haven, CC0) o <nombre>_diff.png, _nor.png, _rough.png (generadas, ej. foliage.py).
// Las cuatro primeras (v0.5) se empaquetaron con la versión anterior de este script desde los zip 4K.
import sharp from 'sharp';
import fs from 'node:fs';
const [T, O, ...names] = process.argv.slice(2);
const pick = (n, k) => [`${T}/${n}/${n}_${k}_2k.jpg`, `${T}/${n}/${n}_${k === 'nor' ? 'nor_gl' : k}_2k.jpg`, `${T}/${n}/${n}_${k}.png`].find((f) => fs.existsSync(f));
for (const arg of names) {
  const [n, opt] = arg.split(':'); const D = opt === '1k' ? 1024 : 2048;
  const d = pick(n, 'diff'), nm = pick(n, 'nor'), r = pick(n, 'rough');
  await sharp(d).resize(D, D).webp({ quality: 82 }).toFile(`${O}/${n}_diff.webp`);
  await sharp(d).resize(1024, 1024).webp({ quality: 80 }).toFile(`${O}/${n}_diff_1k.webp`);
  await sharp(nm).resize(1024, 1024).webp({ quality: 82 }).toFile(`${O}/${n}_nor.webp`);
  await sharp(nm).resize(512, 512).webp({ quality: 80 }).toFile(`${O}/${n}_nor_1k.webp`);
  await sharp(r).greyscale().resize(1024, 1024).webp({ quality: 75 }).toFile(`${O}/${n}_rough.webp`);
  await sharp(r).greyscale().resize(512, 512).webp({ quality: 72 }).toFile(`${O}/${n}_rough_1k.webp`);
  const s = await sharp(d).resize(64, 64).stats();
  console.log(n.padEnd(22), 'color medio', s.channels.slice(0, 3).map((c) => Math.round(c.mean)).join(','));
}
