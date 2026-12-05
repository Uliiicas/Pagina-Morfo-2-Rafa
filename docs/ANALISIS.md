# Análisis de los archivos del proyecto

Proyecto: **Parque Urbano Apyra'y** — "La escultura del humedal y la trama viva". TP 8, Morfología II, G10.
Sitio: sistema de cuatro lagunas de la Laguna Argüello, Resistencia (Chaco).

## 1. Archivos recibidos

| Archivo | Contenido | Cómo se leyó |
|---|---|---|
| `final.dwg` (AutoCAD 2018, AC1032) | Planimetría del parque: 1.402 entidades en 14 capas, unidades en metros. Contiene tres copias del dibujo; se usa la primera (x < 1100). | LibreDWG compilado a WebAssembly (`@mlightcad/libredwg-web`), sin modificar el original. |
| `PANEL FINAL FINAL FINALISIMO DEL TODO.psd` | Lámina 3782×6890 px, CMYK, con planimetría limpia (capa *PANEL RAFA PLANIMETRIA copia*), textos de cada espacio como capas de texto, esquemas, Corte A-A esc. 1:250 y los renders. | `psd-tools` (Python). |
| `Renders M2 Final.pdf` | 5 renders (4 peatonales + 1 aéreo). | `pdfimages` / `pdftoppm`. |

## 2. Capas del DWG y lo que aportan

| Capa | Interpretación | Uso en el modelo |
|---|---|---|
| `A_FORMA` | Bordes de la cinta, solados y formas del proyecto | Geometría en planta (junto con la planimetría) |
| `A_AGUA` | Bordes y curvas de profundidad de las lagunas | Bordes de agua; los escalones del fondo siguen la distancia al borde medida en estas curvas |
| `0_PROYECCION` | Proyección de elementos elevados (cubiertas, rampa del mirador) | Contorno de cada cubierta / rampa |
| `A_MOBILIARIO` | Bancos, pedestales de esculturas (círculos r = 1,0 m), boquillas | Esculturas del Paseo Escultórico y de Fabriciano; chorros de Aguas Danzantes |
| `A_TEXTO` | Niveles: +0,10 / +0,05 / +0,20 / +0,50 / **+3,00** / −0,30 / −0,60 / **−1,60** | Cotas de cada superficie |
| `Propuesta MZ`, `Relev. MZ`, `Shape_AMGR` | Manzanas, relevamiento de lotes | Contexto urbano |

## 3. Alineación DWG ↔ lámina

El DWG está girado 90° respecto de la lámina. Se registró por correlación (ECC) entre las líneas del DWG y los bordes de la planimetría:
escala **6,363 px/m** (lámina a 1:1000), error visual < 1 m. Los textos del panel (otra copia de la planimetría) se ubicaron por SIFT + RANSAC (1.406 coincidencias).

## 4. Lo que se obtuvo directamente de los archivos

- Distribución espacial completa: 4 lagunas + Patio Urbano, cinta, solados, plazas, manzanas y 729 lotes del entorno.
- Nombres de 30 espacios (capas de texto del PSD).
- Niveles de piso (DWG). Fondo de laguna −1,60; pasarela +0,50; mirador escultórico +3,00.
- Alturas de cubiertas en el Corte A-A: vela/arco de ~6 m en el Área Ecuménica, cubierta en "V" de ~4,5 m en San Expedito, edificios de fondo de ~14 m y ~21 m.
- Arbolado: 95 lapachos rosados y 216 árboles verdes detectados en la planimetría.
- Materiales de referencia (renders): cinta terracota, hormigón claro, celosías tipo "vela", agua verdosa poco profunda, palmeras, lapachos, torres de ladrillo.

## 5. Decisiones interpretativas (no están en los archivos)

| Tema | Decisión | Motivo |
|---|---|---|
| Nivel del agua | −0,45 | Entre las gradas −0,30 y −0,60 del "anfiteatro inundable" |
| Escalones del fondo | −0,80 / −1,20 / −1,60 a 7 m y 16 m del borde | Medido sobre las curvas de la Laguna de los Reflejos |
| Forma 3D de las cubiertas (v0.5) | Planta del DWG (0_PROYECCION); la forma en altura se tomó de los renders. **Pabellón (corregido en v0.5):** las dos láminas curvas de la orilla este son velas-cuerno perforadas que se cruzan: la exterior apoya al norte y sube hasta ~15 m hacia el sur, y la interior apoya al sur y sube hasta ~12,5 m en su punta norte. La losa gruesa sobre piedra terracota del render 1 es la franja junto a la calle (x 89–103). San Expedito es una vela triangular de hormigón claro perforada (~8 m). Área Ecuménica es una cáscara maciza de canto grueso (~7,5 m). La vela norte es perforada y oscura, con dos picos (~14 m). Aula Abierta es una bóveda de ~6 m | Renders 1, 2, 3 y 5. Las alturas son estimadas a escala de las personas de los renders; el Corte A-A da valores algo menores (~4,5 y ~6 m). Qué vela sube hacia qué lado y el dibujo de las perforaciones (óvalos en tresbolillo) son interpretación |
| Velas perforadas (v0.2) | Solo el remate norte: forma de cuerno perforada, apoyada en la punta sobre el agua, brazos hasta ~14 m. El contorno del DWG está abierto y se cerró con una envolvente cóncava | Renders 1, 3 y 5 |
| Especies | Verde del plano = palmera (35 %) o latifoliada | Renders |
| Edificios del entorno | Alturas 3–21 m al azar por lote, torres de ladrillo en 6 posiciones | Renders y corte; no hay datos por lote |
| Esculturas | Formas abstractas | Solo se conoce su ubicación |
| Arco-pasarela (v0.3) | Arco de hormigón de ~38 m de luz y ~7 m de flecha que cruza la laguna sobre el Escenario Flotante | Renders 2 y 4 (no hay contorno en el DWG; la ubicación es estimada) |
| Color de la cinta (v0.3) | Hormigón pigmentado claro, tono arena | Renders 1, 3 y 4 (en la planimetría la cinta es oscura) |
| Norte | Arriba de la lámina | El símbolo de norte del panel es ambiguo |
| Sol | Tarde, desde el noroeste | Hemisferio sur; renders con luz cálida |

## 6. Información que falta (para mejorar la fidelidad)

1. Cortes/vistas acotadas de las cubiertas (alturas exactas de las velas de San Expedito, Área Ecuménica y del remate norte; Pabellón y Aula Abierta solo tienen planta y vistas lejanas).
2. Diseño de las esculturas y del Escenario Flotante "El Camalote".
3. Nivel de agua de proyecto.
4. Orientación norte confirmada.
5. Especies y alturas de la vegetación propuesta.
6. Materiales exactos de solados y de la cinta.
