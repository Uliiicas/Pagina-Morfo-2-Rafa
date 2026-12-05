# Blender scene builder for Parque Urbano Apyra'y (Morfo 2)
# World units: meters. X = east, Y = north (plan up), Z = up. Origin = centre of Laguna del Cincel y la Escena.
import bpy, bmesh, json, math, random, sys, os
from mathutils import Vector, Matrix, geometry, noise

GEN = os.environ.get('GEN', '/tmp/w/gen')
OUT = os.environ.get('BLEND', '/tmp/w/bl/apyray.blend')
FAST = os.environ.get('FAST') == '1'
random.seed(11)

G = json.load(open(f'{GEN}/ground.json'))
TREES = json.load(open(f'{GEN}/trees.json'))
PROJ = json.load(open(f'{GEN}/proj.json'))

# ---------------------------------------------------------------- levels (from DWG where available)
Z_STREET = 0.00
Z_SIDEWALK = 0.15
Z_GRASS = 0.05      # DWG +0,05
Z_PAVING = 0.05     # DWG +0,05
Z_PLAZA = 0.10
Z_RIBBON = 0.10     # DWG +0,10
Z_BRIDGE = 0.50     # DWG +0,50 (circuito panoramico)
Z_WATER = -0.45     # interpretive (between amphitheatre steps -0,30 / -0,60)
Z_SHELF = -0.80
Z_D1 = -1.20
Z_D2 = -1.60        # DWG -1,60

# ---------------------------------------------------------------- reset
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.unit_settings.system = 'METRIC'

def col(name):
    c = bpy.data.collections.new(name); sc.collection.children.link(c); return c
C_GROUND = col('ground'); C_BUILD = col('buildings'); C_ARCH = col('architecture')
C_VEG = col('vegetation'); C_ASSETS = col('assets'); C_CAMS = col('cameras')
C_ASSETS.hide_render = False

# ---------------------------------------------------------------- materials
def mat(name, base=(0.8, 0.8, 0.8), rough=0.6, metal=0.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    if nt is None:
        m.use_nodes = True; nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m

def N(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items():
        if k.startswith('i_'):
            n.inputs[k[2:].replace('_', ' ')].default_value = v
        else:
            setattr(n, k, v)
    return n

def L(nt, a, b):
    nt.links.new(a, b)

def proc_mat(name, c1, c2, scale=2.0, rough=(0.6, 0.85), bump=0.15, tiles=None, tile_mortar=(0.5, 0.5, 0.5), detail=8.0, use_obj=True, speckle=0.0):
    """Procedural PBR-ish material: two-colour noise blend, optional tile/brick pattern, bump."""
    m = mat(name)
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = N(nt, 'ShaderNodeTexCoord')
    vec = tc.outputs['Object'] if use_obj else tc.outputs['UV']
    n1 = N(nt, 'ShaderNodeTexNoise', i_Scale=scale, i_Detail=detail, i_Roughness=0.6)
    L(nt, vec, n1.inputs['Vector'])
    n2 = N(nt, 'ShaderNodeTexNoise', i_Scale=scale * 18, i_Detail=4.0)
    L(nt, vec, n2.inputs['Vector'])
    ramp = N(nt, 'ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (*c1, 1); ramp.color_ramp.elements[1].color = (*c2, 1)
    ramp.color_ramp.elements[0].position = 0.3; ramp.color_ramp.elements[1].position = 0.7
    L(nt, n1.outputs['Fac'], ramp.inputs['Fac'])
    colout = ramp.outputs['Color']
    # v0.5 texturas: grano fino (arido / poros) + manchas grandes, para que el material tenga lectura de cerca y de lejos
    if speckle > 0:
        g1 = N(nt, 'ShaderNodeTexNoise', i_Scale=260.0, i_Detail=2.0, i_Roughness=0.5); L(nt, vec, g1.inputs['Vector'])
        gr = N(nt, 'ShaderNodeValToRGB'); gr.color_ramp.elements[0].position = 0.38; gr.color_ramp.elements[1].position = 0.62
        gr.color_ramp.elements[0].color = (*[1 - speckle] * 3, 1); gr.color_ramp.elements[1].color = (*[1 + speckle * 0.5] * 3, 1)
        L(nt, g1.outputs['Fac'], gr.inputs['Fac'])
        po = N(nt, 'ShaderNodeTexVoronoi', i_Scale=55.0, feature='F1'); L(nt, vec, po.inputs['Vector'])
        pr = N(nt, 'ShaderNodeMapRange', i_From_Min=0.0, i_From_Max=0.09, i_To_Min=1 - speckle * 1.6, i_To_Max=1.0); L(nt, po.outputs['Distance'], pr.inputs['Value'])
        st = N(nt, 'ShaderNodeTexNoise', i_Scale=scale * 0.12, i_Detail=5.0); L(nt, vec, st.inputs['Vector'])
        sr = N(nt, 'ShaderNodeValToRGB'); sr.color_ramp.elements[0].color = (0.86, 0.85, 0.83, 1); sr.color_ramp.elements[1].color = (1.06, 1.05, 1.03, 1)
        L(nt, st.outputs['Fac'], sr.inputs['Fac'])
        m1 = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY', i_Factor=1.0); L(nt, colout, m1.inputs[6]); L(nt, gr.outputs['Color'], m1.inputs[7])
        m2 = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY', i_Factor=1.0); L(nt, m1.outputs[2], m2.inputs[6]); L(nt, pr.outputs['Result'], m2.inputs[7])
        m3 = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY', i_Factor=1.0); L(nt, m2.outputs[2], m3.inputs[6]); L(nt, sr.outputs['Color'], m3.inputs[7])
        colout = m3.outputs[2]
    if tiles:
        br = N(nt, 'ShaderNodeTexBrick', i_Scale=1.0, i_Mortar_Size=tiles[2], i_Bias=0.0)
        br.offset = 0.5
        br.inputs['Brick Width'].default_value = tiles[0]; br.inputs['Row Height'].default_value = tiles[1]
        br.inputs['Mortar Smooth'].default_value = 0.2
        L(nt, vec, br.inputs['Vector'])
        L(nt, colout, br.inputs['Color1'])
        mix = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY', i_Factor=0.18)
        L(nt, colout, mix.inputs[6]); L(nt, n2.outputs['Color'], mix.inputs[7])
        L(nt, mix.outputs[2], br.inputs['Color2'])
        br.inputs['Mortar'].default_value = (*tile_mortar, 1)
        colout = br.outputs['Color']
        bfac = br.outputs['Fac']
    else:
        bfac = None
    L(nt, colout, b.inputs['Base Color'])
    rr = N(nt, 'ShaderNodeMapRange', i_To_Min=rough[0], i_To_Max=rough[1])
    L(nt, n2.outputs['Fac'], rr.inputs['Value']); L(nt, rr.outputs['Result'], b.inputs['Roughness'])
    bp = N(nt, 'ShaderNodeBump', i_Strength=bump, i_Distance=0.02)
    if bfac is not None:
        mx = N(nt, 'ShaderNodeMath', operation='ADD')
        L(nt, n2.outputs['Fac'], mx.inputs[0]); L(nt, bfac, mx.inputs[1])
        L(nt, mx.outputs[0], bp.inputs['Height'])
    else:
        L(nt, n2.outputs['Fac'], bp.inputs['Height'])
    if speckle > 0:
        ab = N(nt, 'ShaderNodeMath', operation='MULTIPLY_ADD'); L(nt, pr.outputs['Result'], ab.inputs[0]); ab.inputs[1].default_value = 0.6
        L(nt, bp.inputs['Height'].links[0].from_socket, ab.inputs[2]); L(nt, ab.outputs[0], bp.inputs['Height'])
    L(nt, bp.outputs['Normal'], b.inputs['Normal'])
    return m

M = {}
M['asphalt'] = proc_mat('asfalto', (0.10, 0.10, 0.105), (0.17, 0.165, 0.16), scale=1.5, rough=(0.75, 0.95), bump=0.25, speckle=0.18)
M['sidewalk'] = proc_mat('vereda', (0.52, 0.50, 0.46), (0.62, 0.60, 0.56), scale=0.8, tiles=(0.6, 0.6, 0.012), tile_mortar=(0.35, 0.34, 0.32), speckle=0.1)
M['grass'] = proc_mat('cesped', (0.10, 0.17, 0.045), (0.22, 0.28, 0.08), scale=0.35, rough=(0.8, 1.0), bump=0.4)
_g = M['grass'].node_tree
_n = N(_g, 'ShaderNodeTexNoise', i_Scale=60.0, i_Detail=2.0)
_t = [n for n in _g.nodes if n.bl_idname == 'ShaderNodeTexCoord'][0]
L(_g, _t.outputs['Object'], _n.inputs['Vector'])
_r = [n for n in _g.nodes if n.bl_idname == 'ShaderNodeValToRGB'][0]
_m = N(_g, 'ShaderNodeMix', data_type='RGBA', blend_type='OVERLAY', i_Factor=0.55)
L(_g, _r.outputs['Color'], _m.inputs[6]); L(_g, _n.outputs['Color'], _m.inputs[7])
L(_g, _m.outputs[2], _g.nodes['Principled BSDF'].inputs['Base Color'])
# v0.5 nitidez: textura fina de briznas (alto contraste) + manchones grandes + relieve fuerte
_f = N(_g, 'ShaderNodeTexNoise', i_Scale=220.0, i_Detail=3.0, i_Roughness=0.7)
L(_g, _t.outputs['Object'], _f.inputs['Vector'])
_fr = N(_g, 'ShaderNodeValToRGB'); _fr.color_ramp.elements[0].position = 0.35; _fr.color_ramp.elements[1].position = 0.65
_fr.color_ramp.elements[0].color = (0.55, 0.62, 0.40, 1); _fr.color_ramp.elements[1].color = (1.25, 1.2, 0.95, 1)
L(_g, _f.outputs['Fac'], _fr.inputs['Fac'])
_m2 = N(_g, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY', i_Factor=1.0)
L(_g, _m.outputs[2], _m2.inputs[6]); L(_g, _fr.outputs['Color'], _m2.inputs[7])
_p = N(_g, 'ShaderNodeTexNoise', i_Scale=0.04, i_Detail=2.0); L(_g, _t.outputs['Object'], _p.inputs['Vector'])
_pr = N(_g, 'ShaderNodeValToRGB'); _pr.color_ramp.elements[0].color = (0.82, 0.86, 0.70, 1); _pr.color_ramp.elements[1].color = (1.1, 1.05, 0.9, 1)
L(_g, _p.outputs['Fac'], _pr.inputs['Fac'])
_m3 = N(_g, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY', i_Factor=1.0)
L(_g, _m2.outputs[2], _m3.inputs[6]); L(_g, _pr.outputs['Color'], _m3.inputs[7])
L(_g, _m3.outputs[2], _g.nodes['Principled BSDF'].inputs['Base Color'])
_bp = [n for n in _g.nodes if n.bl_idname == 'ShaderNodeBump'][0]
_bm = N(_g, 'ShaderNodeMath', operation='ADD'); L(_g, _f.outputs['Fac'], _bm.inputs[0])
L(_g, _bp.inputs['Height'].links[0].from_socket, _bm.inputs[1]); L(_g, _bm.outputs[0], _bp.inputs['Height']); _bp.inputs['Strength'].default_value = 0.6; _bp.inputs['Distance'].default_value = 0.01
M['paving'] = proc_mat('solado_calcareo', (0.62, 0.52, 0.42), (0.70, 0.60, 0.50), scale=0.6, tiles=(0.4, 0.4, 0.008), tile_mortar=(0.45, 0.40, 0.35), speckle=0.22)
M['plaza'] = proc_mat('solado_plaza', (0.66, 0.53, 0.44), (0.74, 0.62, 0.52), scale=0.6, tiles=(0.8, 0.8, 0.01), tile_mortar=(0.5, 0.45, 0.4), speckle=0.22)
M['ribbon'] = proc_mat('cinta_hormigon_pigmentado', (0.48, 0.35, 0.26), (0.57, 0.43, 0.33), scale=0.5, rough=(0.55, 0.8), bump=0.12, tiles=(3.0, 1.2, 0.006), tile_mortar=(0.45, 0.32, 0.24), speckle=0.22)
M['metal'] = mat('metal_oscuro', (0.10, 0.10, 0.10), 0.45, 1.0)
M['ribbon_side'] = proc_mat('cinta_borde', (0.40, 0.19, 0.12), (0.48, 0.24, 0.15), scale=1.0)
M['concrete'] = proc_mat('hormigon_visto', (0.74, 0.68, 0.60), (0.83, 0.78, 0.70), scale=0.7, rough=(0.6, 0.85), bump=0.08, speckle=0.16)
M['stone'] = proc_mat('piedra_terracota', (0.50, 0.26, 0.17), (0.66, 0.38, 0.26), scale=1.4, rough=(0.65, 0.9), bump=0.2, speckle=0.14)
_st = M['stone'].node_tree
_wv = N(_st, 'ShaderNodeTexWave', wave_type='BANDS', bands_direction='Z', i_Scale=1.6, i_Distortion=3.5, i_Detail=6.0, i_Detail_Scale=1.5)
L(_st, [n for n in _st.nodes if n.bl_idname == 'ShaderNodeTexCoord'][0].outputs['Object'], _wv.inputs['Vector'])
_wr = N(_st, 'ShaderNodeValToRGB'); _wr.color_ramp.elements[0].color = (0.80, 0.74, 0.72, 1); _wr.color_ramp.elements[1].color = (1.12, 1.08, 1.02, 1)
L(_st, _wv.outputs['Fac'], _wr.inputs['Fac'])
_bc = _st.nodes['Principled BSDF'].inputs['Base Color']; _src = _bc.links[0].from_socket
_wm = N(_st, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY', i_Factor=1.0); L(_st, _src, _wm.inputs[6]); L(_st, _wr.outputs['Color'], _wm.inputs[7]); L(_st, _wm.outputs[2], _bc)
M['basin'] = proc_mat('fondo_laguna', (0.40, 0.42, 0.32), (0.54, 0.54, 0.42), scale=0.3, bump=0.3)
M['bank'] = proc_mat('borde_laguna', (0.50, 0.47, 0.42), (0.60, 0.57, 0.50), scale=1.0)
M['brick'] = proc_mat('ladrillo_visto', (0.48, 0.20, 0.12), (0.60, 0.28, 0.17), scale=1.0, tiles=(0.25, 0.065, 0.012), tile_mortar=(0.62, 0.58, 0.52), use_obj=True)
M['marble'] = mat('escultura_marmol', (0.85, 0.84, 0.80), 0.35)
M['steel'] = mat('acero', (0.15, 0.15, 0.15), 0.4, 0.8)
M['zebra'] = mat('pintura_vial', (0.85, 0.85, 0.82), 0.6)

# v0.5: texturas fotograficas (Poly Haven, CC0) si estan disponibles en /tmp/w/tex/<slug>/ ; si no, quedan las procedurales
import glob as _glob
def img_mat(name, folder, size_m, tint=(1, 1, 1), bump_only=False, joints=None):
    def f(*keys):
        for k in keys:
            g = sorted(_glob.glob(os.path.join(folder, f'*{k}*')))
            g = [x for x in g if x.lower().endswith(('.jpg', '.png', '.jpeg', '.exr'))]
            if g: return g[0]
    dif, nor, rou = f('diff', 'col', 'albedo', 'Color'), f('nor_gl', 'normal_gl', 'NormalGL', 'nor'), f('rough', 'Roughness')
    if not dif: return None
    m = mat(name); nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = N(nt, 'ShaderNodeTexCoord'); mp = N(nt, 'ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1 / size_m, 1 / size_m, 1 / size_m); L(nt, tc.outputs['Object'], mp.inputs['Vector'])
    def tex(path, data):
        t = N(nt, 'ShaderNodeTexImage'); t.image = bpy.data.images.load(path, check_existing=True)
        t.projection = 'BOX'; t.projection_blend = 0.25
        if data: t.image.colorspace_settings.name = 'Non-Color'
        L(nt, mp.outputs['Vector'], t.inputs['Vector']); return t
    td = tex(dif, False)
    mx = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY', i_Factor=1.0)
    L(nt, td.outputs['Color'], mx.inputs[6]); mx.inputs[7].default_value = (*tint, 1)
    colsrc = mx.outputs[2]
    if joints:  # juntas de dilatacion (paños de la cinta)
        br = N(nt, 'ShaderNodeTexBrick', i_Scale=1.0, i_Mortar_Size=joints[2], i_Bias=0.0); br.offset = 0.5
        br.inputs['Brick Width'].default_value = joints[0]; br.inputs['Row Height'].default_value = joints[1]
        br.inputs['Color1'].default_value = (1, 1, 1, 1); br.inputs['Color2'].default_value = (0.94, 0.94, 0.94, 1); br.inputs['Mortar'].default_value = (0.45, 0.45, 0.45, 1)
        L(nt, tc.outputs['Object'], br.inputs['Vector'])
        mj = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY', i_Factor=1.0); L(nt, colsrc, mj.inputs[6]); L(nt, br.outputs['Color'], mj.inputs[7]); colsrc = mj.outputs[2]
    L(nt, colsrc, b.inputs['Base Color'])
    if rou: L(nt, tex(rou, True).outputs['Color'], b.inputs['Roughness'])
    if nor:
        nm = N(nt, 'ShaderNodeNormalMap', i_Strength=1.0); L(nt, tex(nor, True).outputs['Color'], nm.inputs['Color']); L(nt, nm.outputs['Normal'], b.inputs['Normal'])
    print('TEXTURA', name, os.path.basename(dif))
    return m
TEXDIR = os.environ.get('TEXDIR', '/tmp/w/tex')
for _k, _slug, _size, _tint in (('concrete', 'concrete_wall_008', 2.5, (1.0, 0.97, 0.92)), ('stone', 'red_plaster_weathered', 2.0, (1, 1, 1)),
                                ('paving', 'square_concrete_pavers', 4.0, (1.62, 1.45, 1.22)), ('plaza', 'patterned_concrete_pavers', 3.0, (1.55, 1.40, 1.18)),
                                ('ribbon', 'concrete_wall_008', 3.0, (1.28, 1.08, 0.88))):
    _d = os.path.join(TEXDIR, _slug)
    if os.path.isdir(_d):
        _m = img_mat(M[_k].name + '_foto', _d, _size, _tint, joints=(3.0, 1.5, 0.008) if _k == 'ribbon' else None)
        if _m: M[_k] = _m

# water
mw = bpy.data.materials.new('agua');
if mw.node_tree is None: mw.use_nodes = True
nt = mw.node_tree; b = nt.nodes['Principled BSDF']
b.inputs['Base Color'].default_value = (0.55, 0.72, 0.62, 1)
b.inputs['Roughness'].default_value = 0.03
b.inputs['IOR'].default_value = 1.333
b.inputs['Transmission Weight'].default_value = 1.0
tc = N(nt, 'ShaderNodeTexCoord')
w1 = N(nt, 'ShaderNodeTexNoise', i_Scale=1.2, i_Detail=6.0, i_Roughness=0.55)
L(nt, tc.outputs['Object'], w1.inputs['Vector'])
w2 = N(nt, 'ShaderNodeTexWave', i_Scale=0.35, i_Distortion=6.0, i_Detail=3.0)
L(nt, tc.outputs['Object'], w2.inputs['Vector'])
mxw = N(nt, 'ShaderNodeMath', operation='ADD'); L(nt, w1.outputs['Fac'], mxw.inputs[0]); L(nt, w2.outputs['Fac'], mxw.inputs[1])
bpw = N(nt, 'ShaderNodeBump', i_Strength=0.12, i_Distance=0.05); L(nt, mxw.outputs[0], bpw.inputs['Height']); L(nt, bpw.outputs['Normal'], b.inputs['Normal'])
M['water'] = mw

# buildings: plaster with window grid driven by UVs (u = metres along wall, v = height)
def building_mat(name, wall):
    m = mat(name, wall, 0.8)
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    uv = N(nt, 'ShaderNodeUVMap')
    sep = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, uv.outputs['UV'], sep.inputs[0])
    def frac_band(inp, period, lo, hi):
        d = N(nt, 'ShaderNodeMath', operation='DIVIDE'); L(nt, inp, d.inputs[0]); d.inputs[1].default_value = period
        f = N(nt, 'ShaderNodeMath', operation='FRACT'); L(nt, d.outputs[0], f.inputs[0])
        a = N(nt, 'ShaderNodeMath', operation='GREATER_THAN'); L(nt, f.outputs[0], a.inputs[0]); a.inputs[1].default_value = lo
        c = N(nt, 'ShaderNodeMath', operation='LESS_THAN'); L(nt, f.outputs[0], c.inputs[0]); c.inputs[1].default_value = hi
        m_ = N(nt, 'ShaderNodeMath', operation='MULTIPLY'); L(nt, a.outputs[0], m_.inputs[0]); L(nt, c.outputs[0], m_.inputs[1])
        return m_.outputs[0]
    wu = frac_band(sep.outputs['X'], 3.6, 0.22, 0.78)
    wv = frac_band(sep.outputs['Y'], 3.0, 0.30, 0.82)
    win = N(nt, 'ShaderNodeMath', operation='MULTIPLY'); L(nt, wu, win.inputs[0]); L(nt, wv, win.inputs[1])
    # Z of UV marks roofs/no windows (UV.y < 0 -> roof)
    gt = N(nt, 'ShaderNodeMath', operation='GREATER_THAN'); L(nt, sep.outputs['Y'], gt.inputs[0]); gt.inputs[1].default_value = 0.6
    win2 = N(nt, 'ShaderNodeMath', operation='MULTIPLY'); L(nt, win.outputs[0], win2.inputs[0]); L(nt, gt.outputs[0], win2.inputs[1])
    glass = N(nt, 'ShaderNodeBsdfPrincipled'); glass.inputs['Base Color'].default_value = (0.05, 0.06, 0.07, 1)
    glass.inputs['Roughness'].default_value = 0.05; glass.inputs['Metallic'].default_value = 0.6
    nz = N(nt, 'ShaderNodeTexNoise', i_Scale=0.6, i_Detail=3.0)
    rp = N(nt, 'ShaderNodeValToRGB'); rp.color_ramp.elements[0].color = (*[c * 0.88 for c in wall], 1); rp.color_ramp.elements[1].color = (*wall, 1)
    L(nt, nz.outputs['Fac'], rp.inputs['Fac']); L(nt, rp.outputs['Color'], b.inputs['Base Color'])
    mix = N(nt, 'ShaderNodeMixShader'); L(nt, win2.outputs[0], mix.inputs[0])
    L(nt, b.outputs[0], mix.inputs[1]); L(nt, glass.outputs[0], mix.inputs[2])
    L(nt, mix.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    return m
M['bld'] = [building_mat('edificio_blanco', (0.86, 0.84, 0.80)), building_mat('edificio_crema', (0.82, 0.76, 0.66)),
            building_mat('edificio_gris', (0.72, 0.71, 0.69))]
M['tower'] = building_mat('torre_ladrillo', (0.55, 0.20, 0.13))

# lattice (perforated shell, timber/terracotta) - voronoi holes in UV space
ml = mat('celosia_velas', (0.50, 0.27, 0.16), 0.55)
nt = ml.node_tree; b = nt.nodes['Principled BSDF']
uv = N(nt, 'ShaderNodeUVMap')
vor = N(nt, 'ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE', i_Scale=2.4)
L(nt, uv.outputs['UV'], vor.inputs['Vector'])
thr = N(nt, 'ShaderNodeMath', operation='GREATER_THAN'); L(nt, vor.outputs['Distance'], thr.inputs[0]); thr.inputs[1].default_value = 0.13
tr = N(nt, 'ShaderNodeBsdfTransparent')
mix = N(nt, 'ShaderNodeMixShader'); L(nt, thr.outputs[0], mix.inputs[0]); L(nt, b.outputs[0], mix.inputs[1]); L(nt, tr.outputs[0], mix.inputs[2])
L(nt, mix.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
M['lattice'] = ml

def alpha_mat(name, img, rough=0.7, sss=0.0, translucent=0.25, emit=0.0):
    m = mat(name, (1, 1, 1), rough)
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    t = N(nt, 'ShaderNodeTexImage'); t.image = bpy.data.images.load(img); t.interpolation = 'Linear'
    L(nt, t.outputs['Color'], b.inputs['Base Color']); L(nt, t.outputs['Alpha'], b.inputs['Alpha'])
    tl = N(nt, 'ShaderNodeBsdfTranslucent'); L(nt, t.outputs['Color'], tl.inputs['Color'])
    mx = N(nt, 'ShaderNodeMixShader', i_Factor=translucent)
    L(nt, b.outputs[0], mx.inputs[1]); L(nt, tl.outputs[0], mx.inputs[2])
    # keep alpha cut via transparent mix
    tr = N(nt, 'ShaderNodeBsdfTransparent'); mx2 = N(nt, 'ShaderNodeMixShader')
    L(nt, t.outputs['Alpha'], mx2.inputs[0]); L(nt, tr.outputs[0], mx2.inputs[1]); L(nt, mx.outputs[0], mx2.inputs[2])
    if emit > 0:
        em = N(nt, 'ShaderNodeEmission', i_Strength=emit); L(nt, t.outputs['Color'], em.inputs['Color'])
        ad = N(nt, 'ShaderNodeAddShader'); L(nt, mx.outputs[0], ad.inputs[0]); L(nt, em.outputs[0], ad.inputs[1])
        L(nt, ad.outputs[0], mx2.inputs[2])
    L(nt, mx2.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    return m
T = f'{GEN}/tex'
M['fol_green'] = alpha_mat('follaje_verde', f'{T}/foliage_green.png')
M['fol_dark'] = alpha_mat('follaje_oscuro', f'{T}/foliage_dark.png')
M['fol_pink'] = alpha_mat('follaje_lapacho', f'{T}/foliage_pink.png', translucent=0.55, emit=0.10)
M['shrub'] = alpha_mat('arbusto_tropical', f'{T}/shrub_tropical.png')
M['shrub_fl'] = alpha_mat('arbusto_flor', f'{T}/shrub_flower.png')
M['frond'] = alpha_mat('hoja_palmera', f'{T}/palm_frond.png', translucent=0.35)
M['grassb'] = alpha_mat('pasto', f'{T}/grass_blades.png', translucent=0.3)
_gp = os.path.join(TEXDIR, 'grass_bermuda_01', 'grass_rgba_2k.png')
GRASS_ATLAS = os.path.exists(_gp)
if GRASS_ATLAS: M['grassb'] = alpha_mat('pasto_bermuda', _gp, translucent=0.35)  # v0.5: matas fotograficas (Poly Haven)
M['bark'] = proc_mat('corteza', (0.22, 0.17, 0.12), (0.33, 0.27, 0.20), scale=4.0, bump=0.5)
M['palmtrunk'] = proc_mat('tronco_palmera', (0.26, 0.23, 0.19), (0.40, 0.36, 0.30), scale=3.0, bump=0.8)

# ---------------------------------------------------------------- mesh helpers
def new_obj(name, bm, material_list, coll):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in material_list: me.materials.append(m)
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    return ob

def tess(poly):
    outer = [Vector((x, y, 0)) for x, y in poly['o']]
    holes = [[Vector((x, y, 0)) for x, y in h] for h in poly.get('h', [])]
    loops = [outer] + holes
    tris = geometry.tessellate_polygon(loops)
    flat = [v for lp in loops for v in lp]
    # v0.2: Blender's tessellator silently drops complex polygons with many holes (left voids in a lagoon).
    # Check covered area and fall back to shapely's constrained Delaunay when coverage is short.
    try:
        import shapely
        from shapely.geometry import Polygon as _SP
        sp = _SP(poly['o'], poly.get('h', [])).buffer(0)
        def _a(t):
            a, b, c = flat[t[0]], flat[t[1]], flat[t[2]]
            return abs((b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y)) / 2
        cov = sum(_a(t) for t in tris)
        if sp.area > 1 and cov < 0.97 * sp.area:
            flat, tris, idx = [], [], {}
            for g in shapely.constrained_delaunay_triangles(sp).geoms:
                cs = list(g.exterior.coords)[:3]
                if (cs[1][0] - cs[0][0]) * (cs[2][1] - cs[0][1]) - (cs[2][0] - cs[0][0]) * (cs[1][1] - cs[0][1]) > 0:
                    cs = cs[::-1]  # clockwise, so the reversed face in add_slab points up
                t = []
                for c in cs:
                    k = (round(c[0], 4), round(c[1], 4))
                    if k not in idx: idx[k] = len(flat); flat.append(Vector((c[0], c[1], 0)))
                    t.append(idx[k])
                tris.append(tuple(t))
            print('tess fallback', round(cov), round(sp.area))
    except Exception as e:
        print('tess check failed', e)
    return flat, tris, loops

def add_slab(bm, uvl, poly, ztop, zbot, side=True, top_mi=0, side_mi=1, wall_uv=False):
    flat, tris, loops = tess(poly)
    vt = [bm.verts.new((v.x, v.y, ztop)) for v in flat]
    for t in tris:
        try:
            f = bm.faces.new((vt[t[2]], vt[t[1]], vt[t[0]]))
        except ValueError:
            continue
        f.material_index = top_mi
        for lp in f.loops:
            lp[uvl].uv = (lp.vert.co.x, lp.vert.co.y)
    if side and ztop - zbot > 1e-3:
        for lp in loops:
            n = len(lp); acc = 0.0
            for i in range(n):
                a = lp[i]; c = lp[(i + 1) % n]
                seg = (c - a).length
                try:
                    f = bm.faces.new((bm.verts.new((a.x, a.y, zbot)), bm.verts.new((c.x, c.y, zbot)),
                                      bm.verts.new((c.x, c.y, ztop)), bm.verts.new((a.x, a.y, ztop))))
                except ValueError:
                    continue
                f.material_index = side_mi
                us = [acc, acc + seg, acc + seg, acc]; vs = [zbot, zbot, ztop, ztop]
                for k, l_ in enumerate(f.loops):
                    l_[uvl].uv = (us[k], vs[k] - zbot) if wall_uv else (us[k], vs[k])
                acc += seg

def slabs(name, polys, ztop, zbot, mats, coll=None, side=True, wall_uv=False):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
    for p in polys:
        add_slab(bm, uvl, p, ztop, zbot, side, 0, 1 if len(mats) > 1 else 0, wall_uv)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj(name, bm, mats, coll or C_GROUND)

# ---------------------------------------------------------------- ground
# continuous base under all land (holes where the lagoons are) so no gap between surfaces can show a void
xs_ = [p[0] for k in ('street', 'block') for q in G[k] for p in q['o']]; ys_ = [p[1] for k in ('street', 'block') for q in G[k] for p in q['o']]
bx0, bx1, by0, by1 = min(xs_) - 400, max(xs_) + 400, min(ys_) - 400, max(ys_) + 400
slabs('base_terreno', [{'o': [[bx0, by0], [bx1, by0], [bx1, by1], [bx0, by1]], 'h': [w_['o'][::-1] for w_ in G['water']]}], -0.01, -0.02, [M['paving']], side=False)
slabs('calles', G['street'], Z_STREET, -0.05, [M['asphalt']])
slabs('veredas_manzanas', G['block'], Z_SIDEWALK, -0.05, [M['sidewalk'], M['concrete']])
slabs('cesped', G['grass'], Z_GRASS, -0.05, [M['grass'], M['concrete']])
slabs('solados', G['paving'], Z_PAVING, -0.05, [M['paving'], M['concrete']])
slabs('plazas', G['plaza'], Z_PLAZA, -0.05, [M['plaza'], M['concrete']])
slabs('cinta', G['ribbon'], Z_RIBBON, -0.05, [M['ribbon'], M['ribbon_side']])
# lagoons: bank walls + stepped basin + water surface
slabs('borde_lagunas', G['water'], Z_SHELF, Z_SHELF - 0.1, [M['basin'], M['bank']], side=False)
bmw = bmesh.new(); uvl = bmw.loops.layers.uv.new('UVMap')
for p in G['water']:
    for lp in [p['o']] + p.get('h', []):
        n = len(lp)
        for i in range(n):
            a = lp[i]; c = lp[(i + 1) % n]
            try:
                bmw.faces.new((bmw.verts.new((a[0], a[1], Z_SHELF - 0.1)), bmw.verts.new((c[0], c[1], Z_SHELF - 0.1)),
                               bmw.verts.new((c[0], c[1], Z_RIBBON)), bmw.verts.new((a[0], a[1], Z_RIBBON))))
            except ValueError:
                pass
new_obj('muros_borde', bmw, [M['bank']], C_GROUND)
slabs('fondo_escalon_1', G['depth1'], Z_D1, Z_D1 - 0.1, [M['basin']], side=False)
slabs('fondo_escalon_2', G['depth2'], Z_D2, Z_D2 - 0.1, [M['basin']], side=False)
# v0.2: lecho continuo de seguridad bajo todo el espejo de agua (evita agua negra donde el corte booleano deja huecos)
slabs('lecho_continuo', G['water'], Z_D2 - 0.12, Z_D2 - 0.22, [M['basin']], side=False)
# walls of pits (from shelf down)
for nm, polys, ztop, zbot in (('talud_1', G['depth1'], Z_SHELF, Z_D1), ('talud_2', G['depth2'], Z_D1, Z_D2)):
    bm = bmesh.new()
    for p in polys:
        for lp in [p['o']] + p.get('h', []):
            n = len(lp)
            for i in range(n):
                a = lp[i]; c = lp[(i + 1) % n]
                try:
                    bm.faces.new((bm.verts.new((a[0], a[1], zbot)), bm.verts.new((c[0], c[1], zbot)),
                                  bm.verts.new((c[0], c[1], ztop)), bm.verts.new((a[0], a[1], ztop))))
                except ValueError:
                    pass
    new_obj(nm, bm, [M['basin']], C_GROUND)
# shelf with holes for pits: simplest approach - shelf slab hidden where pits are (pits are below, shelf above would hide them)
# -> rebuild shelf as water polys minus depth1 using holes is complex; instead make shelf only a ring by boolean
shelf = bpy.data.objects['borde_lagunas']
pit = bpy.data.objects['fondo_escalon_1']
cutter = slabs('_cut1', G['depth1'], Z_SHELF + 0.05, Z_SHELF - 0.2, [M['basin']], side=True)
mod = shelf.modifiers.new('cut', 'BOOLEAN'); mod.object = cutter; mod.operation = 'DIFFERENCE'; mod.solver = 'EXACT'
bpy.context.view_layer.objects.active = shelf; bpy.ops.object.modifier_apply(modifier='cut')
pit1 = bpy.data.objects['fondo_escalon_1']
cutter2 = slabs('_cut2', G['depth2'], Z_D1 + 0.05, Z_D1 - 0.25, [M['basin']], side=True)
mod = pit1.modifiers.new('cut', 'BOOLEAN'); mod.object = cutter2; mod.operation = 'DIFFERENCE'; mod.solver = 'EXACT'
bpy.context.view_layer.objects.active = pit1; bpy.ops.object.modifier_apply(modifier='cut')
for o in (cutter, cutter2): bpy.data.objects.remove(o)

water = slabs('agua', G['water'], Z_WATER, Z_WATER, [M['water']], side=False)
water.visible_shadow = False  # let sunlight reach the lagoon bed (no refractive caustics in Cycles)

# bridges / piers over water (+0,50) with parapets
bmb = bmesh.new(); uvl = bmb.loops.layers.uv.new('UVMap')
for p in G['bridge']:
    add_slab(bmb, uvl, p, Z_BRIDGE, Z_BRIDGE - 0.35, True, 0, 1)
new_obj('puentes_muelles', bmb, [M['ribbon'], M['concrete']], C_ARCH)
bmp = bmesh.new(); uvl = bmp.loops.layers.uv.new('UVMap')
def wall_along(bm, pts, z0, h, th, closed=True):
    n = len(pts)
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        a = Vector((*pts[i], 0)); c = Vector((*pts[(i + 1) % n], 0))
        d = c - a
        if d.length < 0.05: continue
        nrm = Vector((-d.y, d.x, 0)).normalized() * th / 2
        q = [a - nrm, c - nrm, c + nrm, a + nrm]
        vb = [bm.verts.new((v.x, v.y, z0)) for v in q]; vt = [bm.verts.new((v.x, v.y, z0 + h)) for v in q]
        for f in ((vb[0], vb[1], vt[1], vt[0]), (vb[1], vb[2], vt[2], vt[1]), (vb[2], vb[3], vt[3], vt[2]), (vb[3], vb[0], vt[0], vt[3]), tuple(vt)):
            try: bm.faces.new(f)
            except ValueError: pass
for pl in G['parapets']:
    wall_along(bmp, pl, Z_BRIDGE, 0.95, 0.18, closed=False)
new_obj('parapetos', bmp, [M['concrete']], C_ARCH)

# crosswalks (cebras) on streets crossed by the ribbon - generated stripes along the ribbon gaps are approximated
# (the plan shows zebra crossings at the two avenue crossings; added in features below)


# road paint from the plan (zebra crossings where the cinta crosses the avenues)
if G.get('paint'):
    slabs('pintura_vial', G['paint'], Z_STREET + 0.006, Z_STREET, [M['zebra']], side=False)
# benches (DWG layer A_MOBILIARIO): concrete benches 0.45 m high along each drawn line
bmn = bmesh.new()
for pl in G.get('benches', []):
    tot = sum(math.dist(pl[i], pl[i + 1]) for i in range(len(pl) - 1))
    if tot < 0.8 or tot > 40: continue
    wall_along(bmn, pl, Z_RIBBON, 0.45, 0.45, closed=False)
new_obj('bancos', bmn, [M['concrete']], C_ARCH)

# ---------------------------------------------------------------- buildings (context, interpretive heights)
BIGLOTS = []
bmB = [bmesh.new() for _ in M['bld']]
uvB = [b_.loops.layers.uv.new('UVMap') for b_ in bmB]
for lot in G['lots']:
    a = lot['a']
    if a > 2500:
        BIGLOTS.append(lot); continue
    cx, cy = lot['c']
    r = random.random()
    if a < 40: h = 3.2
    elif r < 0.55: h = random.choice([3.2, 3.6, 4.2])
    elif r < 0.85: h = random.choice([6.0, 6.6, 7.2])
    elif r < 0.96: h = random.choice([9.0, 10.5, 12.0])
    else: h = random.choice([15.0, 18.0, 21.0])  # section A-A shows 14 m and 21 m volumes
    k = random.randrange(len(bmB))
    add_slab(bmB[k], uvB[k], {'o': lot['o'], 'h': []}, Z_SIDEWALK + h, Z_SIDEWALK, True, 0, 0, wall_uv=True)
for i, b_ in enumerate(bmB):
    # roof faces: give UV y<0 so no windows
    uvl = uvB[i]
    for f in b_.faces:
        if f.normal.z > 0.5 or abs(f.calc_center_median().z - Z_SIDEWALK) < 0.01:
            for l_ in f.loops: l_[uvl].uv = (l_.vert.co.x, -1)
    bmesh.ops.recalc_face_normals(b_, faces=b_.faces)
    new_obj(f'edificios_{i}', b_, [M['bld'][i]], C_BUILD)

slabs('terrenos_baldios', [{'o': l['o'], 'h': []} for l in BIGLOTS], Z_SIDEWALK + 0.01, Z_SIDEWALK - 0.1, [M['grass']], side=False)
# red brick towers seen in every render (positions interpretive, chosen from the aerial render)
TOWERS = [(-150, 120, 34), (-160, 20, 30), (150, -120, 38), (-140, -230, 27), (150, 230, 32), (120, -330, 30)]
bmT = bmesh.new(); uvT = bmT.loops.layers.uv.new('UVMap')
for x, y, h in TOWERS:
    w2, d2 = 9, 12
    add_slab(bmT, uvT, {'o': [[x - w2, y - d2], [x + w2, y - d2], [x + w2, y + d2], [x - w2, y + d2]], 'h': []}, Z_SIDEWALK + h, Z_SIDEWALK, True, 0, 0, wall_uv=True)
for f in bmT.faces:
    if f.normal.z > 0.5:
        for l_ in f.loops: l_[uvT].uv = (0, -1)
new_obj('torres_ladrillo', bmT, [M['tower']], C_BUILD)

# ---------------------------------------------------------------- architecture: lifted shells of the "cinta"
def shell(name, outline, contact, hmax, power=1.6, thick=0.22, material=None, contact_line=None, base_z=Z_RIBBON, res=0.6, holes=None, uv_scale=1.0, bevel=True):
    """Thin shell over a planar outline. Height grows from a ground-contact point/line to hmax
    at the farthest point (the 'cinta' peeling up from the ground, as in Corte A-A)."""
    poly = {'o': outline, 'h': holes or []}
    flat, tris, loops = tess(poly)
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
    # densify by subdividing triangles
    vs = [bm.verts.new((v.x, v.y, 0)) for v in flat]
    fs = []
    for t in tris:
        try: fs.append(bm.faces.new((vs[t[0]], vs[t[1]], vs[t[2]])))
        except ValueError: pass
    edges = list(bm.edges)
    for _ in range(6):
        long_e = [e for e in bm.edges if e.calc_length() > res]
        if not long_e: break
        bmesh.ops.subdivide_edges(bm, edges=long_e, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=bm.faces)
    def dist(p):
        if contact_line:
            best = 1e9
            for i in range(len(contact_line) - 1):
                a = Vector((*contact_line[i], 0)); c = Vector((*contact_line[i + 1], 0))
                q = geometry.intersect_point_line(p, a, c)
                t = max(0, min(1, q[1])); best = min(best, (p - (a + (c - a) * t)).length)
            return best
        return (p - Vector((*contact, 0))).length
    dmax = max(dist(Vector((v.co.x, v.co.y, 0))) for v in bm.verts)
    for v in bm.verts:
        d = dist(Vector((v.co.x, v.co.y, 0))) / dmax
        v.co.z = base_z + 0.05 + hmax * (d ** power)
    # v0.5: UV en metros sobre la superficie (para celosias) + capa ST con la distancia al borde (marco macizo)
    from shapely.geometry import Polygon as _SP, Point as _Pt
    _sp = _SP(outline, holes or []).buffer(0); _bd = _sp.boundary
    stl = bm.loops.layers.uv.new('ST')
    for f in bm.faces:
        for l_ in f.loops:
            co = l_.vert.co
            l_[uvl].uv = (co.x * uv_scale, (co.y + 0.8 * co.z) * uv_scale)
            l_[stl].uv = (0.5, 0.5 * min(1.0, _bd.distance(_Pt(co.x, co.y)) / 2.2))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(name, bm, [material or M['concrete']], C_ARCH)
    sol = ob.modifiers.new('espesor', 'SOLIDIFY'); sol.thickness = thick; sol.offset = 0
    if bevel:
        bv = ob.modifiers.new('canto', 'BEVEL'); bv.width = min(0.12, thick * 0.3); bv.segments = 3; bv.limit_method = 'ANGLE'
    for p in ob.data.polygons: p.use_smooth = True
    return ob

def pts_of(cluster_idx):
    return PROJ[cluster_idx]

import itertools
def chain(segs, tol=0.6):
    """join polylines of a cluster into one closed outline (greedy)"""
    segs = [list(map(tuple, s)) for s in segs]
    out = segs.pop(0)
    while segs:
        end = Vector((*out[-1], 0)); best = None
        for i, s in enumerate(segs):
            for rev in (False, True):
                st = Vector((*(s[-1] if rev else s[0]), 0))
                d = (st - end).length
                if best is None or d < best[0]: best = (d, i, rev)
        d, i, rev = best
        s = segs.pop(i)
        out += (s[::-1] if rev else s)[1:] if d < tol else (s[::-1] if rev else s)
    if (Vector((*out[0], 0)) - Vector((*out[-1], 0))).length < tol: out = out[:-1]
    # remove near duplicates
    clean = [out[0]]
    for p in out[1:]:
        if (Vector((*p, 0)) - Vector((*clean[-1], 0))).length > 0.05: clean.append(p)
    return [list(p) for p in clean]

def cluster_bbox(i):
    xs = [p[0] for s in PROJ[i] for p in s]; ys = [p[1] for s in PROJ[i] for p in s]
    return min(xs), min(ys), max(xs), max(ys)

def find_cluster(x, y):
    best = None
    for i in range(len(PROJ)):
        x0, y0, x1, y1 = cluster_bbox(i)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        d = math.hypot(cx - x, cy - y)
        if best is None or d < best[0]: best = (d, i)
    return best[1]

# ---- v0.5: celosia de perforaciones ovaladas (render 1). UV 'UVMap' = metros (a lo largo, a lo ancho);
# UV 'ST' = (t, s) normalizados para dejar un marco macizo en los bordes y achicar los huecos hacia ellos.
def oval_lattice_mat(name, col, ca=1.15, cb=0.72, rx=0.40, ry=0.33, tex_slug=None):
    m = mat(name, col, 0.72)
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    uv = N(nt, 'ShaderNodeUVMap'); uv.uv_map = 'UVMap'
    st = N(nt, 'ShaderNodeUVMap'); st.uv_map = 'ST'
    sp = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, uv.outputs['UV'], sp.inputs[0])
    ss = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, st.outputs['UV'], ss.inputs[0])
    def M_(op, a, b_=None, c=None):
        n = N(nt, 'ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b_, c)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: L(nt, v, n.inputs[i])
        return n.outputs[0]
    ua = M_('DIVIDE', sp.outputs['X'], ca); vb = M_('DIVIDE', sp.outputs['Y'], cb)
    row = M_('FLOOR', vb); off = M_('MULTIPLY', M_('FLOORED_MODULO', row, 2.0), 0.5)
    fu = M_('SUBTRACT', M_('FRACT', M_('ADD', ua, off)), 0.5)
    fv = M_('SUBTRACT', M_('FRACT', vb), 0.5)
    d = M_('SQRT', M_('ADD', M_('POWER', M_('DIVIDE', fu, rx), 2.0), M_('POWER', M_('DIVIDE', fv, ry), 2.0)))
    s_ = ss.outputs['Y']; t_ = ss.outputs['X']
    ms = M_('MINIMUM', s_, M_('SUBTRACT', 1.0, s_)); mt = M_('MINIMUM', t_, M_('SUBTRACT', 1.0, t_))
    ks = M_('MINIMUM', M_('MAXIMUM', M_('MULTIPLY', M_('SUBTRACT', ms, 0.07), 4.0), 0.0), 1.0)
    kt = M_('MINIMUM', M_('MAXIMUM', M_('MULTIPLY', M_('SUBTRACT', mt, 0.015), 25.0), 0.0), 1.0)
    k = M_('MULTIPLY', M_('POWER', ks, 0.6), kt)
    hole = M_('LESS_THAN', d, k)
    alpha = M_('SUBTRACT', 1.0, hole)
    L(nt, alpha, b.inputs['Alpha'])
    # tono: leve variacion para que no quede plano
    nz = N(nt, 'ShaderNodeTexNoise', i_Scale=0.9, i_Detail=6.0); L(nt, uv.outputs['UV'], nz.inputs['Vector'])
    rp = N(nt, 'ShaderNodeValToRGB'); rp.color_ramp.elements[0].color = (*[c * 0.82 for c in col], 1); rp.color_ramp.elements[1].color = (*[min(1, c * 1.12) for c in col], 1)
    L(nt, nz.outputs['Fac'], rp.inputs['Fac']); L(nt, rp.outputs['Color'], b.inputs['Base Color'])
    if tex_slug and os.path.isdir(os.path.join(TEXDIR, tex_slug)):  # v0.5: textura fotografica sobre la lamina
        d_ = os.path.join(TEXDIR, tex_slug)
        fd = sorted(_glob.glob(d_ + '/*diff*'))[0]; fn = (sorted(_glob.glob(d_ + '/*nor_gl*')) or [None])[0]
        mp_ = N(nt, 'ShaderNodeMapping'); mp_.inputs['Scale'].default_value = (0.4, 0.4, 0.4); L(nt, uv.outputs['UV'], mp_.inputs['Vector'])
        ti = N(nt, 'ShaderNodeTexImage'); ti.image = bpy.data.images.load(fd, check_existing=True); L(nt, mp_.outputs['Vector'], ti.inputs['Vector'])
        gm = N(nt, 'ShaderNodeRGBToBW'); L(nt, ti.outputs['Color'], gm.inputs['Color'])
        gr_ = N(nt, 'ShaderNodeMapRange', i_From_Min=0.2, i_From_Max=0.6, i_To_Min=0.7, i_To_Max=1.2); L(nt, gm.outputs['Val'], gr_.inputs['Value'])
        mm = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY', i_Factor=1.0); L(nt, rp.outputs['Color'], mm.inputs[6]); L(nt, gr_.outputs['Result'], mm.inputs[7])
        L(nt, mm.outputs[2], b.inputs['Base Color'])
        if fn:
            tn = N(nt, 'ShaderNodeTexImage'); tn.image = bpy.data.images.load(fn, check_existing=True); tn.image.colorspace_settings.name = 'Non-Color'
            L(nt, mp_.outputs['Vector'], tn.inputs['Vector']); nm_ = N(nt, 'ShaderNodeNormalMap', i_Strength=0.8); L(nt, tn.outputs['Color'], nm_.inputs['Color']); L(nt, nm_.outputs['Normal'], b.inputs['Normal'])
    return m
M['lattice_oval'] = oval_lattice_mat('celosia_ovalada_terracota', (0.36, 0.19, 0.11), rx=0.42, ry=0.36, tex_slug='red_plaster_weathered')

M['lattice_light'] = oval_lattice_mat('celosia_hormigon_claro', (0.74, 0.68, 0.60), ca=0.95, cb=0.62, rx=0.38, ry=0.34, tex_slug='concrete_wall_008')
M['lattice_dark'] = oval_lattice_mat('celosia_terracota_oscura', (0.26, 0.14, 0.09), ca=1.0, cb=0.7, rx=0.40, ry=0.36, tex_slug='red_plaster_weathered')

SHELLS = []
def try_shell(name, near, **kw):
    i = find_cluster(*near)
    segs = PROJ[i]
    outlines = []
    # several separate closed polylines may exist in a cluster; chain all, then also try each one alone
    if len(segs) == 1 or kw.pop('each', False):
        outlines = [chain([s]) for s in segs if len(s) > 3]
    else:
        outlines = [chain(segs)]
    obs = []
    for k, o in enumerate(outlines):
        if len(o) < 3: continue
        try:
            obs.append(shell(f'{name}_{k}', o, **kw))
        except Exception as e:
            print('shell fail', name, e)
    SHELLS.extend(obs)
    return obs

# San Expedito: perforated "vela" over the grotto, low at the east edge, rising to ~4.5 m on the water side (Corte A-A)
# v0.2 (renders 3 y 5): vela triangular de hormigon claro que toca el suelo en su punta sur y se eleva hacia el agua
try_shell('vela_san_expedito', (-12, -222), contact=(-12.7, -244.8), hmax=8.0, power=1.05, thick=0.4, material=M['lattice_light'])  # v0.5: perforada (Corte A-A, render 3)
# Area Ecumenica: concrete shell rising to ~6 m (Corte A-A)
# v0.2 (renders 2 y 5): cascara de hormigon que nace en el vertice este y se levanta sobre las gradas hacia el agua
try_shell('cubierta_ecumenica', (-20, -292), contact=(4.3, -303.0), hmax=7.5, power=1.25, thick=0.7)  # v0.5: canto grueso y redondeado (render 2)
# North tip (Bosque de Lapachos / Aguas Danzantes access): perforated horn rising to ~8 m (render 1)
# v0.2 (renders 1, 3 y 5): velas perforadas gemelas, altas y afiladas hacia la punta sobre el agua
# El contorno del DWG es abierto: se cierra con un concave hull de sus lineas y se resta el triangulo interior (patio).
# Apoya en la punta este (sobre el agua) y sus dos brazos suben hasta ~14 m como cuernos (render 1).
def _vela_norte():
    import shapely
    from shapely.geometry import LineString, MultiPoint, Polygon as SP
    from shapely.ops import unary_union
    segs = [LineString(s_) for s_ in PROJ[find_cluster(72, 178)] if len(s_) > 1]
    pts = []
    for s_ in segs:
        n = max(2, int(s_.length / 0.5)); pts += [s_.interpolate(i / n, normalized=True) for i in range(n + 1)]
    hull = shapely.concave_hull(MultiPoint(pts), ratio=0.15)
    tri = [g for g in getattr(unary_union([s_.buffer(0.35) for s_ in segs]), 'geoms', []) if len(g.interiors)]
    holes = [[list(c) for c in SP(t.interiors[0]).buffer(0.3).exterior.coords[:-1]] for t in tri]
    o = [list(c) for c in hull.exterior.coords[:-1]]
    SHELLS.append(shell('vela_norte', o, contact=(91.6, 173.5), hmax=14.0, power=1.6, thick=0.3, material=M['lattice_dark']))  # v0.5: sin patio interior, dos picos (render 5)
_vela_norte()
# Aula Abierta canopies
try_shell('cubierta_aula_abierta', (-110, -515), contact=(-146, -528), hmax=6.0, power=1.2, thick=0.35, each=True)

def flat_roof(name, outline, z, thick=0.35, material=None):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
    add_slab(bm, uvl, {'o': outline, 'h': []}, z, z - thick, True, 0, 0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj(name, bm, [material or M['concrete']], C_ARCH)

def _polyline_param(curve):
    """returns function p -> (arc fraction of closest point, distance) for a polyline"""
    P = [Vector((x, y, 0)) for x, y in curve]
    acc = [0.0]
    for i in range(1, len(P)): acc.append(acc[-1] + (P[i] - P[i - 1]).length)
    Ltot = acc[-1]
    def f(p):
        best = (1e9, 0.0)
        for i in range(len(P) - 1):
            a, c = P[i], P[i + 1]
            q, tt = geometry.intersect_point_line(p, a, c)
            tt = max(0.0, min(1.0, tt)); q = a + (c - a) * tt
            dd = (p - q).length
            if dd < best[0]: best = (dd, (acc[i] + tt * (acc[i + 1] - acc[i])) / Ltot)
        return best[1], best[0]
    return f, Ltot

def horn_sail(name, outline, west, east, contact_at_start, H, power=1.5, low=0.0, thick=0.16, res=0.45, material=None):
    """Vela-cuerno: la planta del DWG es la proyeccion de la vela. Apoya en un extremo (t=0) y sube hasta H en el otro;
    el borde 'east' sube mas que el 'west' (la lamina se inclina, como en el render 1)."""
    flat, tris, loops = tess({'o': outline, 'h': []})
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap'); stl = bm.loops.layers.uv.new('ST')
    vs = [bm.verts.new((v.x, v.y, 0)) for v in flat]
    for t in tris:
        try: bm.faces.new((vs[t[0]], vs[t[1]], vs[t[2]]))
        except ValueError: pass
    for _ in range(8):
        long_e = [e for e in bm.edges if e.calc_length() > res]
        if not long_e: break
        bmesh.ops.subdivide_edges(bm, edges=long_e, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=bm.faces)
    fw, Lw = _polyline_param(west); fe, Le = _polyline_param(east)
    Lm = 0.5 * (Lw + Le)
    data = {}
    for v in bm.verts:
        p = Vector((v.co.x, v.co.y, 0))
        tw, dw = fw(p); te, de = fe(p)
        s = dw / max(1e-6, dw + de)
        t = tw * (1 - s) + te * s
        if not contact_at_start: t = 1 - t
        data[v.index] = (t, s, dw)
        v.co.z = Z_RIBBON + 0.04 + H * (t ** power) * (low + (1 - low) * s ** 1.25)
    for f in bm.faces:
        for l_ in f.loops:
            t, s, dw = data[l_.vert.index]
            l_[uvl].uv = (t * Lm, math.hypot(dw, l_.vert.co.z - Z_RIBBON))
            l_[stl].uv = (t, s)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(name, bm, [material or M['lattice_oval']], C_ARCH)
    sol = ob.modifiers.new('espesor', 'SOLIDIFY'); sol.thickness = thick; sol.offset = 0
    for p_ in ob.data.polygons: p_.use_smooth = True
    return ob

# Pabellon (v0.5, renders 1 y 3): las dos laminas curvas de la orilla este (DWG, capa de proyecciones) son
# VELAS-CUERNO perforadas que se cruzan: la exterior apoya al norte y sube hacia el sur; la interior apoya al
# sur y sube hasta su punta afilada al norte. Alturas leidas del render 1 (~15 m y ~13 m).
def _velas_pabellon():
    A_, B_ = PROJ[find_cluster(58, 50)], PROJ[find_cluster(55, 15)]
    c11 = A_ if any(abs(p[1] - 74.5) < 0.5 for s in A_ for p in s) else B_
    c12 = B_ if c11 is A_ else A_
    def seg(cl, a):  # polyline of cluster cl whose first or last point is closest to a
        best = min(cl, key=lambda s: min(math.hypot(s[0][0] - a[0], s[0][1] - a[1]), math.hypot(s[-1][0] - a[0], s[-1][1] - a[1])) + (0 if len(s) > 2 else 100))
        return best if math.hypot(best[0][0] - a[0], best[0][1] - a[1]) < math.hypot(best[-1][0] - a[0], best[-1][1] - a[1]) else best[::-1]
    # exterior (A): oeste = (58,62.8)->(45.4,27.8)->(59.9,-6) ; este = (64.9,65.5)->(54.1,29.7)->(64.9,6.8)
    wA = seg(c11, (58.0, 62.8)) + seg(c12, (45.4, 27.8))[1:]
    eA = seg(c11, (64.9, 65.5)) + seg(c12, (54.1, 29.7))[1:]
    oA = wA + eA[::-1]
    # interior (B): oeste = (70.4,74.5)->(49.9,35.6)->(55.3,6.3) ; este = (72.2,72.9)->(63.1,20.2) + cierre a (55.3,6.3)
    wB = seg(c11, (70.4, 74.5)) + seg(c12, (49.9, 35.6))[1:]
    eB = seg(c11, (72.2, 72.9)) + [list(wB[-1])]
    oB = wB + eB[::-1]
    print('velas pabellon', len(oA), len(oB), wA[0], wA[-1], wB[0], wB[-1])
    SHELLS.append(horn_sail('vela_pabellon_exterior', oA, wA, eA, contact_at_start=True, H=15.0, power=1.5))
    SHELLS.append(horn_sail('vela_pabellon_interior', oB, wB, eB, contact_at_start=False, H=12.5, power=1.5))
_velas_pabellon()

# Pabellon de murales (v0.5, render 1 a la derecha): losa gruesa de hormigon en voladizo sobre volumenes de piedra
# terracota, a lo largo de la franja de la cinta junto a la calle (DWG: linea de proyeccion x 89-98, y -12..60).
EXCL = []
def _pabellon_murales():
    from shapely.geometry import Polygon as _SP, box as _box
    from shapely.ops import unary_union as _uu
    l6 = PROJ[find_cluster(95, 25)][0]
    l6 = sorted(l6, key=lambda p: p[1])
    region = _SP([(l6[0][0], l6[0][1] - 3.5)] + [tuple(p) for p in l6] + [(l6[-1][0], l6[-1][1]), (106, l6[-1][1]), (106, l6[0][1] - 3.5)]).buffer(0)
    # contorno limpio: la linea de proyeccion del DWG (borde oeste) y su paralela a 5,8 m hacia la calle
    from shapely.geometry import LineString as _L0
    ln = _L0([(p_[0], p_[1] - 0.0) for p_ in l6])
    ln = _L0([ln.interpolate(i / 80, normalized=True) for i in range(81)])
    off = ln.offset_curve(-5.8, quad_segs=8, join_style=1)
    oc = list(off.coords)
    if math.hypot(oc[0][0] - ln.coords[0][0], oc[0][1] - ln.coords[0][1]) > math.hypot(oc[-1][0] - ln.coords[0][0], oc[-1][1] - ln.coords[0][1]): oc = oc[::-1]
    slab = _SP(list(ln.coords) + oc[::-1]).buffer(0)
    EXCL.append(slab.buffer(0.8))
    zt = Z_RIBBON + 4.4
    flat_roof('pabellon_murales_losa', [list(c) for c in slab.exterior.coords[:-1]], zt, 0.75)
    # volumenes: banda este, retirada 0.9 m del borde de la losa, con pasos cada ~11 m
    from shapely.affinity import translate as _tr
    from shapely.geometry import LineString as _LS
    west_band = _LS(l6).buffer(3.0, cap_style=2)
    vol = slab.buffer(-0.9).difference(west_band)
    cuts = _uu([_box(80, y, 110, y + 2.2) for y in range(-8, 60, 11)])
    vol = vol.difference(cuts)
    for j, pg in enumerate(getattr(vol, 'geoms', [vol])):
        if pg.geom_type != 'Polygon' or pg.area < 4: continue
        bmw = bmesh.new(); uvw = bmw.loops.layers.uv.new('UVMap')
        add_slab(bmw, uvw, {'o': [list(c) for c in pg.simplify(0.1).exterior.coords[:-1]], 'h': []}, zt - 0.75, Z_RIBBON, True, 0, 0, wall_uv=True)
        bmesh.ops.recalc_face_normals(bmw, faces=bmw.faces)
        new_obj(f'pabellon_murales_volumen_{j}', bmw, [M['stone']], C_ARCH)
    print('pabellon murales', round(slab.area), 'm2')
_pabellon_murales()

# columns + brick service volume under the pabellon (interpretive)
bmc = bmesh.new()
def column(bm, x, y, z0, z1, r=0.15):
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=r, radius2=r, depth=z1 - z0,
                          matrix=Matrix.Translation((x, y, (z0 + z1) / 2)))
# Mirador escultorico: elevated ramp from +0,10 (NE) to +3,00 (SW, DWG level) over the water
imr = find_cluster(50, -88)
for s in PROJ[imr]:
    o = chain([s])
    if len(o) < 3: continue
    ob = shell('rampa_mirador_escultorico', o, contact=(76.5, -50.5), hmax=2.9, power=1.0, thick=0.4, base_z=Z_RIBBON - 0.05, material=M['concrete'])
    # parapets following the ramp
    me = ob.data
    xs = [v.co for v in me.vertices]
    a = Vector((76.5, -50.5, 0)); b2 = Vector((26.6, -127.0, 0)); dvec = (b2 - a); Lr = dvec.length; dn = dvec.normalized()
    side = Vector((-dn.y, dn.x, 0)) * 1.75
    bmr = bmesh.new()
    for sgn in (-1, 1):
        prev = None
        for t in [i / 40 for i in range(41)]:
            p = a + dvec * t + side * sgn
            z = Z_RIBBON + 2.9 * t + 0.25
            if prev is not None:
                q = [prev, p]
                vb = [bmr.verts.new((q[0].x, q[0].y, q[0].z)), bmr.verts.new((q[1].x, q[1].y, z))]
                vt = [bmr.verts.new((q[1].x, q[1].y, z + 1.0)), bmr.verts.new((q[0].x, q[0].y, q[0].z + 1.0))]
                bmr.faces.new((vb[0], vb[1], vt[0], vt[1]))
            prev = Vector((p.x, p.y, z))
        for t in [i / 8 for i in range(1, 8)]:
            p = a + dvec * t
            column(bmc, p.x, p.y, Z_WATER - 1.2, Z_RIBBON + 2.9 * t - 0.2, 0.22)
    ob2 = new_obj('baranda_mirador', bmr, [M['concrete']], C_ARCH)
    sol = ob2.modifiers.new('espesor', 'SOLIDIFY'); sol.thickness = 0.15
new_obj('columnas', bmc, [M['concrete']], C_ARCH)

# Amphitheatre "inundable": stepped seating going down into the water, facing the floating stage
def arc_steps(cx, cy, r0, a0, a1, n, w, z0, dz, name):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
    for i in range(n):
        ri = r0 + i * w; ro = ri + w
        z = z0 - i * dz
        seg = 48
        ring = []
        for j in range(seg + 1):
            a = a0 + (a1 - a0) * j / seg
            ring.append((math.cos(a), math.sin(a)))
        outline = [[cx + ro * c, cy + ro * s] for c, s in ring] + [[cx + ri * c, cy + ri * s] for c, s in ring[::-1]]
        add_slab(bm, uvl, {'o': outline, 'h': []}, z, Z_D1, True, 0, 0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj(name, bm, [M['concrete']], C_ARCH)
# steps (DWG levels +0,10 / +-0,00 / -0,30 / -0,60) around the hook, centre near the stage
arc_steps(-38.0, 42.0, 9.0, math.radians(185), math.radians(300), 4, 1.6, 0.10, 0.25, 'anfiteatro_inundable')[0:0] if False else arc_steps(-38.0, 42.0, 9.0, math.radians(185), math.radians(300), 4, 1.6, 0.10, 0.25, 'anfiteatro_inundable')
# Floating stage "El Camalote": crescent platform (plan) slightly above water
flat_roof('escenario_flotante', [[-48.3, 47.5], [-44, 49.6], [-38, 48.5], [-32.5, 45], [-29.5, 41.5], [-31.5, 39.0], [-36.0, 40.6], [-41.5, 42.0], [-46.5, 43.2]], Z_WATER + 0.55, 0.5, M['ribbon'])

# v0.3 (renders 2 y 4): arco-pasarela de hormigon sobre el anfiteatro inundable. No hay contorno en el DWG:
# la ubicacion y la directriz son interpretacion (cuerda de la laguna que pasa sobre el escenario flotante).
def arco_pasarela(c=(-38.9, 44.5), ang=125.0, w=3.2, rise=7.0, th=0.45, n=60):
    from shapely.geometry import Polygon as _SP, Point as _Pt
    from shapely.ops import unary_union as _uu
    Wt = _uu([_SP(p['o'], p.get('h', [])).buffer(0) for p in G['water']])
    d = Vector((math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0))
    def shore(sg):
        for k in range(0, 200):
            q = (c[0] + sg * 0.5 * k * d.x, c[1] + sg * 0.5 * k * d.y)
            if not Wt.contains(_Pt(q)): return 0.5 * k + 2.0
        return 30.0
    a = Vector((c[0], c[1], 0)) - d * shore(-1); b = Vector((c[0], c[1], 0)) + d * shore(1)
    span = (b - a).length; side = Vector((-d.y, d.x, 0)) * (w / 2)
    bm = bmesh.new(); rows = []
    for k in range(n + 1):
        t = k / n; p = a + (b - a) * t
        z = Z_RIBBON + rise * math.sin(math.pi * t)
        rows.append([bm.verts.new((p.x - side.x, p.y - side.y, z)), bm.verts.new((p.x + side.x, p.y + side.y, z))])
    for k in range(n):
        bm.faces.new((rows[k][0], rows[k + 1][0], rows[k + 1][1], rows[k][1]))
    ob = new_obj('arco_pasarela', bm, [M['concrete']], C_ARCH)
    sol = ob.modifiers.new('espesor', 'SOLIDIFY'); sol.thickness = th; sol.offset = -1
    for p_ in ob.data.polygons: p_.use_smooth = True
    # barandas metalicas finas a ambos lados
    bmr = bmesh.new()
    for sg in (-1, 1):
        for k in range(n):
            t0, t1 = k / n, (k + 1) / n
            p0 = a + (b - a) * t0 + side * sg * 0.95; p1 = a + (b - a) * t1 + side * sg * 0.95
            z0 = Z_RIBBON + rise * math.sin(math.pi * t0); z1 = Z_RIBBON + rise * math.sin(math.pi * t1)
            v = [bmr.verts.new((p0.x, p0.y, z0 + 1.0)), bmr.verts.new((p1.x, p1.y, z1 + 1.0)),
                 bmr.verts.new((p1.x, p1.y, z1 + 1.06)), bmr.verts.new((p0.x, p0.y, z0 + 1.06))]
            bmr.faces.new(v)
            if k % 3 == 0:
                bmesh.ops.create_cone(bmr, cap_ends=True, segments=6, radius1=0.025, radius2=0.025, depth=1.0,
                                      matrix=Matrix.Translation((p0.x, p0.y, z0 + 0.5)))
    new_obj('baranda_arco', bmr, [M['metal'] if 'metal' in M else M['concrete']], C_ARCH)
    print('ARCO', [round(a.x, 1), round(a.y, 1)], [round(b.x, 1), round(b.y, 1)], 'span', round(span, 1))
arco_pasarela()
# ---------------------------------------------------------------- sculptures (DWG pedestal circles)
SCULPT = [(0.0, -140.9), (-46.3, -141.9), (-28.3, -128.1), (-5.1, -116.3),  # Esculturas Fabriciano
          (-42.8, 67.3), (-38.5, 84.6), (-30.1, 99.4), (-17.9, 115.5), (-1.6, 132.2), (17.1, 145.7), (34.2, 154.7)]  # Paseo escultorico
bms = bmesh.new()
for i, (x, y) in enumerate(SCULPT):
    bmesh.ops.create_cone(bms, cap_ends=True, segments=24, radius1=1.0, radius2=1.0, depth=1.3,
                          matrix=Matrix.Translation((x, y, Z_SHELF + 0.65)))
new_obj('pedestales', bms, [M['concrete']], C_ARCH)
# abstract figurative sculptures (interpretive forms: twisted columns)
for i, (x, y) in enumerate(SCULPT):
    bm = bmesh.new()
    h = random.uniform(2.0, 2.8)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.42, radius2=0.18, depth=h,
                          matrix=Matrix.Translation((0, 0, h / 2)))
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.1], cuts=10)
    ph = random.uniform(0, 6.28); tw = random.uniform(1.5, 3.0)
    for v in bm.verts:
        t = v.co.z / h
        ang = tw * t + ph
        rx = 0.45 * math.sin(t * 3.1 + ph) * t
        v.co.x += rx; v.co.y += 0.2 * math.cos(t * 4 + ph) * t
        v.co.rotate(Matrix.Rotation(ang * 0.4, 3, 'Z'))
    ob = new_obj(f'escultura_{i}', bm, [M['marble']], C_ARCH)
    ob.location = (x, y, Z_SHELF + 1.3)
    sub = ob.modifiers.new('sub', 'SUBSURF'); sub.levels = 1; sub.render_levels = 2
    for p in ob.data.polygons: p.use_smooth = True
# San Expedito / Virgen statue in the grotto (DWG circle r=1.18)
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=1.18, radius2=1.18, depth=0.6, matrix=Matrix.Translation((-6.2, -235.6, Z_RIBBON + 0.3)))
bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.35, radius2=0.2, depth=1.7, matrix=Matrix.Translation((-6.2, -235.6, Z_RIBBON + 1.45)))
bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.16, matrix=Matrix.Translation((-6.2, -235.6, Z_RIBBON + 2.45)))
new_obj('imagen_san_expedito', bm, [M['marble']], C_ARCH)

# Aguas danzantes: water jets on the DWG line of 7 nozzles
mj = mat('chorro_agua', (0.9, 0.95, 1.0), 0.1)
mj.node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value = 0.85
for i, (x, y) in enumerate([(90.5, 146.4), (95.2, 151.6), (100.2, 156.6), (105.3, 161.4), (110.7, 166.0), (116.2, 170.4), (121.9, 174.5)]):
    bm = bmesh.new(); h = 2.0 + 1.2 * math.sin(i * 1.3) ** 2
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.12, radius2=0.35, depth=h, matrix=Matrix.Translation((x, y, Z_WATER + h / 2)))
    new_obj(f'chorro_{i}', bm, [mj], C_ARCH).visible_shadow = False

# ---------------------------------------------------------------- vegetation assets
def card_cluster(name, mtl, n, rx, ry, rz, cz, size):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
    for i in range(n):
        # point on/in ellipsoid shell
        while True:
            v = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))
            if 0.35 < v.length < 1: break
        c = Vector((v.x * rx, v.y * ry, cz + v.z * rz))
        s = size * random.uniform(0.75, 1.25)
        rot = Matrix.Rotation(random.uniform(0, 6.28), 3, 'Z') @ Matrix.Rotation(random.uniform(-0.9, 0.9), 3, 'X')
        q = [rot @ Vector(p) * s / 2 + c for p in ((-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0))]
        f = bm.faces.new([bm.verts.new(p) for p in q])
        for l_, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l_[uvl].uv = uv
    return new_obj(name, bm, [mtl], C_ASSETS)

def trunk(bm, base, top, r0, r1, seg=8):
    d = (top - base); L_ = d.length
    rot = d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=seg, radius1=r0, radius2=r1, depth=L_,
                          matrix=Matrix.Translation((base + top) / 2) @ rot)

def broadleaf(name, fol, height, crown_r, n_cards):
    bm = bmesh.new()
    base = Vector((0, 0, 0)); top = Vector((0.2, 0.1, height * 0.55))
    trunk(bm, base, top, 0.22 * height / 8, 0.14 * height / 8)
    for k in range(5):
        a = k * 1.256 + random.uniform(-0.3, 0.3)
        tip = top + Vector((math.cos(a) * crown_r * 0.6, math.sin(a) * crown_r * 0.6, height * 0.25))
        trunk(bm, top, tip, 0.1 * height / 8, 0.04)
    tr = new_obj(name + '_tronco', bm, [M['bark']], C_ASSETS)
    # v0.4: copa en 5 macizos sobre las puntas de las ramas (antes una sola elipse) -> silueta irregular con huecos de cielo
    nb = max(10, n_cards // 3)
    for k in range(5):
        a = k * 1.256 + random.uniform(-0.3, 0.3)
        cx, cy = math.cos(a) * crown_r * 0.55, math.sin(a) * crown_r * 0.55
        r_ = crown_r * random.uniform(0.45, 0.6)
        cr = card_cluster(f'{name}_copa{k}', fol, nb, r_, r_, height * 0.13, height * random.uniform(0.74, 0.84), crown_r * 0.55)
        for v in cr.data.vertices: v.co.x += cx; v.co.y += cy
        cr.parent = tr
    cr = card_cluster(name + '_copa_c', fol, nb, crown_r * 0.4, crown_r * 0.4, height * 0.12, height * 0.88, crown_r * 0.55)
    cr.parent = tr
    return tr

def palm(name, height):
    bm = bmesh.new()
    lean = Vector((random.uniform(-0.8, 0.8), random.uniform(-0.8, 0.8), 0))
    pts = [Vector((0, 0, 0)) + lean * (t ** 2) + Vector((0, 0, height * t)) for t in [i / 6 for i in range(7)]]
    for i in range(6):
        trunk(bm, pts[i], pts[i + 1], 0.30 - 0.018 * i, 0.29 - 0.018 * (i + 1), 10)
    tr = new_obj(name + '_tronco', bm, [M['palmtrunk']], C_ASSETS)
    bmf = bmesh.new(); uvl = bmf.loops.layers.uv.new('UVMap')
    top = pts[-1]
    nf = 28  # v0.4->v0.5: copa llena con hojas caidas (renders 1 y 3)
    for k in range(nf):
        a = k * (2 * math.pi / nf) + random.uniform(-0.15, 0.15)
        ring = k % 3
        up = (random.uniform(0.4, 0.8), random.uniform(0.0, 0.4), random.uniform(-0.6, -0.2))[ring]
        Lf = random.uniform(3.4, 4.8); seg = 8
        prev = None
        for j in range(seg + 1):
            t = j / seg
            dirv = Vector((math.cos(a), math.sin(a), 0))
            p = top + dirv * (Lf * t) + Vector((0, 0, Lf * (up * t - 0.55 * t * t)))
            side = Vector((-math.sin(a), math.cos(a), 0)) * 0.55 * math.sin(math.pi * min(1, t * 1.1) + 0.2)
            tilt = Vector((0, 0, 0.18))
            v1 = bmf.verts.new(p - side + tilt * 0.3); v2 = bmf.verts.new(p + side - tilt * 0.6)
            if prev:
                f = bmf.faces.new((prev[0], prev[1], v2, v1))
                for l_, uv in zip(f.loops, ((prev[2], 0), (prev[2], 1), (t, 1), (t, 0))): l_[uvl].uv = uv
            prev = (v1, v2, t)
    fr = new_obj(name + '_hojas', bmf, [M['frond']], C_ASSETS)
    fr.parent = tr
    return tr

def shrub(name, mtl, r, h, n):
    return card_cluster(name, mtl, n, r, r, h * 0.45, h * 0.5, r * 1.0)

ASSET = {}
if not FAST:
    ASSET['arbol'] = [broadleaf(f'arbol_{i}', M['fol_green'] if i % 2 else M['fol_dark'], random.uniform(7, 11), random.uniform(2.8, 4.0), 70) for i in range(4)]
    ASSET['lapacho'] = [broadleaf(f'lapacho_{i}', M['fol_pink'], random.uniform(6, 9), random.uniform(2.6, 3.6), 55) for i in range(4)]
    ASSET['palmera'] = [palm(f'palmera_{i}', random.uniform(7, 12)) for i in range(5)]
    ASSET['arbusto'] = [shrub(f'arbusto_{i}', M['shrub'] if i % 2 else M['shrub_fl'], random.uniform(0.8, 1.3), random.uniform(0.9, 1.4), 26) for i in range(4)]
else:
    ASSET['arbol'] = [broadleaf('arbol_0', M['fol_green'], 9, 3.4, 30)]
    ASSET['lapacho'] = [broadleaf('lapacho_0', M['fol_pink'], 8, 3.0, 30)]
    ASSET['palmera'] = [palm('palmera_0', 9)]
    ASSET['arbusto'] = [shrub('arbusto_0', M['shrub'], 1.0, 1.1, 12)]
for k, lst in ASSET.items():
    for o in lst:
        o.location = (0, 0, -500)  # park the masters far below

def instance(master, x, y, z, scale=1.0, rot=None):
    objs = [master] + list(master.children)
    root = None
    for o in objs:
        c = bpy.data.objects.new(o.name + '_i', o.data); C_VEG.objects.link(c)
        if o is master:
            c.location = (x, y, z); c.scale = (scale,) * 3; c.rotation_euler = (0, 0, rot if rot is not None else random.uniform(0, 6.28)); root = c
        else:
            c.parent = root; c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
    return root

def zground(cls):
    return {2: Z_GRASS, 5: Z_PAVING, 10: Z_PLAZA, 6: Z_RIBBON, 1: Z_SIDEWALK, 0: Z_STREET}.get(cls, Z_GRASS)

# plan trees: lapachos (pink in plan) exactly; green canopies -> broadleaf or palm (renders show both)
VEG = []
for t in TREES:
    x, y = t['p']; r = t['r']
    z = zground(t['under'])
    if t['kind'] == 'lapacho':
        m_ = random.choice(ASSET['lapacho']); s = max(0.75, min(1.5, r / 3.0))
    else:
        if random.random() < 0.35:
            m_ = random.choice(ASSET['palmera']); s = random.uniform(0.85, 1.2)
        else:
            m_ = random.choice(ASSET['arbol']); s = max(0.7, min(1.5, r / 3.4))
    instance(m_, x, y, z, s)
    VEG.append((x, y, m_.name))
print('trees', len(VEG))


# ---------------------------------------------------------------- v0.2: grass clumps near viewpoints + shrub beds (geometry-nodes instancing)
SC = json.load(open(f'{GEN}/scatter.json')) if os.path.exists(f'{GEN}/scatter.json') else {'grass': [], 'shrubs': []}
def grass_clump():
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
    for k in range(4):
        a = k * math.pi / 4 + random.uniform(-0.2, 0.2)
        dx, dy = math.cos(a) * 0.16, math.sin(a) * 0.16
        h = random.uniform(0.14, 0.22)
        vs = [bm.verts.new((-dx, -dy, 0)), bm.verts.new((dx, dy, 0)), bm.verts.new((dx * 1.2, dy * 1.2, h)), bm.verts.new((-dx * 1.2, -dy * 1.2, h))]
        f = bm.faces.new(vs)
        if GRASS_ATLAS:  # una de las 8 matas del atlas (filas superior y media)
            ci, ri = random.randrange(4), random.choice((1, 2))
            u0, u1, v0, v1 = ci / 4 + 0.01, (ci + 1) / 4 - 0.01, ri / 3 + 0.01, (ri + 1) / 3 - 0.02
            for l_, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))): l_[uvl].uv = uv
        else:
            for l_, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l_[uvl].uv = uv
    ob = new_obj('mata_pasto', bm, [M['grassb']], C_ASSETS); ob.location = (0, 0, -500)
    return ob

def scatter_gn(name, pts, z, master, smin, smax, coll):
    if not pts: return None
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x, y, z) for x, y in pts], [], [])
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    mod = ob.modifiers.new('instancias', 'NODES')
    ng = bpy.data.node_groups.new(name + '_gn', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n = ng.nodes
    gi = n.new('NodeGroupInput'); go = n.new('NodeGroupOutput')
    inst = n.new('GeometryNodeInstanceOnPoints')
    oi = n.new('GeometryNodeObjectInfo'); oi.inputs['Object'].default_value = master; oi.transform_space = 'ORIGINAL'
    try: oi.inputs['As Instance'].default_value = True
    except Exception: pass
    def rin(node, typ):
        return [i for i in node.inputs if i.type == typ and i.enabled] or [i for i in node.inputs if i.type == typ]
    def rout(node, typ):
        return [o for o in node.outputs if o.type == typ and o.enabled] or [o for o in node.outputs if o.type == typ]
    rr = n.new('FunctionNodeRandomValue'); rr.data_type = 'FLOAT_VECTOR'
    vi = rin(rr, 'VECTOR'); vi[0].default_value = (0, 0, 0); vi[1].default_value = (0, 0, 6.283)
    rs = n.new('FunctionNodeRandomValue'); rs.data_type = 'FLOAT'
    fi = rin(rs, 'VALUE'); fi[0].default_value = smin; fi[1].default_value = smax
    L_ = ng.links.new
    L_(gi.outputs[0], inst.inputs['Points']); L_(oi.outputs['Geometry'], inst.inputs['Instance'])
    L_(rout(rr, 'VECTOR')[0], inst.inputs['Rotation']); L_(rout(rs, 'VALUE')[0], inst.inputs['Scale'])
    L_(inst.outputs[0], go.inputs[0])
    mod.node_group = ng
    return ob

if not FAST:
    gm = grass_clump()
    # master objects for GN must not be parked far away: they are instanced relative to their own origin -> reset to 0
    gm.location = (0, 0, 0); gm.hide_render = True
    # grass tufts read as weeds at eye level -> disabled; lawn handled by the ground shader
    # g_ob = scatter_gn('pasto', SC['grass'], Z_GRASS, gm, 0.8, 1.4, C_VEG)
    for i, m_ in enumerate(ASSET['arbusto']):
        m_.location = (0, 0, 0); m_.hide_render = True
        part = SC['shrubs'][i::len(ASSET['arbusto'])]
        scatter_gn(f'arbustos_{i}', part, Z_GRASS, m_, 0.7, 1.3, C_VEG)
    print('grass', len(SC['grass']), 'shrubs', len(SC['shrubs']))

# ---------------------------------------------------------------- sky, sun, clouds
w = bpy.data.worlds.new('cielo'); sc.world = w
if w.node_tree is None: w.use_nodes = True
nt = w.node_tree
bg = nt.nodes['Background']
sky = N(nt, 'ShaderNodeTexSky'); sky.sky_type = 'MULTIPLE_SCATTERING'
SUN_EL = math.radians(26); SUN_AZ = math.radians(300)  # afternoon, sun to the north-west (southern hemisphere) - interpretive
sky.sun_elevation = SUN_EL; sky.sun_rotation = SUN_AZ
try:
    sky.sun_disc = False
except Exception: pass
# procedural cumulus layer
tcw = N(nt, 'ShaderNodeTexCoord')
sepw = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, tcw.outputs['Generated'], sepw.inputs[0])
# project direction onto a dome: uv = xy / (z + 0.12)
gen = N(nt, 'ShaderNodeVectorMath', operation='NORMALIZE'); L(nt, tcw.outputs['Generated'], gen.inputs[0])
sp = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, gen.outputs[0], sp.inputs[0])
den = N(nt, 'ShaderNodeMath', operation='ADD'); L(nt, sp.outputs['Z'], den.inputs[0]); den.inputs[1].default_value = 0.12
cx_ = N(nt, 'ShaderNodeMath', operation='DIVIDE'); L(nt, sp.outputs['X'], cx_.inputs[0]); L(nt, den.outputs[0], cx_.inputs[1])
cy_ = N(nt, 'ShaderNodeMath', operation='DIVIDE'); L(nt, sp.outputs['Y'], cy_.inputs[0]); L(nt, den.outputs[0], cy_.inputs[1])
cmb = N(nt, 'ShaderNodeCombineXYZ'); L(nt, cx_.outputs[0], cmb.inputs[0]); L(nt, cy_.outputs[0], cmb.inputs[1])
cn = N(nt, 'ShaderNodeTexNoise', i_Scale=0.9, i_Detail=10.0, i_Roughness=0.62); L(nt, cmb.outputs[0], cn.inputs['Vector'])
cr_ = N(nt, 'ShaderNodeMapRange', i_From_Min=0.47, i_From_Max=0.66); L(nt, cn.outputs['Fac'], cr_.inputs['Value'])
# fade near horizon and below
hz = N(nt, 'ShaderNodeMapRange', i_From_Min=0.02, i_From_Max=0.25); L(nt, sp.outputs['Z'], hz.inputs['Value'])
cm = N(nt, 'ShaderNodeMath', operation='MULTIPLY'); L(nt, cr_.outputs['Result'], cm.inputs[0]); L(nt, hz.outputs['Result'], cm.inputs[1])
cm2 = N(nt, 'ShaderNodeMath', operation='MULTIPLY', i_Value=0.85); L(nt, cm.outputs[0], cm2.inputs[0]); cm2.inputs[1].default_value = 0.85
# cloud colour: lit white/warm with grey base
cshade = N(nt, 'ShaderNodeMapRange', i_From_Min=0.45, i_From_Max=0.8, i_To_Min=0.55, i_To_Max=1.0); L(nt, cn.outputs['Fac'], cshade.inputs['Value'])
ccol = N(nt, 'ShaderNodeMix', data_type='RGBA', i_Factor=0.5)
ccol.inputs[6].default_value = (0.55, 0.57, 0.62, 1); ccol.inputs[7].default_value = (1.0, 0.97, 0.92, 1)
L(nt, cshade.outputs['Result'], ccol.inputs['Factor'])
cbright = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY', i_Factor=1.0)
L(nt, ccol.outputs[2], cbright.inputs[6]); cbright.inputs[7].default_value = (1.4, 1.4, 1.4, 1)
mixc = N(nt, 'ShaderNodeMix', data_type='RGBA')
L(nt, cm2.outputs[0], mixc.inputs['Factor']); L(nt, sky.outputs['Color'], mixc.inputs[6]); L(nt, cbright.outputs[2], mixc.inputs[7])
L(nt, mixc.outputs[2], bg.inputs['Color'])
bg.inputs['Strength'].default_value = 0.24

sun = bpy.data.lights.new('sol', 'SUN'); sun.energy = 4.6; sun.angle = math.radians(0.6)
sun.color = (1.0, 0.84, 0.66)
so = bpy.data.objects.new('sol', sun); sc.collection.objects.link(so)
# sun direction: azimuth measured from north (+Y) clockwise towards east (+X)
dx = math.sin(SUN_AZ) * math.cos(SUN_EL); dy = math.cos(SUN_AZ) * math.cos(SUN_EL); dz = math.sin(SUN_EL)
so.rotation_euler = Vector((-dx, -dy, -dz)).to_track_quat('-Z', 'Y').to_euler()
# sky texture sun_rotation is measured from +X counter-clockwise; align it with the lamp
sky.sun_rotation = math.atan2(dy, dx) - math.pi / 2 if False else math.atan2(dx, dy)

# ---------------------------------------------------------------- v0.4: personas a escala (los renders muestran gente en los paseos)
def persona_master(name, shirt, pants, skin, female=False):
    bm = bmesh.new()
    def cyl(x, y, z0, z1, r0, r1, seg=8):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=z1 - z0,
                              matrix=Matrix.Translation((x, y, (z0 + z1) / 2)))
    mats = []
    # legs (pants)
    cyl(-0.09, 0, 0.0, 0.82, 0.065, 0.08); cyl(0.09, 0, 0.0, 0.82, 0.065, 0.08)
    n_leg = len(bm.faces)
    if female: cyl(0, 0, 0.55, 0.95, 0.24, 0.17, 10)  # skirt/dress
    n_sk = len(bm.faces)
    cyl(0, 0, 0.82, 1.38, 0.15, 0.19, 12)  # torso (cintura -> pecho)
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=0.2, matrix=Matrix.Translation((0, 0, 1.36)) @ Matrix.Diagonal((1.0, 0.55, 0.32, 1)))  # hombros
    n_torso = len(bm.faces)
    # brazos colgando, levemente separados (piel en antebrazo)
    for sx in (-1, 1):
        cyl(sx * 0.215, 0, 1.08, 1.38, 0.05, 0.055)
    n_arm = len(bm.faces)
    for sx in (-1, 1):
        cyl(sx * 0.225, 0, 0.80, 1.08, 0.038, 0.045)
    cyl(0, 0, 1.40, 1.50, 0.05, 0.05)  # cuello
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.105, matrix=Matrix.Translation((0, 0.0, 1.6)) @ Matrix.Diagonal((0.9, 1.0, 1.15, 1)))
    n_head = len(bm.faces)
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=0.112, matrix=Matrix.Translation((0, 0.015, 1.64)) @ Matrix.Diagonal((0.92, 1.02, 0.9 if not female else 1.25, 1)))  # pelo
    n_hair = len(bm.faces)
    for sx in (-1, 1):
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((sx * 0.09, -0.04, 0.035)) @ Matrix.Diagonal((0.09, 0.24, 0.07, 1)))  # calzado
    for i, f in enumerate(bm.faces):
        if i < n_leg: mi = 0
        elif i < n_sk: mi = 1 if female else 0
        elif i < n_arm: mi = 1
        elif i < n_head: mi = 2
        elif i < n_hair: mi = 3
        else: mi = 4
        f.material_index = mi
    mp = mat(name + '_pant', pants, 0.8); ms = mat(name + '_cam', shirt, 0.8); mk = mat(name + '_piel', skin, 0.6)
    mh = mat(name + '_pelo', random.choice(((0.05, 0.04, 0.03), (0.15, 0.09, 0.05), (0.30, 0.22, 0.12))), 0.5)
    mz = mat(name + '_calzado', (0.08, 0.08, 0.08), 0.5)
    ob = new_obj(name, bm, [mp, ms, mk, mh, mz], C_ASSETS)
    for p_ in ob.data.polygons: p_.use_smooth = True
    ob.hide_render = True; ob.location = (0, 0, -100)
    return ob
random.seed(42)
PAL = [((0.85, 0.82, 0.75), (0.25, 0.27, 0.32)), ((0.62, 0.20, 0.16), (0.20, 0.22, 0.28)), ((0.92, 0.92, 0.90), (0.55, 0.48, 0.38)),
       ((0.20, 0.30, 0.45), (0.15, 0.15, 0.17)), ((0.78, 0.62, 0.40), (0.86, 0.84, 0.78)), ((0.35, 0.45, 0.30), (0.30, 0.26, 0.22))]
SKIN = [(0.72, 0.52, 0.40), (0.55, 0.38, 0.27), (0.82, 0.64, 0.52)]
PMASTERS = [persona_master(f'persona_{i}', PAL[i % 6][0], PAL[i % 6][1], SKIN[i % 3], female=(i % 2 == 1)) for i in range(12)]
def place_people(n=220):
    from shapely.geometry import Polygon as _SP, Point as _Pt
    from shapely.ops import unary_union as _uu
    walk = _uu([_SP(p['o'], p.get('h', [])).buffer(0) for k in ('ribbon', 'paving', 'plaza') for p in G.get(k, [])]).buffer(-0.8)
    try:
        PTS = json.load(open(os.path.join(GEN, 'points.json')))
    except Exception:
        PTS = []
    import shapely
    from shapely.geometry import MultiPoint as _MP
    roofs = _uu([shapely.concave_hull(_MP([q for seg in cl for q in seg]), ratio=0.3).buffer(1.5) for cl in PROJ if sum(len(seg) for seg in cl) >= 3])
    walk = walk.difference(roofs)
    if EXCL: walk = walk.difference(_uu(EXCL))
    x0, y0, x1, y1 = walk.bounds; placed = []; tries = 0
    while len(placed) < n and tries < 20000:
        tries += 1
        x, y = random.uniform(x0, x1), random.uniform(y0, y1)
        if not walk.contains(_Pt(x, y)): continue
        if any((x - q['x']) ** 2 + (y - q['y']) ** 2 < 4.0 ** 2 for q in PTS): continue  # never in front of a camera
        if any((x - a) ** 2 + (y - b) ** 2 < 1.2 ** 2 for a, b in placed): continue
        # groups of 1-3 people
        for g in range(random.choice((1, 1, 2, 2, 3))):
            px, py = x + g * 0.6, y + random.uniform(-0.2, 0.2)
            m = random.choice(PMASTERS)
            c = bpy.data.objects.new(m.name + '_i', m.data); C_VEG.objects.link(c)
            c.location = (px, py, Z_RIBBON); c.rotation_euler = (0, 0, random.uniform(0, 6.28))
            sc_ = random.uniform(0.92, 1.08); c.scale = (sc_, sc_, sc_)
            placed.append((px, py))
    print('PERSONAS', len(placed))
place_people()

# ---------------------------------------------------------------- render settings
sc.cycles.samples = 128
sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.02
sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'
sc.cycles.max_bounces = 8; sc.cycles.transparent_max_bounces = 24; sc.cycles.transmission_bounces = 8
sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
sc.cycles.blur_glossy = 1.0
sc.render.filter_size = 1.0  # v0.5: menos suavizado por pixel
sc.view_settings.view_transform = 'AgX'
sc.view_settings.exposure = -0.5
try: sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 90

cam = bpy.data.cameras.new('pano'); cam.type = 'PANO'; cam.panorama_type = 'EQUIRECTANGULAR'
cam.clip_start = 0.05; cam.clip_end = 5000
co = bpy.data.objects.new('pano', cam); C_CAMS.objects.link(co); sc.camera = co
co.rotation_euler = (math.pi / 2, 0, 0)  # looks north (+Y) at the image centre

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('saved', OUT)
