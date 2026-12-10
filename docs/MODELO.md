# El modelo: BASE MORFO 2.glb

Desde la v1.0 la página toma como **única referencia** el archivo `BASE MORFO 2.glb`. Lo que se ve en el recorrido es su geometría, sin reconstrucciones ni interpretaciones.

## 1. Qué tiene el archivo

| Dato | Valor |
|---|---|
| Origen | Exportado de SketchUp con SimLab (glTF 2.0, materiales *specular-glossiness*) |
| Tamaño | 159 MB · 1.896.672 triángulos · 3.156 mallas · 59 materiales · 49 texturas |
| Extensión | ≈ 1.290 × 1.110 m: el parque y unas 40 manzanas de ciudad alrededor |
| Unidades | metros, eje Y hacia arriba |
| Norte | +X del modelo (mismo criterio que la lámina: el extremo del Patio Urbano es el norte) |

En el plano y la brújula, el norte queda arriba.

## 2. Cómo se prepara para la web (`pipeline/optimize_glb.mjs`)

1. Convierte los materiales *specular-glossiness* a *metal-roughness*, que es lo que leen los navegadores. Los colores y las texturas no cambian.
2. Pone metalicidad 0 a todo, salvo los materiales metálicos (aluminio y plata).
3. Desplaza el modelo 690 m en X y 380 m en Z para que el parque quede cerca del origen. Así se evitan temblores por precisión numérica. Es solo un traslado, sin escala ni giro.
4. Deduplica e instancia los objetos repetidos (árboles, autos, bancos) y une las mallas por material: quedan 433 mallas.
5. **Simplificación con tolerancia absoluta de 3 mm.** Las esculturas de Fabriciano son escaneos con caras sueltas: se sueldan por posición, se simplifican y se les recalculan normales suaves. Las demás mallas de más de 3.000 triángulos se simplifican con los bordes bloqueados. El resultado pasa de 1,9 M a 546 mil triángulos.
6. Cuantiza las posiciones a 16 bits (≈ 2 cm sobre 1,3 km en las mallas más grandes, menos en las chicas), comprime con meshopt y pasa las texturas a WebP de hasta 2048 px.

Resultado: `assets/model/morfo2.glb`, de 16 MB.

## 3. Materiales

Por defecto se ven las **texturas del recorrido**: fotográficas de Poly Haven (CC0), más un follaje propio generado por código. Se aplican en coordenadas de mundo, a escala real y sin depender de las UV del modelo. Casi todas usan proyección triplanar; el suelo usa proyección plana, que es más liviana. El botón de materiales (tecla **T**) cambia a los **materiales originales del GLB**.

Los nombres de material del GLB vienen de SketchUp y no siempre dicen qué son. Por ejemplo, los edificios de la ciudad usan `Pavimento - Asfalto Oscuro`, y las calles y el césped comparten `Hierba - Marrón`. Para encontrar qué es cada uno se pintó cada material de un color y se miró el modelo desde arriba.

| Material del GLB | Qué es en el modelo | Textura del recorrido | Escala |
|---|---|---|---|
| `Concrete 01` | Velas perforadas, cáscaras y losas | `concrete_wall_008`, tono cálido | 3,2 m |
| `Concrete_06_1K` | Losa del extremo norte | `concrete_wall_008` | 3,2 m |
| `B02_Almond_Blush` | La cinta y piezas de la misma familia | `concrete_wall_008` con un tono arena claro | 3,2 m |
| `A04_Scarlet_Glow` | Muros y bordes terracota | `red_plaster_weathered` | 2,5 m |
| `A08_Garnet_Shadow` | Volumen terracota | `red_plaster_weathered` | 2,5 m |
| `[Color A04]` | Torres rojas de la ciudad | `red_plaster_weathered` | 3,0 m |
| `A02_Rose_Quartz1` | Senderos y solados del parque | `patterned_concrete_pavers`, tono arena | 2,4 m |
| `[Concrete Scored Jointless]` | Veredas | `square_concrete_pavers` | 2,0 m |
| `Hormigón - 04` (y `#2`) | Cordones y bordes | `brushed_concrete` | 2,6 m |
| `Hierba - Marrón` (y `#2`) | Suelo: calles, césped del parque e interior de las manzanas | Calles: `asphalt_02`. Césped: `leafy_grass` mezclado con `sparse_grass` en manchas | 4,5 m / 2,6 m / 3,2 m |
| `[Asphalt New]` | Calzadas | `asphalt_02` | 4,5 m |
| `Pavimento - Asfalto Oscuro` | Edificios de la ciudad | `painted_plaster_wall`, revoque claro | 4,0 m |
| `C03_Honey_Glow` | Esculturas de Fabriciano | `white_stucco`, blanco | 1,6 m |
| `Soil_03_1K` | Fondo de las lagunas | `brown_mud_02` | 3,0 m |
| *(sin material)* | Árboles (208 copas con tronco) | Follaje propio (`pipeline/foliage.py`), un color por árbol; troncos marrones | 2,4 m |
| `Glass_Sky Reflection_01` | Espejos de agua | Agua azul verdosa con reflejos del cielo y ondas animadas | — |
| Todos los demás | Autos, mobiliario, vidrios | Los del GLB, sin cambios | — |

La correspondencia está en `data/tour.json` (`materials`). Se puede cambiar ahí sin tocar código.

**Calles y césped.** Como comparten material, una máscara decide dónde va asfalto y dónde césped (`assets/tex/ground_mask.webp`, 0,7 m por píxel). Se calcula desde el propio GLB:

1. `pipeline/ground_idmap.cjs` dibuja el modelo desde arriba con un color por material.
2. `pipeline/ground_mask.py` marca como calle el suelo conectado más grande que forma bandas rectas largas (más de 130 m) y angostas (menos de 32 m), y cierra las esquinas.

**Árboles.** Cada árbol toma un color según su posición: la mayoría verdes en cuatro tonos, y algunos lapachos rosados y amarillos y algún ceibo rojo, como en los renders. El tronco se detecta por la geometría: son los vértices cerca del eje y en la mitad de abajo.

**Memoria.** En la computadora el color va en 2K (1K en lo que se ve de lejos) y el relieve y la rugosidad en 1K. En el celular, el color va en 1K y el resto en 512 px.

Las caras con normales invertidas, comunes en modelos de SketchUp, se corrigen al dibujar orientando la normal hacia la cámara. La geometría no se modifica.

## 4. Lugares

Los 21 lugares tienen los nombres de los espacios de la lámina. Para ubicarlos sobre el GLB se alinearon los espejos de agua de la planimetría del panel con los del GLB, por correlación de imagen (`pipeline/register_places.py`; correlación 0,81). Después, cada lugar se apoya sobre el piso real del modelo, buscando desde 4 m hacia abajo para quedar bajo las cubiertas y no encima. Si cae en el agua, se corre al punto pisable más cercano.

## 5. Lo que el GLB no tiene

- **Patio Urbano.** En el GLB, el espejo de agua del Patio Urbano (extremo norte, del otro lado de la calle) es un hueco sin geometría. Para no ver el vacío, debajo de todo el modelo hay un suelo neutro a −0,60 m.
- **Árboles sin material.** Los árboles (208) no tienen material asignado en SketchUp. Con los materiales originales (tecla T) se ven blancos, igual que en el archivo; con las texturas del recorrido llevan follaje.
