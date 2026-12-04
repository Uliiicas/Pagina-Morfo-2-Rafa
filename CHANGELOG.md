# Changelog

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
