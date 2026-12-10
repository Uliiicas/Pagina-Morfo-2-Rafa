// Uso: node pipeline/packtex.mjs <carpeta con *_diff_4k.jpg y *_nor_gl_4k_2k.png / *_rough_4k_2k.png (EXR pasados a PNG con Blender)> assets/tex/
import sharp from 'sharp';
const names = ['concrete_wall_008','red_plaster_weathered','square_concrete_pavers','patterned_concrete_pavers'];
const T = process.argv[2] || 'textures/', O = process.argv[3] || 'assets/tex/';
for (const n of names) {
  await sharp(T + n + '_diff_4k.jpg').resize(2048, 2048).webp({ quality: 80 }).toFile(O + n + '_diff.webp');
  await sharp(T + n + '_nor_gl_4k_2k.png').webp({ quality: 82 }).toFile(O + n + '_nor.webp');
  await sharp(T + n + '_rough_4k_2k.png').greyscale().webp({ quality: 75 }).toFile(O + n + '_rough.webp');
  const s = await sharp(T + n + '_diff_4k.jpg').resize(64,64).stats();
  console.log(n, s.channels.slice(0,3).map(c => Math.round(c.mean)));
}
