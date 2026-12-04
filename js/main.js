import { App } from './ui/App.js';

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

async function boot() {
  let project;
  try {
    project = await (await fetch('data/project.json', { cache: 'no-cache' })).json();
  } catch (e) {
    document.querySelector('.loader-label').textContent = 'No se pudo cargar data/project.json';
    throw e;
  }
  // info dialog content comes from the project data (sources vs interpretation)
  const body = document.getElementById('info-body');
  const sec = (title, items) => `<section><h3>${esc(title)}</h3><ul>${items.map((i) => `<li>${esc(i)}</li>`).join('')}</ul></section>`;
  body.innerHTML = sec('Tomado de los archivos', project.about.fromFiles) + sec('Interpretado (no está en los archivos)', project.about.interpreted)
    + `<section class="credits"><h3>Créditos</h3><p>${esc(project.about.credits)}</p><p class="ver">Versión ${esc(project.version)}</p></section>`;
  const app = new App(project);
  window.__app = app; // handy for debugging / automated tests
  await app.start();
}
boot();
