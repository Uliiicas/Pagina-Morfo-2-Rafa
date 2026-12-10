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

Por defecto se ven las **texturas del recorrido anterior**, las mismas fotográficas de Poly Haven de la v0.5. Se aplican en coordenadas de mundo (proyección triplanar), a escala real y sin depender de las UV del modelo. El botón de materiales (tecla **T**) cambia a los **materiales originales del GLB**.

| Material del GLB | Dónde está | Textura del recorrido | Escala |
|---|---|---|---|
| `Concrete 01` | Velas perforadas, cáscaras y losas | `concrete_wall_008` | 3,2 m |
| `Concrete_06_1K` | Losa del extremo norte | `concrete_wall_008` | 3,2 m |
| `B02_Almond_Blush` | La cinta y piezas de la misma familia | `concrete_wall_008` con un tono arena claro | 3,2 m |
| `A04_Scarlet_Glow` | Muros y bordes terracota | `red_plaster_weathered` | 2,5 m |
| `A08_Garnet_Shadow` | Volumen terracota oscuro | `red_plaster_weathered`, más oscuro | 2,5 m |
| `A02_Rose_Quartz1` | Senderos y solados del parque | `patterned_concrete_pavers` | 2,4 m |
| `[Concrete Scored Jointless]` | Veredas | `square_concrete_pavers` | 2,0 m |
| `Hormigón - 04` (y `#2`) | Cordones y bordes | `concrete_wall_008` | 3,0 m |
| `Glass_Sky Reflection_01` | Espejos de agua | Agua con reflejos del cielo y ondas animadas, en el color del GLB | — |
| Todos los demás | Césped, calles, edificios, árboles, autos, esculturas | Los del GLB, sin cambios | — |

La correspondencia está en `data/tour.json` (`materials`). Se puede cambiar ahí sin tocar código.

Las caras con normales invertidas, comunes en modelos de SketchUp, se corrigen al dibujar orientando la normal hacia la cámara. La geometría no se modifica.

## 4. Lugares

Los 21 lugares tienen los nombres de los espacios de la lámina. Para ubicarlos sobre el GLB se alinearon los espejos de agua de la planimetría del panel con los del GLB, por correlación de imagen (`pipeline/register_places.py`; correlación 0,81). Después, cada lugar se apoya sobre el piso real del modelo, buscando desde 4 m hacia abajo para quedar bajo las cubiertas y no encima. Si cae en el agua, se corre al punto pisable más cercano.

## 5. Lo que el GLB no tiene

- **Patio Urbano.** En el GLB, el espejo de agua del Patio Urbano (extremo norte, del otro lado de la calle) es un hueco sin geometría. Para no ver el vacío, debajo de todo el modelo hay un suelo neutro a −0,60 m.
- **Árboles sin material.** Los árboles (208) no tienen material asignado en SketchUp (material por defecto), por eso se ven blancos, igual que en el archivo.
