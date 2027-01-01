"""Procedural Chinese mantis for Blender (bpy). Units: 1 = 1 cm. X forward, Y left, Z up."""
import bpy, math, numpy as np
from mathutils import Vector, Matrix, Quaternion
from skimage.measure import marching_cubes

V = Vector
rng = np.random.default_rng(7)


# ---------- mesh helpers ----------
def mesh_obj(name, verts, faces, mat=None, attrs=None, smooth=True, uv=None, coll=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(int(i) for i in f) for f in faces])
    me.update()
    for k, arr in (attrs or {}).items():
        a = me.attributes.new(k, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.asarray(arr, np.float32))
    if uv is not None:
        l = me.uv_layers.new(name='UVMap')
        idx = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', idx)
        l.data.foreach_set('uv', np.asarray(uv, np.float32)[idx].ravel())
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    if mat: me.materials.append(mat)
    ob.rotation_mode = 'QUATERNION'
    return ob


class MB:
    """accumulates geometry with attributes: dark (0..1), tint (0 main colour .. 1 second colour), u, v"""
    def __init__(s): s.v = []; s.f = []; s.dark = []; s.tint = []; s.uv = []; s.n = 0

    def add(s, v, f, dark=0., tint=0., uv=None):
        v = np.asarray(v, float); k = len(v)
        s.v.append(v); s.f += [tuple(np.asarray(q) + s.n) for q in f]
        s.dark.append(np.broadcast_to(dark, (k,)).astype(float)); s.tint.append(np.broadcast_to(tint, (k,)).astype(float))
        s.uv.append(np.zeros((k, 2)) if uv is None else np.asarray(uv, float)); s.n += k

    def obj(s, name, mat, coll=None, sub=0):
        o = mesh_obj(name, np.vstack(s.v), s.f, mat, dict(dark=np.concatenate(s.dark), tint=np.concatenate(s.tint)), uv=np.vstack(s.uv), coll=coll)
        if sub:
            m = o.modifiers.new('s', 'SUBSURF'); m.levels = sub; m.render_levels = sub
        return o


def frames(P, up=(0, 0, 1)):
    P = np.asarray(P, float); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    up = np.asarray(up, float); S = []; U = []
    for t in T:
        s = np.cross(up, t); n = np.linalg.norm(s)
        s = s / n if n > 1e-4 else np.array([0, 1., 0]); u = np.cross(t, s); S.append(s); U.append(u)
    return T, np.array(S), np.array(U)


def loft(P, ry, rz, n=20, power=2., top=None, up=(0, 0, 1), caps=True):
    """tube along P. ry side radius, rz vertical radius, superellipse power, top(i,a)->extra radial scale"""
    P = np.asarray(P, float); m = len(P); ry = np.broadcast_to(ry, (m,)); rz = np.broadcast_to(rz, (m,))
    T, S, U = frames(P, up); a = np.arange(n) / n * 2 * np.pi
    ca, sa = np.cos(a), np.sin(a)
    x = np.sign(ca) * abs(ca) ** (2 / power); z = np.sign(sa) * abs(sa) ** (2 / power)
    vs = []; uv = []
    for i in range(m):
        k = np.ones(n) if top is None else top(i / (m - 1), a)
        vs.append(P[i] + (x * ry[i] * k)[:, None] * S[i] + (z * rz[i] * k)[:, None] * U[i])
        uv.append(np.c_[np.full(n, i / (m - 1)), a / (2 * np.pi)])
    f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m - 1) for j in range(n)]
    if caps:
        vs += [P[:1], P[-1:]]; uv += [np.zeros((1, 2)), np.ones((1, 2))]; c0, c1 = m * n, m * n + 1
        f += [(c0, (j + 1) % n, j) for j in range(n)] + [(c1, (m - 1) * n + j, (m - 1) * n + (j + 1) % n) for j in range(n)]
    return np.vstack(vs), f, np.vstack(uv)


def spine(mb, base, d, L, r, bend=(0, 0, 0), dark0=0.15, n=7, seg=6):
    d = np.asarray(d, float); d /= np.linalg.norm(d); t = np.linspace(0, 1, seg)
    P = np.asarray(base, float) + d * (t * L)[:, None] + np.asarray(bend, float) * ((t ** 2) * L)[:, None]
    R = r * (1 - t) ** .8 + 0.0015
    v, f, uv = loft(P, R, R, n, up=(0.13, 0.97, 0.21))
    dk = np.r_[np.repeat(np.clip((t - .45) / .3, 0, 1) * (1 - dark0) + dark0 * .5, n), dark0, 1]
    mb.add(v, f, dark=dk, tint=.4)


def ip(x, xs, ys):
    """smooth interpolation (monotone cubic)"""
    from scipy.interpolate import PchipInterpolator
    return PchipInterpolator(xs, ys)(x)


# ---------- materials ----------
def nt(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree
    for n in list(t.nodes): t.nodes.remove(n)
    o = t.nodes.new('ShaderNodeOutputMaterial'); return m, t, o


class G:
    """tiny node graph helper"""
    def __init__(s, t): s.t = t
    def n(s, typ, **kw):
        x = s.t.nodes.new(typ)
        ins = kw.pop('i', {})
        for k, v in kw.items(): setattr(x, k, v)
        for k, v in ins.items(): s.set(x.inputs[k], v)
        return x
    def set(s, sock, v):
        if hasattr(v, 'node'): s.t.links.new(v, sock)
        elif isinstance(v, (tuple, list)) and len(v) == 3 and sock.type == 'RGBA': sock.default_value = (*v, 1)
        else: sock.default_value = v
    def math(s, op, a, b=0., c=0., clamp=False):
        x = s.t.nodes.new('ShaderNodeMath'); x.operation = op; x.use_clamp = clamp
        s.set(x.inputs[0], a); s.set(x.inputs[1], b)
        if op in ('MULTIPLY_ADD',): s.set(x.inputs[2], c)
        return x.outputs[0]
    def mix(s, f, a, b, mode='MIX'):
        x = s.t.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = mode
        s.set(x.inputs[0], f); s.set(x.inputs[6], a); s.set(x.inputs[7], b); return x.outputs[2]
    def attr(s, name):
        return s.n('ShaderNodeAttribute', attribute_name=name).outputs['Fac']
    def ramp(s, f, stops):
        x = s.t.nodes.new('ShaderNodeValToRGB'); e = x.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for q, (p, c) in zip(e, stops): q.position = p; q.color = (*c, 1) if len(c) == 3 else c
        s.set(x.inputs[0], f); return x.outputs[0]
    def noise(s, scale, detail=4, rough=.55, vec=None):
        x = s.n('ShaderNodeTexNoise', i={'Scale': scale, 'Detail': detail, 'Roughness': rough})
        s.t.links.new(vec if vec is not None else s.n('ShaderNodeTexCoord').outputs['Object'], x.inputs['Vector']); return x.outputs[0]


def hexc(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)


def cuticle(name, main, second, darkc='2a170d', rough=.42, sss=.18, bump=.12, scale=1.):
    m, t, o = nt(name); g = G(t)
    n1 = g.noise(2.2 / scale, 4); n2 = g.noise(26 / scale, 3)
    f = g.math('ADD', g.attr('tint'), g.math('MULTIPLY', g.math('SUBTRACT', n1, .5), .9), clamp=True)
    c = g.mix(f, hexc(main), hexc(second))
    c = g.mix(g.math('MULTIPLY', g.math('SUBTRACT', n2, .42, clamp=True), 1.3), c, g.mix(.55, c, hexc(darkc)))
    n3 = g.noise(90 / scale, 2); c = g.mix(g.math('MULTIPLY', g.math('SUBTRACT', n3, .56, clamp=True), 4., clamp=True), c, g.mix(.5, c, hexc('e9ddae')))
    c = g.mix(g.attr('dark'), c, hexc(darkc))
    vo = g.n('ShaderNodeTexVoronoi', i={'Scale': 42 / scale}); t.links.new(g.n('ShaderNodeTexCoord').outputs['Object'], vo.inputs['Vector'])
    h = g.math('ADD', g.math('MULTIPLY', vo.outputs[0], .35), n2)
    b = g.n('ShaderNodeBump', i={'Strength': bump * 2.4, 'Distance': .02 * scale, 'Height': h})
    p = g.n('ShaderNodeBsdfPrincipled', i={'Base Color': c, 'Roughness': rough, 'Normal': b.outputs[0], 'Subsurface Weight': sss,
            'Subsurface Radius': (.9, .8, .35), 'Subsurface Scale': .12 * scale, 'Specular IOR Level': .45, 'Coat Weight': .12, 'Coat Roughness': .3})
    t.links.new(p.outputs[0], o.inputs[0]); return m


def eye_mat(name, main, low, scale=1.):
    """compound eye: facet bump, soft banding, and the dark spot that always faces the viewer"""
    m, t, o = nt(name); g = G(t)
    geo = g.n('ShaderNodeNewGeometry')
    dot = g.n('ShaderNodeVectorMath', operation='DOT_PRODUCT'); t.links.new(geo.outputs['Normal'], dot.inputs[0]); t.links.new(geo.outputs['Incoming'], dot.inputs[1])
    spot = g.ramp(dot.outputs['Value'], [(.968, (0, 0, 0)), (.994, (1, 1, 1))])
    co = g.n('ShaderNodeTexCoord').outputs['Object']
    sep = g.n('ShaderNodeSeparateXYZ'); t.links.new(co, sep.inputs[0])
    n = g.noise(9 / scale, 2)
    band = g.ramp(g.math('MULTIPLY_ADD', sep.outputs[2], 1.5 / scale, g.math('ADD', .35, g.math('MULTIPLY', n, .2))), [(.15, hexc(low)), (.7, hexc(main))])
    c = g.mix(spot, band, g.mix(.12, (.006, .005, .004), band))
    vo = g.n('ShaderNodeTexVoronoi', i={'Scale': 62 / scale}); vo.feature = 'F1'; t.links.new(co, vo.inputs['Vector'])
    b = g.n('ShaderNodeBump', invert=True, i={'Strength': .5, 'Distance': .008 * scale, 'Height': vo.outputs[0]})
    p = g.n('ShaderNodeBsdfPrincipled', i={'Base Color': c, 'Roughness': .27, 'Normal': b.outputs[0], 'Subsurface Weight': .25, 'Subsurface Radius': (.8, .8, .4),
            'Subsurface Scale': .08 * scale, 'Coat Weight': .45, 'Coat Roughness': .12})
    t.links.new(p.outputs[0], o.inputs[0]); return m


def wing_mat(name, main, edge, img, alpha=1.):
    m, t, o = nt(name); g = G(t)
    uvn = g.n('ShaderNodeTexCoord').outputs['UV']; sep = g.n('ShaderNodeSeparateXYZ'); t.links.new(uvn, sep.inputs[0])
    im = g.n('ShaderNodeTexImage', image=img); t.links.new(uvn, im.inputs[0]); im.extension = 'EXTEND'
    vein = im.outputs[0]; n1 = g.noise(1.6, 5)
    e = g.ramp(g.math('ADD', sep.outputs[1], g.math('MULTIPLY', g.math('SUBTRACT', n1, .5), .1)), [(.70, (0, 0, 0)), (.76, (1, 1, 1))])
    c = g.mix(g.math('MULTIPLY', n1, .5), hexc(main), g.mix(.5, hexc(main), hexc('3b2414')))
    c = g.mix(e, c, hexc(edge))
    c = g.mix(g.math('MULTIPLY', vein, .55), c, g.mix(.75, c, hexc('2c1a0c')))
    b = g.n('ShaderNodeBump', i={'Strength': .5, 'Distance': .02, 'Height': vein})
    p = g.n('ShaderNodeBsdfPrincipled', i={'Base Color': c, 'Roughness': .48, 'Normal': b.outputs[0], 'Specular IOR Level': .35})
    tr = g.n('ShaderNodeBsdfTranslucent', i={'Color': c}); mx = g.n('ShaderNodeMixShader', i={0: .32})
    t.links.new(p.outputs[0], mx.inputs[1]); t.links.new(tr.outputs[0], mx.inputs[2])
    t.links.new(mx.outputs[0], o.inputs[0]); return m


def vein_image(name='veins', w=2048, h=420, seed=3):
    """long veins plus a fine net of cross veins, drawn with numpy"""
    from scipy.spatial import cKDTree
    r = np.random.default_rng(seed); y, x = np.mgrid[0:h, 0:w]; u = x / w; v = y / h; out = np.zeros((h, w))
    pts = np.c_[r.random(5200) * w, r.random(5200) * h]; q = np.c_[x.ravel(), y.ravel()].astype(float); sc = np.array([.62, 1.])
    d, _ = cKDTree(pts * sc).query(q * sc, k=2); net = np.exp(-((d[:, 1] - d[:, 0]) / 1.15) ** 2).reshape(h, w)
    for k, c in enumerate([.06, .17, .27, .37, .46, .55, .63, .70, .78, .9]):
        yy = c + (c - .72) * -.18 * u ** 2 + .008 * np.sin(u * 9 + k)
        out = np.maximum(out, np.exp(-((v - yy) * h / (2.6 if k in (6, 7) else 1.7)) ** 2) * (1 if k in (6, 7) else .8))
    a = np.clip(np.maximum(out, net * .55), 0, 1)
    img = bpy.data.images.new(name, w, h, alpha=False, float_buffer=False); img.colorspace_settings.name = 'Non-Color'
    px = np.ones((h, w, 4), np.float32); px[..., :3] = a[..., None]; img.pixels.foreach_set(px.ravel()); img.pack(); return img


# ---------- head by signed distance field ----------
def sdf_mesh(fn, lo, hi, step):
    lo = np.array(lo, float); hi = np.array(hi, float); ax = [np.arange(a, b, step) for a, b in zip(lo, hi)]
    X, Y, Z = np.meshgrid(*ax, indexing='ij'); d = fn(X, Y, Z)
    v, f, _, _ = marching_cubes(d, 0., spacing=(step,) * 3); return v + lo, f[:, ::-1]


def ell(X, Y, Z, c, r):
    x, y, z = (X - c[0]) / r[0], (Y - c[1]) / r[1], (Z - c[2]) / r[2]; k = np.sqrt(x * x + y * y + z * z) + 1e-9
    k2 = np.sqrt((x / r[0]) ** 2 + (y / r[1]) ** 2 + (z / r[2]) ** 2) + 1e-9; return k * (k - 1) / k2


def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)


def head_sdf(X, Y, Z):
    # local head frame: +X = the way the face looks, Z up, neck joins at x=-0.16,z=.1
    y = abs(Y)
    a = ell(X, y, Z, (-.02, 0, .16), (.20, .40, .17))           # wide top
    b = ell(X, y, Z, (.03, 0, -.10), (.17, .20, .30))           # lower face
    d = smin(a, b, .16)
    d = smin(d, ell(X, y, Z, (.09, 0, -.33), (.11, .115, .14)), .07)     # mouth block
    d = smin(d, ell(X, y, Z, (-.02, .16, .29), (.12, .12, .07)), .08)    # two low humps on the crown
    d = smin(d, ell(X, y, Z, (.165, .0, .015), (.05, .15, .055)), .05)   # frontal shield
    d = smin(d, ell(X, y, Z, (.17, .10, .115), (.045, .05, .045)), .03)  # antenna sockets
    d = np.maximum(d, -(ell(X, y, Z, (.235, .0, -.10), (.035, .16, .012)) - .004))  # seam above the mouth
    return d


# ---------- the animal ----------
class Mantis:
    PAL = dict(
        female=dict(main='7d9348', second='b09a62', wing='94794c', edge='667f3e', eye='8f9c4c', eyelow='6f6a35', leg='78803a'),
        male=dict(main='96784c', second='7f8648', wing='8a6a40', edge='7d9a3c', eye='a08a55', eyelow='6e5830', leg='8f7544'),
        nymph=dict(main='c9b071', second='b5b566', wing='9c8450', edge='6f9c34', eye='cdb77c', eyelow='9a8248', leg='a88f56'))

    def __init__(s, name, sex='female', scale=1., wings=True, nymph=False, pal=None, veins=None, detail=1):
        s.name = name; s.sex = sex; s.scale = scale; s.parts = {}; s.coll = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(s.coll)
        P = dict(s.PAL[pal or ('nymph' if nymph else sex)]); f = sex == 'female'; s.f = f; s.nymph = nymph; s.wings = wings
        s.Lp = 1.7 if nymph else (2.9 if f else 2.45); s.wp = 1.0 if f else .82
        s.hs = 1.25 if nymph else (1. if f else .9)
        s.cut = cuticle(name + '_cut', P['main'], P['second'], scale=1.)
        s.legm = cuticle(name + '_leg', P['leg'], P['second'], rough=.38, bump=.06)
        s.eye = eye_mat(name + '_eye', P['eye'], P['eyelow'])
        s.palette = P
        s._thorax(); s._pro(); s._head(); s._fore(); s._legs(); s._abd()
        if wings: s._wings(veins or vein_image())
        for o in s.parts.values(): o.scale = (scale,) * 3

    def _reg(s, k, o): s.parts[k] = o; return o

    def _thorax(s):
        t = np.linspace(0, 1, 16); x = -1.35 + 1.75 * t; w = s.wp
        ry = ip(t, [0, .25, .55, .85, 1], [.30, .40, .37, .25, .13]) * w; rz = ip(t, [0, .25, .55, .85, 1], [.24, .33, .32, .22, .12]) * w
        mb = MB(); v, f, uv = loft(np.c_[x, 0 * x, 0 * x], ry, rz, 28, 2.2); mb.add(v, f, tint=.25, uv=uv)
        for sx in (-.72, -.12):           # leg bosses
            for sy in (1, -1):
                v, f, uv = loft(np.linspace((sx, sy * .16 * w, -.12), (sx - .02, sy * .36 * w, -.42), 8), ip(np.linspace(0, 1, 8), [0, .6, 1], [.19, .15, .10]), ip(np.linspace(0, 1, 8), [0, .6, 1], [.19, .15, .10]), 14, up=(1, 0, 0)); mb.add(v, f, tint=.4)
        s._reg('thorax', mb.obj(s.name + '_thorax', s.cut, s.coll, 1))

    def _pro(s):
        L = s.Lp; t = np.linspace(0, 1, 44); w = s.wp * (1.12 if s.nymph else 1.)
        ry = ip(t, [0, .04, .3, .6, .75, .86, .96, 1], [.10, .20, .155, .17, .275, .235, .17, .09]) * w
        rz = ip(t, [0, .04, .3, .6, .75, .86, .96, 1], [.10, .17, .13, .14, .185, .17, .135, .07]) * w
        z = .05 * np.sin(t * np.pi)
        def top(u, a): return 1 + .10 * np.exp(-((a - np.pi / 2) / .14) ** 2) - .05 * np.exp(-((u - .72) / .012) ** 2) * (np.sin(a) > 0)
        mb = MB(); v, f, uv = loft(np.c_[t * L, 0 * t, z], ry, rz, 36, 2.1, top)
        tint = np.r_[np.repeat(.1 + .25 * abs(t - .5), 36), 0, 0]; mb.add(v, f, tint=tint, uv=uv)
        for sy in (1, -1):
            for k in np.linspace(.05, .97, 40 if s.f else 22):   # fine saw edge
                yk = float(ip(k, t, ry)); zk = float(ip(k, t, z))
                spine(mb, (k * L, sy * yk * .97, zk), (.25, sy, .1), .035 * w, .011, dark0=.1, n=5, seg=3)
        s._reg('pro', mb.obj(s.name + '_pro', s.cut, s.coll, 1))
        # soft neck
        mb = MB(); v, f, uv = loft(np.linspace((-.16, 0, 0), (.20, 0, .02), 8), .105 * w, .10 * w, 16); mb.add(v, f, tint=.8)
        s._reg('neck', mb.obj(s.name + '_neck', s.cut, s.coll, 1))

    def _head(s):
        v, f = sdf_mesh(head_sdf, (-.35, -.6, -.6), (.35, .6, .5), .0125); mb = MB(); z = v[:, 2]
        mb.add(v, f, tint=np.clip(.15 + .5 * (z < -.2), 0, 1), dark=np.clip(np.exp(-((z + .10) / .012) ** 2) * (abs(v[:, 1]) < .15) * (v[:, 0] > .14) * .55, 0, 1))
        for sy in (1, -1):      # mandibles, palps
            tt = np.linspace(0, 1, 9)
            for a, b, c, r in (((.10, .06, -.42), (.18, .085, -.52), (.17, .05, -.63), .020), ((.07, .05, -.44), (.10, .07, -.56), (.13, .03, -.62), .014)):
                a, b, c = [np.array((p[0], p[1] * sy, p[2])) for p in (a, b, c)]
                P = ((1 - tt) ** 2)[:, None] * a + (2 * tt * (1 - tt))[:, None] * b + (tt ** 2)[:, None] * c
                vv, ff, _ = loft(P, r * (1 + .3 * np.sin(tt * 9)), r, 9, up=(0, 1, 0)); mb.add(vv, ff, tint=.7)
        for p in ((.175, 0, .235), (.185, .055, .165), (.185, -.055, .165)):   # three simple eyes
            vv, ff = sdf_mesh(lambda X, Y, Z: ell(X, Y, Z, (0, 0, 0), (.022, .026, .026)), (-.04,) * 3, (.04,) * 3, .006)
            mb.add(vv + np.array(p), ff, dark=.0, tint=2.)
        o = s._reg('head', mb.obj(s.name + '_head', s.cut, s.coll)); o.modifiers.new('sm', 'SMOOTH').iterations = 3
        # compound eyes
        n, m = 48, 32; vv = []; ff = []
        for sy in (1, -1):
            b = len(vv)
            R = Matrix.Rotation(math.radians(-24) * sy, 3, 'X') @ Matrix.Rotation(math.radians(6), 3, 'Y')
            for i in range(m + 1):
                th = math.pi * i / m
                for j in range(n):
                    ph = 2 * math.pi * j / n; q = V((.185 * math.sin(th) * math.cos(ph), .165 * math.sin(th) * math.sin(ph), .27 * math.cos(th)))
                    q.z *= 1 + .12 * (q.z > 0) * abs(q.z) / .27; q = R @ q; vv.append((q.x + .035, q.y + sy * .395, q.z + .15))
            ff += [(b + i * n + j, b + (i + 1) * n + j, b + (i + 1) * n + (j + 1) % n, b + i * n + (j + 1) % n) for i in range(m) for j in range(n)]
        s._reg('eyes', mesh_obj(s.name + '_eyes', vv, ff, s.eye, coll=s.coll))
        for k, sy in (('L', 1), ('R', -1)):      # antennae, bend by shape key
            L = 2.2 if s.f else 3.0
            if s.nymph: L = 1.7
            tt = np.linspace(0, 1, 60); r = ip(tt, [0, .03, .06, 1], [.032, .030, .019, .010]) * (1.25 if not s.f else 1) * (1 + .10 * np.sin(tt * 240))
            def path(c): a = c * tt ** 1.3; dx = np.cumsum(np.cos(a)) * L / 60; dz = np.cumsum(np.sin(a)) * L / 60; return np.c_[dx, 0 * dx, dz]
            v0, f0, _ = loft(path(-.5), r, r, 8, up=(0, 1, 0)); v1, _, _ = loft(path(.9), r, r, 8, up=(0, 1, 0))
            mb = MB(); mb.add(v0, f0, tint=1., dark=np.r_[np.repeat(np.clip(tt * .8, 0, .7), 8), 0, .7]); o = s._reg('ant' + k, mb.obj(s.name + '_ant' + k, s.legm, s.coll))
            o.shape_key_add(name='Basis'); kb = o.shape_key_add(name='bend'); kb.data.foreach_set('co', v1.astype(np.float32).ravel())

    def _fore(s):
        """raptorial foreleg pieces, each along +X from its joint. Catching edge faces -Z."""
        w = s.wp * (.95 if s.nymph else 1); k = .72 if s.nymph else (1. if s.f else .84); s.Lc, s.Lf, s.Lt, s.Lta = 1.25 * k, 1.62 * k, .86 * k, .95 * k
        for sd, sy in (('L', 1), ('R', -1)):
            t = np.linspace(0, 1, 26); mb = MB()
            v, f, uv = loft(np.c_[t * s.Lc, 0 * t, .04 * np.sin(t * 3.1)], ip(t, [0, .12, .6, 1], [.09, .135, .115, .085]) * w, ip(t, [0, .12, .6, 1], [.10, .165, .13, .09]) * w, 20, 2.4); mb.add(v, f, tint=.2, uv=uv)
            for q in np.linspace(.12, .92, 9): spine(mb, (q * s.Lc, 0, .14 * w), (.2, 0, 1), .045, .013, n=5, seg=3)
            s._reg('coxa' + sd, mb.obj(s.name + '_coxa' + sd, s.cut, s.coll, 1))
            t = np.linspace(0, 1, 36); mb = MB(); rz = ip(t, [0, .06, .3, .55, .85, 1], [.07, .13, .215, .20, .105, .085]) * w; ry = ip(t, [0, .06, .3, .55, .85, 1], [.07, .09, .115, .105, .075, .07]) * w
            zc = .02 * np.sin(t * np.pi)
            def groove(u, a): return 1 - .16 * np.exp(-((a - 1.5 * np.pi) / .22) ** 2) * (u > .1)
            v, f, uv = loft(np.c_[t * s.Lf, 0 * t, zc], ry, rz, 28, 2.1, groove); inner = np.r_[np.repeat(.15 + 0 * t, 28), 0, 0]; mb.add(v, f, tint=inner, uv=uv)
            def rad(q, arr): return float(ip(q, t, arr))
            for j, q in enumerate(np.linspace(.34, .93, 15)):      # inner row, long and short in turn
                spine(mb, (q * s.Lf, -sy * .055 * w, -rad(q, rz) * .88), (.18, -sy * .28, -1), (.17 if j % 2 else .085) * w * (1.1 - .4 * q), .020 * w)
            for q in (.42, .57, .71, .84): spine(mb, (q * s.Lf, sy * .06 * w, -rad(q, rz) * .88), (.12, sy * .35, -1), .20 * w * (1.15 - .4 * q), .026 * w)
            for j, q in enumerate((.24, .28, .325, .37)): spine(mb, (q * s.Lf, 0, -rad(q, rz) * .82), (.2, 0, -1), (.10, .16, .26, .15)[j] * w, .026 * w)
            for sy2 in (1, -1): spine(mb, (.985 * s.Lf, sy2 * .06 * w, -.03), (.5, sy2 * .6, -.7), .07 * w, .02 * w)
            s._reg('femur' + sd, mb.obj(s.name + '_femur' + sd, s.cut, s.coll, 1))
            t = np.linspace(0, 1, 22); mb = MB(); cx = t * s.Lt; cz = -.05 * t ** 2; r = ip(t, [0, .1, .7, 1], [.07, .085, .08, .055]) * w
            v, f, uv = loft(np.c_[cx, 0 * t, cz], r * .85, r, 18, 2.2); mb.add(v, f, tint=.35, uv=uv)
            for q in np.linspace(.18, .95, 12): spine(mb, (q * s.Lt, -sy * .035 * w, -.05 * q * q - .06 * w), (.45, -sy * .3, -1), (.05 + .09 * q) * w, .017 * w, bend=(.25, 0, 0))
            for q in np.linspace(.32, .95, 9): spine(mb, (q * s.Lt, sy * .035 * w, -.05 * q * q - .06 * w), (.45, sy * .3, -1), (.05 + .10 * q) * w, .017 * w, bend=(.25, 0, 0))
            spine(mb, (.96 * s.Lt, 0, -.05), (1, 0, -.42), .36 * w, .058 * w, bend=(-.1, 0, -.42), dark0=.05, n=10, seg=12)     # the hook
            s._reg('tibia' + sd, mb.obj(s.name + '_tibia' + sd, s.cut, s.coll, 1))
            s._reg('ftars' + sd, s._tarsus(s.name + '_ftars' + sd, s.Lta, .026 * w))

    def _tarsus(s, name, L, r):
        mb = MB(); x = 0
        for i, q in enumerate((.46, .19, .13, .09, .13)):
            tt = np.linspace(0, 1, 8); P = np.c_[(x + tt * q) * L, 0 * tt, .012 * np.sin(tt * np.pi)]
            v, f, _ = loft(P, r * ip(tt, [0, .5, 1], [.75, .8, 1.25]), r * ip(tt, [0, .5, 1], [.75, .8, 1.15]), 9); mb.add(v, f, tint=.5, dark=np.r_[np.repeat(np.clip(.45 + (tt - .8) * 2, .45, .8), 9), .45, .8]); x += q
        for sy in (1, -1): spine(mb, (L * .99, sy * r * .4, 0), (1, sy * .5, .1), 3.2 * r, .5 * r, bend=(0, 0, -.9), dark0=.5)
        return mb.obj(name, s.legm, s.coll, 0)

    def _legs(s):
        k = .80 if s.nymph else (1. if s.f else .92); s.legL = dict(m=(2.05 * k, 1.95 * k, .85 * k), h=(2.75 * k, 2.95 * k, 1.05 * k)); w = s.wp ** .5 * (1.1 if s.nymph else 1)
        for r in 'mh':
            for sd in 'LR':
                Lf, Lt, Lta = s.legL[r]; t = np.linspace(0, 1, 24); mb = MB(); R = ip(t, [0, .08, .3, .8, .95, 1], [.05, .085, .078, .048, .056, .045]) * w
                v, f, uv = loft(np.c_[t * Lf, 0 * t, .05 * np.sin(np.pi * t)], R, R * 1.1, 14); mb.add(v, f, tint=.2, uv=uv)
                for sy in (1, -1): spine(mb, (.985 * Lf, sy * .03, .0), (.7, sy * .5, -.6), .09, .014)
                s._reg(f'{r}fem{sd}', mb.obj(f'{s.name}_{r}fem{sd}', s.legm, s.coll, 1))
                mb = MB(); R = ip(t, [0, .06, .2, .9, 1], [.050, .052, .041, .039, .044]) * w; v, f, uv = loft(np.c_[t * Lt, 0 * t, -.03 * np.sin(np.pi * t)], R, R, 12); mb.add(v, f, tint=.4, dark=np.r_[np.repeat(.10 + .42 * t ** 1.5, 12), .1, .52], uv=uv)
                for q in np.linspace(.15, .97, 16):
                    a = rng.random() * 6.28; spine(mb, (q * Lt, math.cos(a) * .024, math.sin(a) * .024 - .03 * math.sin(np.pi * q)), (.9, math.cos(a), math.sin(a)), .05, .006, n=4, seg=3)
                s._reg(f'{r}tib{sd}', mb.obj(f'{s.name}_{r}tib{sd}', s.legm, s.coll, 1)); s._reg(f'{r}tar{sd}', s._tarsus(f'{s.name}_{r}tar{sd}', Lta, .031 * w))

    def _abd(s):
        # nine overlapping rings, each along -X from its own joint
        f = s.f; s.nseg = 9; ln = np.array([.62, .66, .68, .68, .66, .62, .54, .44, .40]) * (1. if f else .92) * (.62 if s.nymph else 1)
        W = np.array([.36, .50, .60, .65, .64, .58, .48, .37, .25, .10]) * (1 if f else .56) * (.62 if s.nymph else 1); H = W * (.80 if f else .82); s.aL = ln
        for i in range(9):
            t = np.linspace(-.14, 1.08, 14); w = ip(np.clip(t, 0, 1), [0, 1], [W[i], W[i + 1]]); bulge = 1 + .035 * np.sin(np.clip(t, 0, 1) * np.pi)
            inn = np.where(t < 0, .93, 1.) * np.where(t > 1, .985, 1)
            v, fc, uv = loft(np.c_[-t * ln[i], 0 * t, 0 * t], w * bulge * inn, ip(np.clip(t, 0, 1), [0, 1], [H[i], H[i + 1]]) * bulge * inn, 32, 2.2, up=(0, 0, 1))
            dk = np.r_[np.repeat(np.clip((t - .9) * 5, 0, .42), 32), 0, 0]; a = np.tile(np.arange(32) / 32 * 2 * np.pi, 14)
            tint = np.r_[.35 + .3 * (np.sin(a) < -.2), 0, 0]; mb = MB(); mb.add(v, fc, tint=tint, dark=dk, uv=uv)
            if i == 8:
                for sy in (1, -1):
                    tt = np.linspace(0, 1, 14); P = np.c_[-.22 * ln[8] / .4 - tt * .42, sy * (.13 * W[8] / .25 + .13 * tt), .05 + .06 * tt]
                    r = .034 * (1 - .75 * tt) * (1 + .22 * np.sin(tt * 40)); v2, f2, _ = loft(P, r, r, 9); mb.add(v2, f2, tint=.5)
            s._reg(f'abd{i}', mb.obj(f'{s.name}_abd{i}', s.cut, s.coll, 1))

    def _wings(s, img):
        L = 6.55 if s.f else 6.75; w = 1.12 if s.f else .74; s.Lw = L; P = s.palette; mt = wing_mat(s.name + '_wing', P['wing'], P['edge'], img)
        nu, nv = 70, 26; u = np.linspace(0, 1, nu); vq = np.linspace(0, 1, nv)
        for k, sy, lift in (('L', 1, .030), ('R', -1, .0)):
            vs = []; uv = []
            for a in u:
                half = float(ip(a, [0, .05, .22, .45, .75, .93, 1], [.14, .36, .56, .66, .60, .36, .04])) * w; inn = float(ip(a, [0, .1, .3, .8, 1], [.05, .16, .34, .34, .02])) * w
                for b in vq:
                    # b=0 inner edge lies across the back, b=1 outer edge folds down the flank
                    q = -inn + b * (inn + half * 1.35); th = max(0, q - half * .62) / (half * .62 + 1e-6)
                    y = min(q, half * .62) + math.sin(min(th, 1.35)) * half * .42; z = -(1 - math.cos(min(th, 1.35))) * half * .62
                    z += .34 * w + .10 * (w if s.f else 1) - .10 * (y / (half + .05)) ** 2 + lift + .06 * math.sin(a * 3.1) - (.20 if s.f else .16) * a ** 1.6
                    vs.append((.22 - a * L - .10 * (b - .4) ** 2 * (a < .5) * (1 - 2 * a), sy * y, z)); uv.append((a, b))
            f = [(i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j) for i in range(nu - 1) for j in range(nv - 1)]
            if sy < 0: f = [q[::-1] for q in f]
            o = s._reg('teg' + k, mesh_obj(s.name + '_teg' + k, vs, f, mt, uv=uv, coll=s.coll)); so = o.modifiers.new('so', 'SOLIDIFY'); so.thickness = .012

    # ---------- posing: everything in world matrices ----------
    def pose(s, M=None, pro=(38, 0), prok=0., head=(-10, 0, 0), abd=0., abdy=0., fore=None, feet=None, ant=((35, 25, .3), (35, 25, .3)), wingl=0., wingp=0., wings=1., knee=1.):
        """M root matrix. pro=(pitch,yaw) of the long neck. head=(pitch,yaw,roll). abd=bend per ring in degrees (+ = up).
        fore = {side:(coxa pitch, coxa out, femur fold, tibia fold)}. feet = world points {mL,mR,hL,hR}."""
        S = s.scale; M = M or Matrix.Identity(4); rx = lambda a, ax: Matrix.Rotation(math.radians(a), 4, ax); T = Matrix.Translation; out = {}
        th = M; out['thorax'] = th
        P = th @ T(V((.30, 0, .02)) * S) @ rx(pro[1], 'Z') @ rx(-pro[0], 'Y'); out['pro'] = P
        tip = P @ T(V((s.Lp - .02, 0, .02)) * S); out['neck'] = tip
        H = tip @ T(V((.20, 0, .02)) * S) @ rx(pro[0], 'Y') @ rx(head[1], 'Z') @ rx(-head[0], 'Y') @ rx(head[2], 'X') @ T(V((.16, 0, -.06)) * S * s.hs)
        Hs = H @ Matrix.Scale(s.hs, 4); out['head'] = Hs; out['eyes'] = Hs
        for i, (k, sy) in enumerate((('L', 1), ('R', -1))):
            a = ant[i]; out['ant' + k] = Hs @ T(V((.205, sy * .10, .125)) * S) @ rx(sy * a[1], 'Z') @ rx(-a[0], 'Y'); s.parts['ant' + k].data.shape_keys.key_blocks['bend'].value = a[2]
        fore = fore or {}
        for k, sy in (('L', 1), ('R', -1)):
            cp, co, ff, tf = fore.get(k, (-108, 7, 148, 150)) if isinstance(fore, dict) else fore
            C = P @ T(V((s.Lp * .84, sy * .17 * s.wp, -.10 * s.wp)) * S) @ rx(sy * co, 'Z') @ rx(-cp, 'Y'); out['coxa' + k] = C
            F = C @ T(V((s.Lc * .97, 0, .0)) * S) @ rx(-ff, 'Y'); out['femur' + k] = F
            B = F @ T(V((s.Lf * .985, 0, -.02)) * S) @ rx(tf, 'Y'); out['tibia' + k] = B
            out['ftars' + k] = B @ T(V((s.Lt * .92, 0, .02)) * S) @ rx(-28, 'Y') @ rx(sy * 10, 'Z')
        feet = feet or {}
        for r, hx in (('m', -.12), ('h', -.72)):
            for k, sy in (('L', 1), ('R', -1)):
                Lf, Lt, Lta = [q * S for q in s.legL[r]]; hip = th @ (V((hx - .02, sy * .36 * s.wp, -.42)) * S)
                foot = V(feet.get(r + k) or th @ (V((hx + (1.3 if r == 'm' else -2.3), sy * 2.1, -1.8)) * S))
                foot = V(foot); d = foot - hip; s.miss = max(getattr(s, 'miss', 0), d.length - (Lf + Lt) * .995); D = min(d.length, (Lf + Lt) * .995); d.normalize(); up = (th.to_3x3() @ V((0, 0, 1))).normalized(); outw = (th.to_3x3() @ V((-.25 if r == 'h' else .25, sy * .55, 0)))
                pole = up * knee + outw; pole = (pole - d * pole.dot(d)).normalized(); c = (Lf * Lf + D * D - Lt * Lt) / (2 * Lf * D); c = max(-1, min(1, c))
                kn = hip + d * Lf * c + pole * Lf * math.sqrt(1 - c * c); an = hip + d * D
                out[f'{r}fem{k}'] = aim(hip, kn, pole); out[f'{r}tib{k}'] = aim(kn, an, pole)
                fd = feet.get(r + k + 'd'); dirn = V(fd) if fd else (d - up * d.dot(up)).normalized() * .9 - up * .18
                gp = getattr(s, 'ground', None)
                if gp and fd:      # lay the toes along the twig instead of guessing a direction
                    q = lambda x: gp(x, max(-1.3, min(1.3, (an.y - gp(x).y) / (gp.r * .75)))); dirn = q(an.x + dirn.x * Lta) - q(an.x); dirn.z += (gp.top(an.x + dirn.x, an.y) - gp.top(an.x, an.y)) - dirn.z if hasattr(gp, 'top') else 0
                out[f'{r}tar{k}'] = aim(an, an + dirn, pole if fd else up)
        A = th @ T(V((-1.10, 0, -.02)) * S)
        for i in range(9):
            b = abd[i] if hasattr(abd, '__len__') else abd; A = A @ rx(b, 'Y') @ rx(abdy, 'Z'); out[f'abd{i}'] = A; A = A @ T(V((-s.aL[i], 0, 0)) * S)
        s.tail = A.translation.copy()
        if s.wings:
            for k, sy in (('L', 1), ('R', -1)): out['teg' + k] = th @ T(V((-.05, 0, .02)) * S) @ rx(-sy * wingl, 'Z') @ rx(-wingl * .35, 'Y') @ rx(1.5 + wingp, 'Y')
        for k, m in out.items():
            o = s.parts[k]; lo, q, sc = m.decompose(); o.location = lo; o.rotation_quaternion = q; o.scale = (S * sc.x,) * 3 if not k.startswith('teg') else (S * wings, S * (.35 + .65 * wings), S * (.5 + .5 * wings))
        s.world = out; return out

    def key(s, fr):
        for k, o in s.parts.items():
            if o.animation_data and o.animation_data.action and s.__dict__.get('_lq', {}).get(k) is not None and s._lq[k].dot(o.rotation_quaternion) < 0: o.rotation_quaternion = -o.rotation_quaternion
            s.__dict__.setdefault('_lq', {})[k] = o.rotation_quaternion.copy()
            o.keyframe_insert('location', frame=fr); o.keyframe_insert('rotation_quaternion', frame=fr)
            if k.startswith('teg'): o.keyframe_insert('scale', frame=fr)
            if k.startswith('ant'): o.data.shape_keys.key_blocks['bend'].keyframe_insert('value', frame=fr)


def bake(m):
    """apply the smoothing modifiers once, so every copy can share the same mesh"""
    dg = bpy.context.evaluated_depsgraph_get()
    for k, o in m.parts.items():
        if k.startswith('ant') or not o.modifiers: continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me
    return m


def clone(m, name, mat=None):
    import copy
    c = copy.copy(m); c.name = name; c.parts = {}; c.__dict__.pop('_lq', None); c.coll = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c.coll)
    for k, o in m.parts.items():
        n = o.copy(); n.animation_data_clear()
        if k.startswith('ant') or mat: n.data = o.data.copy()
        if k.startswith('ant') and n.data.shape_keys: n.data.shape_keys.animation_data_clear()
        if mat: n.data.materials.clear(); n.data.materials.append(mat)
        c.coll.objects.link(n); c.parts[k] = n
    return c


def tail_fk(m, M, bends, yaw=0.):
    """where the last ring ends for a set of bends, without touching the scene"""
    S = m.scale; A = M @ Matrix.Translation(V((-1.10, 0, -.02)) * S)
    for i in range(9): A = A @ Matrix.Rotation(math.radians(bends[i]), 4, 'Y') @ Matrix.Rotation(math.radians(yaw), 4, 'Z') @ Matrix.Translation(V((-m.aL[i], 0, 0)) * S)
    return A.translation.copy(), (A.to_3x3() @ V((-1, 0, 0)))


def solve_tail(m, M, target, heading):
    from scipy.optimize import minimize
    t = V(target); h = V(heading).normalized(); knots = [0, 2.7, 5.3, 8]
    B = lambda q: np.interp(np.arange(9), knots, q[:4])
    def cost(q):
        p, d = tail_fk(m, M, B(q), q[4]); return (p - t).length ** 2 * 200 + (1 - d.dot(h)) * .8 + 2.5e-4 * sum((B(q)[1:] - B(q)[:-1]) ** 2) + 4e-4 * sum(max(0, abs(v) - 24) ** 2 for v in q[:4])
    best = min((minimize(cost, x0, method='Nelder-Mead', options=dict(maxiter=1500, xatol=.01, fatol=1e-6)) for x0 in ([-8, -14, -12, -4, 0], [-2, -18, -20, 10, 3], [4, -20, -20, 0, -3])), key=lambda r: r.fun)
    return list(B(best.x)), best.x[4], best.fun


def grab(m, M, pro, target, out=6, ti=118, x0=(-60, 90)):
    """coxa and femur angles that bring the catching edge of both forelegs onto a point (planar search, no scene access)"""
    from scipy.optimize import minimize
    S = m.scale; rx = lambda a, ax: Matrix.Rotation(math.radians(a), 4, ax); T = Matrix.Translation; P = M @ T(V((.30, 0, .02)) * S) @ rx(pro[1], 'Z') @ rx(-pro[0], 'Y'); Pi = P.inverted() @ V(target); tx, tz = Pi.x, Pi.z
    def cost(q):
        F = T(V((m.Lp * .84, 0, -.10 * m.wp)) * S) @ rx(-q[0], 'Y') @ T(V((m.Lc * .97, 0, 0)) * S) @ rx(-q[1], 'Y'); p = F @ (V((m.Lf * .86, 0, -.27)) * S); return ((p.x - tx) ** 2 + (p.z - tz) ** 2) / S ** 2 + 1e-5 * ((q[0] - x0[0]) ** 2 + (q[1] - x0[1]) ** 2)
    b = minimize(cost, x0, method='Nelder-Mead'); return (b.x[0], out, b.x[1], ti), b.fun


def aim(a, b, up):
    x = (V(b) - V(a)).normalized(); y = V(up).cross(x)
    if y.length < 1e-5: y = V((0, 1, 0)).cross(x)
    y.normalize(); z = x.cross(y); m = Matrix((x, y, z)).transposed().to_4x4(); m.translation = a; return m


# ---------- scene ----------
def reset(w=1280, h=720, samples=32, fps=24):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; c = s.cycles
    c.samples = samples; c.use_denoising = True; c.use_adaptive_sampling = True; c.adaptive_threshold = .03; c.max_bounces = 6; c.transparent_max_bounces = 8; c.caustics_reflective = False; c.caustics_refractive = False
    c.sample_clamp_indirect = 4; s.render.resolution_x = w; s.render.resolution_y = h; s.render.fps = fps; s.render.use_persistent_data = True
    s.view_settings.view_transform = 'AgX'; s.view_settings.look = 'AgX - Medium High Contrast'; s.world = bpy.data.worlds.new('w'); s.world.use_nodes = True; return s


def camera(loc, look, lens=85, fstop=2.8, focus=None):
    cd = bpy.data.cameras.new('cam'); cd.lens = lens; cd.clip_start = .05; cd.clip_end = 5000; cd.dof.use_dof = fstop is not None
    if fstop: cd.dof.aperture_fstop = fstop
    o = bpy.data.objects.new('cam', cd); bpy.context.scene.collection.objects.link(o); bpy.context.scene.camera = o; o.rotation_mode = 'QUATERNION'; aimcam(o, loc, look, focus); return o


def aimcam(o, loc, look, focus=None):
    o.location = loc; d = V(look) - V(loc); o.rotation_quaternion = d.to_track_quat('-Z', 'Y'); o.data.dof.focus_distance = (V(focus or look) - V(loc)).length


def area(loc, look, size, power, color=(1, 1, 1)):
    l = bpy.data.lights.new('a', 'AREA'); l.size = size; l.energy = power; l.color = color; o = bpy.data.objects.new('a', l); bpy.context.scene.collection.objects.link(o)
    o.location = loc; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = (V(look) - V(loc)).to_track_quat('-Z', 'Y'); return o


def sun(direction, power, angle=1.5, color=(1, .95, .86)):
    l = bpy.data.lights.new('s', 'SUN'); l.energy = power; l.angle = math.radians(angle); l.color = color; o = bpy.data.objects.new('s', l); bpy.context.scene.collection.objects.link(o)
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = V(direction).to_track_quat('-Z', 'Y'); return o


def world_grad(stops, strength=1.):
    w = bpy.context.scene.world; t = w.node_tree
    for n in list(t.nodes): t.nodes.remove(n)
    g = G(t); o = t.nodes.new('ShaderNodeOutputWorld'); sep = g.n('ShaderNodeSeparateXYZ'); t.links.new(g.n('ShaderNodeTexCoord').outputs['Generated'], sep.inputs[0])
    c = g.ramp(g.math('MULTIPLY_ADD', sep.outputs[2], .5, .5), stops); b = g.n('ShaderNodeBackground', i={0: c, 1: strength}); t.links.new(b.outputs[0], o.inputs[0])
