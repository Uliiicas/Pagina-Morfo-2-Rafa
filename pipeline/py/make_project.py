"""Builds data/project.json from the viewpoint list, plan transform and the rendered panoramas."""
import json, math, os, sys
GEN = os.environ.get('GEN', '/tmp/w/gen')
SITE = os.environ.get('SITE', os.path.join(os.path.dirname(__file__), '..', '..'))
VERSION = sys.argv[1] if len(sys.argv) > 1 else '0.1'
P = json.load(open(f'{GEN}/points.json'))
T = json.load(open(f'{GEN}/plan_T.json'))
LOOK = {
 'patio_urbano': (30, 250), 'aguas_danzantes': (70, 178), 'bosque_lapachos': (0, 60), 'paseo_escultorico': (-30, 99),
 'anfiteatro_inundable': (-38, 44), 'estar_norte': (20, 40), 'pabellon': (58, 45), 'murales': (98, 30), 'muelles': (0, -20),
 'circuito_panoramico': (-25, -130), 'mirador_camalotal': (0, -60), 'mirador_escultorico': (0, 0),
 'esculturas_fabriciano': (-28, -128), 'san_expedito': (-10, -225), 'laguna_reflejos': (-60, -250),
 'area_ecumenica': (-15, -300), 'paseo_artesanos': (-70, -352), 'area_picnics': (-70, -352),
 'anfiteatro_todaro': (-150, -400), 'area_limnologica': (-105, -455), 'aula_abierta': (-125, -515)}
DESC = {
 'patio_urbano': 'Remate norte del sistema: la cinta se ramifica alrededor de un espejo de agua urbano.',
 'aguas_danzantes': 'Chorros de agua sobre la laguna, en el acceso noreste.',
 'bosque_lapachos': 'Bosque de lapachos rosados al norte de la Laguna del Cincel y la Escena.',
 'paseo_escultorico': 'Esculturas sobre pedestales en el borde de agua, a lo largo de la cinta.',
 'anfiteatro_inundable': 'Gradas que descienden al agua (+0,10 / ±0,00 / −0,30 / −0,60) frente al Escenario Flotante «El Camalote».',
 'estar_norte': 'Plaza de estar entre el pabellón y el bosque de lapachos.',
 'pabellon': 'Velas-cuerno perforadas que se cruzan sobre la orilla este, como en el render 1; a la derecha, el pabellón de losa gruesa sobre piedra terracota.',
 'murales': 'Pabellón de murales: losa gruesa de hormigón en voladizo sobre volúmenes de piedra terracota, junto a la calle (render 1).',
 'muelles': 'Muelles sobre la Laguna del Cincel y la Escena.',
 'circuito_panoramico': 'La cinta cruza la laguna como pasarela a +0,50.',
 'mirador_camalotal': 'Muelle-mirador hacia el interior de la laguna (+0,20).',
 'mirador_escultorico': 'Rampa elevada que remata en el mirador a +3,00 sobre el agua.',
 'esculturas_fabriciano': 'Esculturas en el agua, al sur de la laguna mayor.',
 'san_expedito': 'Gruta de San Expedito bajo una vela triangular de hormigón que nace del suelo y se eleva hacia el agua (renders 3 y 5).',
 'laguna_reflejos': 'Borde oeste de la Laguna de los Reflejos.',
 'area_ecumenica': 'Espacio de recogimiento: cáscara de hormigón que se levanta sobre las gradas hacia el agua (render 2 y Corte A-A).',
 'paseo_artesanos': 'Paseo de artesanos, patio de comidas y food trucks.',
 'area_picnics': 'Área de picnics junto a la Laguna del Encuentro.',
 'anfiteatro_todaro': 'Anfiteatro Todaro, del otro lado de la avenida.',
 'area_limnologica': 'Aula ambiental: senderos de observación sobre la Laguna de la Biodiversidad.',
 'aula_abierta': 'Aula abierta bajo la cubierta curva, remate sur del parque.'}
pts = []
for p in P:
    lx, ly = LOOK.get(p['id'], (p['x'], p['y'] + 10))
    h = (math.degrees(math.atan2(lx - p['x'], ly - p['y'])) + 360) % 360
    pano = {}
    for res in ('1k', '2k', '4k', '8k'):
        f = f"assets/pano/{p['id']}/{res}.jpg"
        if os.path.exists(os.path.join(SITE, f)): pano[res] = f
    pts.append(dict(id=p['id'], name=p['name'], desc=DESC.get(p['id'], ''), x=p['x'], y=p['y'], eye=p['eye'],
                    level='parque', heading=round(h, 1), pano=pano))
proj = dict(
  version=VERSION,
  title="Parque Urbano Apyra'y",
  viewer=dict(fov=75),
  levels=[dict(id='parque', name='Nivel del parque (±0,00)')],
  plan=dict(image='assets/plan/planimetria.webp', width=T['width'], height=T['height'],
            transform=dict(scale=T['scale'], ox=T['ox'], oy=T['oy'])),
  points=pts,
  about=dict(
    fromFiles=[
      'Geometría en planta de la cinta, lagunas, curvas de profundidad, manzanas y mobiliario: final.dwg (en metros).',
      'Niveles: +0,10 cinta, +0,05 solados, +0,50 pasarela, +3,00 mirador, −0,30/−0,60 anfiteatro, −1,60 fondo de laguna (DWG).',
      'Cubiertas y elementos elevados: capa 0_PROYECCION del DWG y sombras de la planimetría.',
      'Alturas de las cubiertas de San Expedito (~4,5 m) y Área Ecuménica (~6 m): Corte A-A esc. 1:250 del panel.',
      'Nombres de los espacios, lapachos y arbolado: planimetría del PSD.',
      'Esculturas: pedestales (círculos) del DWG.',
      'Colores y materiales de referencia: renders del PDF.'],
    interpreted=[
      'Nivel del agua (−0,45) y escalones intermedios del fondo (−0,80 / −1,20).',
      'Forma 3D exacta de las cubiertas curvas (se deducen de planta + corte).',
      'Especie de los árboles verdes (palmera o latifoliada) y arbustos.',
      'Alturas de los edificios del entorno y ubicación de las torres de ladrillo.',
      'Forma de las esculturas (en los archivos solo figura su ubicación).',
      'Orientación norte: se asume norte arriba en la lámina; sol de la tarde desde el noroeste.'],
    credits="Proyecto: Parque Urbano Apyra'y · TP 8 · Morfología II · G10 · Estudiante: Castañeda, Santino · Docente: Arq. Palavecino, Daniel. Visualización: reconstrucción 3D y panoramas renderizados con Blender (Cycles) a partir de los archivos del proyecto."),
)
os.makedirs(os.path.join(SITE, 'data'), exist_ok=True)
json.dump(proj, open(os.path.join(SITE, 'data/project.json'), 'w'), ensure_ascii=False, indent=1)
print('points', len(pts), 'with panos', sum(1 for p in pts if p['pano']))
