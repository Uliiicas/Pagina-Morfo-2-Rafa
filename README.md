# Parque Urbano Apyra'y · Recorrido 3D

Recorrido 3D en tiempo real del **Parque Urbano Apyra'y** (Morfología II, G10), hecho sobre el modelo `BASE MORFO 2.glb`.

- **A pie**, como en Street View. Arrastrás para mirar alrededor y hacés clic en el piso para caminar hasta ahí (aparece el disco blanco). También se camina con W A S D o las flechas. La cámara mantiene la altura de ojos (1,65 m) al subir rampas y escalones, y no atraviesa paredes ni el agua.
- **Vista aérea**, como en Google Maps 3D. Arrastrás para desplazarte, girás e inclinás con clic derecho o dos dedos, y acercás con la rueda hacia el puntero. Con doble clic en el piso bajás a caminar ahí.
- **Plano** cenital generado a partir del mismo modelo, con tu posición, el cono de visión y los 21 lugares. Tocás el plano para ir a cualquier punto.
- **Lugares:** lista de los espacios del proyecto, con vuelo animado de uno a otro.
- **Materiales:** texturas fotográficas en todo el parque y la ciudad: solados, hormigón, terracota, césped, calles, edificios, esculturas y árboles con follaje (verdes y lapachos en flor). Se puede alternar con los materiales originales del GLB (tecla T).
- Sol de tarde con sombras, cielo físico y agua con reflejos y ondas.
- Funciona en computadora, tablet y celular. En los celulares baja la calidad de las sombras automáticamente; `?q=low` la fuerza.
- La URL guarda la posición (`#x=…&z=…&h=…`), así que una vista se comparte copiando el enlace.

## Cómo verla

Es un sitio estático. Cualquier servidor sirve:

```bash
python3 -m http.server 8000
# abrir http://localhost:8000
```

También funciona en GitHub Pages (Settings → Pages → rama `main`, carpeta raíz).

## Estructura

```
index.html              página
css/app.css             estilos (responsive)
js/app.js               aplicación compilada (generada con `npm run build` a partir de src/)
src/main.js             interfaz, modos, lugares, transiciones
src/Viewer.js           escena: carga del GLB, cielo, sol y sombras, colisiones (BVH)
src/Walk.js             recorrido a pie (Street View)
src/Aerial.js           vista aérea (Google Maps)
src/Minimap.js          plano cenital del modelo
src/materials.js        texturas triplanares, agua y corrección de normales
data/tour.json          lugares, luz y correspondencia de materiales
assets/model/morfo2.glb BASE MORFO 2.glb optimizado (ver docs/MODELO.md)
assets/tex/             texturas Poly Haven (CC0) y follaje propio, WebP 2K/1K (y _1k para celular), máscara de calles
pipeline/               scripts de optimización del GLB, texturas y ubicación de lugares
docs/MODELO.md          qué tiene el GLB, cómo se preparó y qué se cambió (solo materiales)
```

## Desarrollo

```bash
npm install
npm run build     # src/ → js/app.js
npm run dev       # recompila al guardar
# volver a generar el modelo optimizado desde el original:
node pipeline/optimize_glb.mjs "BASE MORFO 2.glb" assets/model/morfo2.glb 690 380 0.003   # LEVEL=high por defecto
```

Ver `CHANGELOG.md` para el detalle de cada versión.
