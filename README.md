# Parque Urbano Apyra'y · Recorrido 360°

Página web de exploración inmersiva del proyecto **Parque Urbano Apyra'y** (Morfología II, G10), al estilo Google Street View:
el visitante elige un punto en la planimetría y queda parado ahí, mirando libremente en 360°.

- Panoramas equirectangulares renderizados con **Blender (Cycles)** desde **un único modelo 3D** reconstruido a partir de los archivos del proyecto → todas las vistas son coherentes entre sí (misma geometría, materiales, luz y vegetación).
- Planimetría interactiva (la del panel original) con zoom, desplazamiento, puntos de observación, posición actual y **cono de visión que gira con la cámara**.
- Brújula sincronizada, zoom (rueda / pellizco / botones), restablecer orientación, pantalla completa, ocultar interfaz, transición animada entre puntos.
- Funciona en computadora, tablet y celular.

## Cómo verla

Es un sitio estático. Cualquier servidor sirve:

```bash
python3 -m http.server 8000
# abrir http://localhost:8000
```

También funciona en GitHub Pages (Settings → Pages → rama `main`, carpeta raíz).

Atajos: arrastrar para mirar · rueda/pellizco para zoom · ← → ↑ ↓ · `N`/`P` siguiente/anterior · `R` restablecer · `H` ocultar interfaz.

## Estructura

```
index.html            página
css/app.css           estilos (responsive)
js/main.js            arranque
js/core/              EventBus (eventos entre módulos) y ResourceCache (carga progresiva, caché LRU, liberación de GPU)
js/viewer/            PanoViewer: esfera equirectangular, controles, transiciones
js/plan/              PlanMap: planimetría interactiva y cono de visión
js/ui/                App: une visor + plano + interfaz
js/vendor/            three.js r170
data/project.json     puntos, nombres, orientación inicial, panoramas por resolución, notas de fuentes
assets/plan/          planimetría (del PSD)
assets/pano/<id>/     1k.jpg (vista previa) y 2k/4k.jpg
pipeline/             scripts de reconstrucción y render (ver abajo)
docs/ANALISIS.md      análisis de archivos: qué sale de los archivos y qué es interpretación
```

## Pipeline de reconstrucción

1. `pipeline/py/01_read_dwg.mjs` — lee `final.dwg` con LibreDWG (WebAssembly).
2. `02_flatten_dwg.py` — convierte entidades (polilíneas con bulge, arcos, bloques) a polilíneas en metros.
3. `03_register_dwg_to_plan.py` — alinea el DWG con la planimetría del PSD (ECC).
4. `04*_` — extrae y ubica los nombres de los espacios del PSD.
5. `05–09` — clasifica la planimetría (agua, cinta, solados, césped, calles, lotes, árboles), limpia y vectoriza en polígonos con cotas.
6. `10_viewpoints.py` — ubica los puntos de observación sobre superficies caminables.
7. `11_textures.py` — genera texturas de follaje/palmeras.
8. `pipeline/blender/build_scene.py` — arma la escena 3D (Blender 5.3 vía `pip install bpy`).
9. `pipeline/blender/render_all.py` — renderiza un panorama equirectangular por punto (cámara a 1,65 m de altura de ojos).
10. `pipeline/py/make_project.py` — genera `data/project.json`.

## Preparado para próximas fases

El código separa visor, plano y datos mediante eventos (`viewpoint:request`, `viewpoint:enter`, `view:change`), por lo que se pueden sumar
recorridos guiados, transiciones cinematográficas, otras horas del día (otro set de panoramas por punto), cambio de materiales,
información sobre elementos (hotspots en coordenadas heading/pitch), mediciones, VR (WebXR sobre la misma esfera) o comparación de versiones,
sin rehacer la base. Como los panoramas salen del modelo, un recorrido 3D libre puede reutilizar la misma escena de Blender exportada a glTF.

Ver `CHANGELOG.md` para el detalle de cada versión.
