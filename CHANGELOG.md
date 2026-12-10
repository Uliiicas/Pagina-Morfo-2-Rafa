# Changelog

## v1.3 — Texturas en todo el modelo

Pedido de Ulises: aplicar todas las texturas posibles, de buena calidad y gratuitas, siguiendo los renders.

**Nuevas texturas (Poly Haven, CC0)**
- **Calles de asfalto y césped.** En el GLB las calles y el césped comparten el mismo material (`Hierba - Marrón`), por eso todo se veía del mismo color. Ahora una máscara calculada desde el propio modelo separa las calles (`asphalt_02`) del césped. El césped mezcla `leafy_grass` y `sparse_grass` en manchas, para que no se vea repetido.
- **Árboles.** Las 208 copas, que se veían blancas porque no tienen material, llevan follaje con relieve. Cada árbol tiene su color: verdes variados y algunos lapachos rosados y amarillos y ceibos, como en los renders. Los troncos se ven marrones.
- **Edificios de la ciudad** con revoque claro (`painted_plaster_wall`), como los volúmenes blancos de los renders. **Torres rojas** con `red_plaster_weathered`.
- **Esculturas de Fabriciano** blancas (`white_stucco`).
- **Cordones y bordes** con hormigón cepillado (`brushed_concrete`). **Calzadas** con asfalto y **fondo de las lagunas** con barro (`brown_mud_02`).
- El follaje es una textura propia generada por código (`pipeline/foliage.py`), libre de derechos.

**Ajustes de color según los renders**
- Solados del parque en tono arena en lugar de gris, y velas y cáscaras en un hormigón más cálido.
- Volumen terracota más claro y agua más azul verdosa.
- Todas las texturas tienen variaciones suaves de tono a gran escala (desgaste, humedad), para que no se vean planas.

**Arreglos**
- Algunos lugares quedaban adentro de la copa de un árbol (Área Picnics, Bosque de Lapachos) o mirando una pared a centímetros (Anfiteatro Todaro). Ahora las copas no son pisables, cada lugar se corre al punto libre más cercano y, si la vista inicial choca contra una pared, gira hacia el lado más abierto.

**Celular y memoria**
- En la computadora, el color va en 2K (1K en lo que se ve de lejos) y el relieve y la rugosidad en 1K. En el celular, el color va en 1K y el resto en 512 px.
- Probado con emulación de Pixel 7: carga en unos 13 s en local y se ve igual que en la computadora.

## v1.2 — Celular y modelo más liviano

Pedido de Ulises: que funcione en el celular y sumar más texturas.

**Celular**
- Las esculturas de Fabriciano eran escaneos con 640.000 triángulos sueltos. Ahora se sueldan y se simplifican con la misma tolerancia de 3 mm, con normales suaves. El modelo pasa de 33 MB a **16 MB** y de 1,07 M a **546 mil triángulos**, la mitad de memoria de video.
- En celulares las texturas fotográficas se cargan en 1K, en lugar de 2K.
- Si el navegador se queda sin memoria de video, avisa qué hacer en vez de quedar en negro.
- Mapa más alto y angosto en pantallas chicas, porque el parque es vertical.
- Un toque cerca del horizonte avanza como máximo 120 m; para ir lejos está el plano.
- Probado con emulación de Pixel 7: carga, arrastrar con el dedo para mirar, tocar para caminar y plano.
- Para abrirlo desde el celular hay que publicarlo, por ejemplo con GitHub Pages: `localhost` solo funciona en la misma computadora.

**Texturas**
- Los cordones y bordes de hormigón (`Hormigón - 04`) ahora también usan `concrete_wall_008`.
- Las texturas nuevas de Poly Haven y ambientCG llegan en la próxima versión, cuando el entorno tenga acceso a esos sitios.

## v1.1 — Cámara fluida, mapa de la lámina y arreglos

Pedido de Ulises sobre la v1.0: se veía mal y tenía errores, la cámara se movía tosca y faltaba el mapa para trasladarse rápido.

**Cámara**
- Al mirar en 360°, la vista sigue al dedo o al mouse con suavizado. Al soltar, sigue girando con inercia y frena sola, como en Street View.
- El zoom (rueda o pellizco) es progresivo, sin saltos.
- Al caminar con teclado, el arranque y el frenado son suaves.

**Mapa**
- Vuelve la **planimetría de la lámina** como mapa, alineada con el modelo, con la posición y el cono de visión en vivo.
- Un clic en cualquier punto del mapa te lleva volando hasta ahí. Si tocás el agua, te deja en la orilla más cercana. Los 21 lugares también están marcados en el mapa.
- El mapa es más grande y arranca encuadrado sobre el parque.

**Errores corregidos**
- Parpadeo de superficies superpuestas a la distancia (césped, veredas y calles del modelo de SketchUp, que están casi en el mismo plano). Ahora se usa un búfer de profundidad invertido y el césped y las calles ceden ante los solados.
- Doble clic en el agua desde la vista aérea: antes no hacía nada; ahora baja en la orilla.

**Fluidez**
- La sombra del sol se recalcula solo cuando cambia la zona, no en cada cuadro.
- La resolución se adapta sola: si la placa no llega a ~45 cuadros por segundo baja un poco, y vuelve a subir cuando sobra.

## v1.0 — Recorrido 3D en tiempo real desde BASE MORFO 2.glb

Pedido de Ulises: rehacer todo tomando el modelo `BASE MORFO 2.glb` como única referencia, exacto a lo que se ve en el archivo, con los mismos materiales de antes.

**Cambio de base**
- Se reemplazan los panoramas 360° renderizados (v0.1–v0.5, reconstrucción aproximada desde DWG, PSD y PDF) por el **modelo 3D real del proyecto, navegable en tiempo real**. Lo que se ve es la geometría del GLB: no se agregó, quitó ni reinterpretó nada.
- El GLB (159 MB, 1,9 M triángulos) se optimiza para la web a 33 MB: tolerancia de forma de 3 mm, solo un traslado al origen, sin escala ni giro. Detalle en `docs/MODELO.md`.

**Cómo se recorre**
- **A pie, como en Street View.** Arrastrar para mirar y clic en el piso para caminar hasta ahí, con un disco que marca el destino. También W A S D o flechas, y Shift para ir más rápido. La cámara mantiene la altura de ojos (1,65 m), sube rampas y escalones y no atraviesa paredes ni el agua.
- **Vista aérea, como en Google Maps.** Arrastrar para desplazarse, clic derecho o dos dedos para girar e inclinar, y rueda para acercarse al puntero. Con doble clic o «Caminar aquí» se baja a caminar. Una figura naranja marca dónde quedó el recorrido a pie.
- **Plano** cenital generado a partir del mismo GLB, con el norte arriba: posición, cono de visión, lugares, y clic o toque para ir a cualquier punto.
- **21 lugares** con los nombres de la lámina, ubicados sobre el GLB alineando los espejos de agua del panel con los del modelo. Se pasa de uno a otro con un vuelo animado.
- La URL guarda la posición y la orientación para compartir una vista exacta.

**Materiales**
- Se mantienen las texturas fotográficas de la v0.5, aplicadas sobre el GLB a escala real: `concrete_wall_008` en velas, cáscaras, losas y cinta; `red_plaster_weathered` en la terracota; `patterned_concrete_pavers` en los senderos del parque y `square_concrete_pavers` en las veredas.
- El agua tiene reflejos del cielo y ondas animadas. El resto conserva los materiales del GLB.
- Con el botón de materiales (o la tecla T) se ven los materiales originales del archivo.
- Se mantiene la luz de tarde, con sombras en tiempo real.

**Lo que falta en el GLB** (se ve tal cual)
- El espejo de agua del Patio Urbano es un hueco en el modelo.
- Los árboles no tienen material, por eso se ven blancos.

## v0.5 — Cubiertas fieles, texturas fotográficas y 8K

Pedido de Ulises sobre la v0.4: los techos no se parecían a los renders, todo se veía borroso y las texturas no tenían calidad.

**Cubiertas, revisadas contra los renders del PDF**
- **Pabellón (corregido).** Las dos láminas curvas del DWG sobre la orilla este no eran losas planas: son las **velas-cuerno perforadas** del render 1, que se cruzan. La exterior apoya al norte y sube hasta ~15 m hacia el sur. La interior apoya al sur y sube hasta ~12,5 m en su punta norte. Las perforaciones son óvalos en tresbolillo, con un marco macizo en los bordes.
- **Pabellón de murales.** La losa gruesa de hormigón en voladizo sobre volúmenes de piedra terracota (render 1, a la derecha) se ubicó en la franja junto a la calle (línea de proyección del DWG, x 89–103). Los volúmenes tienen pasos cada ~11 m.
- **San Expedito**: la vela de hormigón claro ahora es perforada (Corte A-A, render 3).
- **Área Ecuménica**: canto grueso (70 cm) y redondeado, como en el render 2.
- **Vela norte**: una sola pieza perforada con dos picos, sin el hueco interior (render 5).
- Todas las cáscaras tienen los cantos biselados, para que los bordes se lean nítidos.
- *Interpretación:* hacia dónde sube cada vela y el dibujo de las perforaciones no están en el DWG; se leyeron de los renders.

**Texturas fotográficas (Poly Haven, CC0, aportadas por Ulises)**
- Hormigón de las velas, las losas y la cinta: `concrete_wall_008`, con juntas y agujeros de encofrado. La cinta además tiene paños de 3 × 1,5 m.
- Piedra terracota de los volúmenes y de las velas: `red_plaster_weathered`.
- Solados: `square_concrete_pavers`. Plazas: `patterned_concrete_pavers`.
- Matas de pasto: `grass_bermuda_01`.
- Los materiales sin textura fotográfica ganaron grano fino, poros y manchas.

**Definición**
- Panoramas de **8K** en escritorio (≈23 px por grado, el doble que en 4K). Se carga primero 1K, después 4K y por último 8K. Celulares y equipos con poca memoria siguen con 4K. Con `?res=4k` en la URL se fuerza 4K.
- Filtro de píxel más fino en el render. El 4K, el 2K y el 1K salen del 8K reducidos con Lanczos.
- El punto **Pabellón** se movió a la explanada del sur (70, −2), para ver las velas como en el render 1.

## v0.4 — Vegetación y personas

- **Lapachos** más parecidos a los del render: tronco con ramas visibles, copa armada en varios macizos irregulares (antes era una sola esfera compacta) y un rosa más vivo y menos violeta. Los árboles verdes usan la misma estructura.
- **Personas a escala**: unas 220 figuras simples, solas o en grupos de 2 o 3, sobre la cinta, los solados y las plazas, como en los renders. Nunca a menos de 4 m de un punto de observación ni debajo de las cubiertas. *Interpretación:* en los archivos no hay ubicación de personas; están para dar escala.
- 21 panoramas nuevos en 4K. Incluye también todo lo de la v0.3 (arco-pasarela, cinta color arena y luz de tarde).

## v0.3 — Pasarela en arco y luz de tarde

- **Arco-pasarela de hormigón** sobre el Anfiteatro Inundable, con barandas metálicas: un arco de ~38 m de luz y ~7 m de flecha, como el de los renders 2 y 4. *Interpretación:* el DWG no tiene contorno para el arco. Se ubicó cruzando la laguna sobre el Escenario Flotante, porque en el render 4 las gradas en el agua se ven debajo del arco.
- **Cinta en tono arena** (hormigón pigmentado claro) en lugar del terracota oscuro: en los renders 1, 3 y 4 los paseos junto al agua son claros.
- **Luz de tarde más cálida**: sol más bajo (26°) y más intenso, cielo con menos peso y exposición ajustada. Las sombras se marcan más.
- 21 panoramas nuevos en 4K.

## v0.2 — Cubiertas fieles a los renders y panoramas 4K

**Cubiertas corregidas contra los renders del PDF** (pedido de Ulises sobre la v0.1)
- **San Expedito**: ya no es una celosía baja. Es una vela triangular de hormigón claro que toca el suelo en su punta sur y sube hasta ~8 m hacia el agua (renders 3 y 5).
- **Área Ecuménica**: cáscara de hormigón que nace en el vértice este y se levanta hasta ~7,5 m sobre las gradas, abierta al agua (renders 2 y 5).
- **Velas del norte**: el contorno del DWG estaba abierto y se modelaba como tiras sueltas. Ahora es una sola forma de "cuerno" perforada, apoyada en la punta sobre el agua, con dos brazos que suben a ~14 m (renders 1, 3 y 5). Perforaciones más chicas y nervios más gruesos.
- **Pabellón**: losas de hormigón de 60 cm en voladizo y volumen cerrado de piedra terracota debajo (render 1).
- **Aula Abierta**: bóveda más alta (~6 m) (render 5).
- **Mirador Escultórico**: rampa y barandas de hormigón claro en lugar de terracota (render 4).
- Hormigón en tono arena cálido, como en los renders.

**Escena**
- Se corrigió el agua negra: el fondo de la laguna mayor no se generaba (falla de triangulación de polígonos con islas). Ahora hay triangulación de respaldo y un lecho continuo bajo todo el espejo de agua.
- Arbustos ubicados en los bordes de agua y de la cinta, demarcación vial, bancos del DWG, lapachos más luminosos, césped con variación, nubes más marcadas.
- Puntos San Expedito y Área Ecuménica reubicados para ver las velas desde afuera; orientación inicial de Pabellón, Aguas Danzantes y San Expedito hacia las cubiertas.

**Imagen**
- Panoramas en 4096×2048 (además de 2K y vista previa 1K). La página elige la resolución según el dispositivo.

## v0.1 — Primer recorrido navegable (borrador)

**Qué incluye**
- Lectura del DWG (LibreDWG/WASM) y del PSD; alineación DWG ↔ planimetría a escala 1:1000.
- Modelo 3D completo del parque y su entorno, generado por scripts desde los archivos: superficies con sus cotas, lagunas con fondo escalonado, pasarela +0,50 con barandas, rampa del Mirador Escultórico hasta +3,00, cubiertas de la cinta (Pabellón, Murales, Área Ecuménica, San Expedito, Aula Abierta, remate norte), anfiteatro inundable, escenario flotante, esculturas, chorros, 311 árboles del plano, 729 lotes del entorno.
- 21 puntos de observación con nombre (los espacios del panel).
- Visor 360° con arrastre, táctil, zoom (rueda/pellizco/botones), brújula, restablecer orientación, pantalla completa, ocultar interfaz.
- Planimetría interactiva con zoom/desplazamiento, puntos, posición actual y cono de visión sincronizado; expandir/minimizar.
- Transición animada entre puntos (gira hacia el destino, "avanza" y funde).
- Carga progresiva y precarga de los puntos cercanos.

**Limitaciones conocidas (para v0.2)**
- Panoramas a 2048×1024 y 32 muestras: calidad de borrador.
- Césped plano (sin pasto 3D), arbustos sin ubicar, cielo poco dramático.
- Materiales y vegetación todavía genéricos frente a los renders del PDF.
