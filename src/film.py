"""The film, shot by shot. usage: film.py SHOT WIDTH SAMPLES OUTDIR f0 f1 step   (PACE env stretches every shot)"""
import sys, os, time
from props import *
FPS = 24; PACE = float(os.environ.get('PACE', 1.))
DUR = dict(egg=7.5, hatch=9, hunt=7.5, molt=9.5, adult=6.5, arrive=8, mate=6.5, turn=6.5, headless=7, inside=8.5, lay=7, frost=7, spring=7)
R0 = Matrix.Rotation; T0 = Matrix.Translation; rad = math.radians


def ss(a, b, t):   # smooth step
    x = min(1, max(0, (t - a) / (b - a))) if b != a else float(t >= a); return x * x * x * (x * (6 * x - 15) + 10)
def lerp(a, b, k): return a + (b - a) * k
def lerpv(a, b, k): return tuple(lerp(x, y, k) for x, y in zip(a, b))
def wob(t, s, f=1.):  # calm drift, -1..1
    return (math.sin(t * 1.3 * f + s) + .6 * math.sin(t * 2.17 * f + s * 2.3) + .35 * math.sin(t * 3.71 * f + s * 4.1)) / 1.95
def twitch(t, s, rate=.5):   # quick small moves with rests between
    k = math.floor(t * rate + s); q = np.random.default_rng(int(abs(k) * 977 + s * 131) % 2 ** 31); a = q.normal(); p = np.random.default_rng(int(abs(k - 1) * 977 + s * 131) % 2 ** 31).normal(); x = (t * rate + s) - k; return lerp(p, a, ss(0, .16, x))
def ants(t, s, a=45, b=28, c=.35): return ((a + 9 * wob(t, s, 1.5) + 6 * twitch(t, s, .8), b + 6 * wob(t, s + 3), c + .16 * wob(t, s + 1, 1.2)), (a - 4 + 9 * wob(t, s + 7, 1.4) + 6 * twitch(t, s + .4, .7), b + 6 * wob(t, s + 5), c + .16 * wob(t, s + 9, 1.1)))
def fore(L, R): return dict(L=L, R=R)
FOLD = ((-110, 10, 150, 150), (-122, 8, 146, 148))


def light(kind, fill=2300, rot=0., sunk=1.25, strength=1.0):
    mt = mats(kind); plate(kind, rot=rot, strength=strength, light=sunk); area((4, -24, 8), (1, 0, 1), 16, fill, (1, .89, .76)); s = bpy.context.scene
    s.view_settings.look = 'AgX - High Contrast'; s.view_settings.exposure = .15; return mt


def walk(pt, x0, x1, t0, t1, t, m, zup=1.3, stride=.62, spread=((1.25, 1), (.75, -1), (-3.0, 1), (-3.6, -1)), sway=1.):
    """walk along the perch: each foot holds still, then swings to its next hold"""
    m.ground = pt; S = m.scale; k = min(1, max(0, (t - t0) / (t1 - t0))); D = x1 - x0; sg = 1 if D >= 0 else -1; n = max(1, round(abs(D) / (stride * S))); st = D / n; ph = k * n; e = .5 - .5 * math.cos(math.pi * min(1, k * 6)) if k < 1 / 6 else 1
    body = x0 + D * k + sway * .05 * S * math.sin(ph * 2 * math.pi) * (0 < k < 1); feet = {}
    for i, (key, (dx, sy)) in enumerate(zip(('mL', 'mR', 'hL', 'hR'), spread)):
        off = (0, .5, .5, 0)[i]; p = ph + off; c = math.floor(p); f = p - c; sw = ss(.55, 1, f); q = (c - off + sw); q = min(max(q, 0), n); lift = math.sin(math.pi * min(1, max(0, (f - .55) / .45))) * .30 * S * (0 < k < 1)
        w = pt(x0 + st * q + dx * S, sy * min(1, S * 1.6)); feet[key] = w + V((0, 0, lift)); feet[key + 'd'] = (.85 if key[0] == 'm' else -.95, 0, -.05)
    b = pt(body); sl = pt(body + .5) - pt(body - .5); M = T0(V((b.x, 0, b.z + zup * S + .03 * S * math.sin(ph * 4 * math.pi) * (0 < k < 1)))) @ R0(-math.atan2(sl.z, sl.x), 4, 'Y')
    return M, feet, ph


def cam(o, loc, look, focus, t=0, shake=.02):
    j = V((wob(t * .5, 1), wob(t * .45, 4), wob(t * .55, 8))) * shake; aimcam(o, V(loc) + j, V(look) + j * .6, focus)


def kcam(o, f):
    o.keyframe_insert('location', frame=f); o.keyframe_insert('rotation_quaternion', frame=f); o.data.dof.keyframe_insert('focus_distance', frame=f)
def kobj(o, f, *what):
    for w in what or ('location', 'rotation_quaternion'): o.keyframe_insert(w, frame=f)


def snow(n, box, size, seed=0, mat=None, fall=.9, coll=None):
    m, t, o = nt('snowm'); g = G(t); p = g.n('ShaderNodeBsdfPrincipled', i={'Base Color': (.95, .95, 1), 'Roughness': .6, 'Subsurface Weight': .5, 'Subsurface Radius': (1, 1, 1)}); t.links.new(p.outputs[0], o.inputs[0]); r = np.random.default_rng(seed)
    me = None; obs = []
    for i in range(n):
        if me is None:
            a, f = sdf_mesh(lambda X, Y, Z: ell(X, Y, Z, (0, 0, 0), (1, .9, .7)) + .12 * np.sin(X * 7) * np.sin(Y * 6), (-1.3,) * 3, (1.3,) * 3, .2); ob = mesh_obj('fl', a, f, m); me = ob.data
        else: ob = bpy.data.objects.new('fl', me); bpy.context.scene.collection.objects.link(ob)
        ob.scale = (size * r.uniform(.5, 1.3),) * 3; p0 = np.array([r.uniform(*b) for b in box]); obs.append((ob, p0, r.uniform(.7, 1.3) * fall, r.uniform(0, 6)))
    def at(t):
        H = box[2][1] - box[2][0]
        for ob, p0, v, s in obs: ob.location = (p0[0] + .35 * wob(t * .8, s) - .3 * t, p0[1] + .3 * wob(t * .7, s + 2), box[2][0] + (p0[2] - box[2][0] - v * t) % H)
    return at, [q[0] for q in obs]


def frost(mat, amount=1.):
    """white crystals on whatever faces up"""
    t = mat.node_tree; g = G(t); o = [n for n in t.nodes if n.type == 'OUTPUT_MATERIAL'][0]; src = o.inputs[0].links[0].from_socket
    sep = g.n('ShaderNodeSeparateXYZ'); t.links.new(g.n('ShaderNodeNewGeometry').outputs['Normal'], sep.inputs[0]); n = g.noise(7., 6, .7); f = g.ramp(g.math('ADD', g.math('MULTIPLY', sep.outputs[2], .45), n), [(.52, (0, 0, 0)), (.78, (1, 1, 1))])
    v = g.n('ShaderNodeValue'); v.outputs[0].default_value = amount; f = g.math('MULTIPLY', f, v.outputs[0]); n2 = g.noise(60., 3); b = g.n('ShaderNodeBump', i={'Strength': .9, 'Distance': .03, 'Height': n2})
    p = g.n('ShaderNodeBsdfPrincipled', i={'Base Color': (.86, .90, .96), 'Roughness': .35, 'Normal': b.outputs[0], 'Subsurface Weight': .4, 'Subsurface Radius': (.6, .8, 1), 'Subsurface Scale': .05}); mx = g.n('ShaderNodeMixShader')
    t.links.new(f, mx.inputs[0]); t.links.new(src, mx.inputs[1]); t.links.new(p.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], o.inputs[0]); return v.outputs[0]


def skin(name='shed', col='d9c9a0', a=.55):
    """thin, see-through shell"""
    m, t, o = nt(name); g = G(t); lw = g.n('ShaderNodeLayerWeight', i={0: .35}).outputs['Facing']; p = g.n('ShaderNodeBsdfPrincipled', i={'Base Color': hexc(col), 'Roughness': .3, 'Coat Weight': .5}); tr = g.n('ShaderNodeBsdfTranslucent', i={'Color': hexc(col)}); a1 = g.n('ShaderNodeMixShader', i={0: .5})
    t.links.new(p.outputs[0], a1.inputs[1]); t.links.new(tr.outputs[0], a1.inputs[2]); tp = g.n('ShaderNodeBsdfTransparent'); mx = g.n('ShaderNodeMixShader'); t.links.new(g.math('MULTIPLY_ADD', lw, 1 - a * .4, a * .45, clamp=True), mx.inputs[0]); t.links.new(tp.outputs[0], mx.inputs[1]); t.links.new(a1.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], o.inputs[0]); return m


def fly():
    """a small house-fly sized meal, about 0.7 cm"""
    dk = cuticle('flyb', '3a3630', '5a5244', rough=.35, sss=.02, bump=.1, scale=.5); ey = cuticle('flye', '5a1f14', '7a2f1c', rough=.2, sss=.1, bump=.2, scale=.2); wm = skin('flyw', 'e6e0d0', .8); mb = MB(); t = np.linspace(0, 1, 14)
    for a, b, r in (((-.42, 0, 0), (.02, 0, .03), .15), ((-.02, 0, .03), (.26, 0, .04), .13)):
        v, f, uv = loft(np.linspace(a, b, 14), r * np.sin(np.pi * (t * .96 + .02)) ** .55, r * .92 * np.sin(np.pi * (t * .96 + .02)) ** .55, 18); mb.add(v, f, uv=uv, tint=.5 * np.sin(np.r_[np.repeat(t, 18), 0, 0] * 22))
    v, f, uv = loft(np.linspace((.24, 0, .03), (.38, 0, .02), 10), .11 * np.sin(np.pi * np.linspace(.05, .95, 10)) ** .6, .11 * np.sin(np.pi * np.linspace(.05, .95, 10)) ** .6, 16); mb.add(v, f)
    for sy in (1, -1):
        for x, dx in ((.18, .20), (.08, .02), (-.02, -.24)):
            a = np.array((x, sy * .08, -.05)); k = np.array((x + dx * .5, sy * .27, .02)); c = np.array((x + dx, sy * .32, -.20))
            for p, q, r in ((a, k, .016), (k, c, .011)): v, f, _ = loft(np.linspace(p, q, 5), r, r, 6, up=(.1, .2, .97)); mb.add(v, f, dark=.6)
    root = bpy.data.objects.new('fly', None); bpy.context.scene.collection.objects.link(root); root.rotation_mode = 'QUATERNION'; b = mb.obj('flybody', dk); b.parent = root; e = MB()
    for sy in (1, -1):
        v, f = sdf_mesh(lambda X, Y, Z: ell(X, Y, Z, (0, 0, 0), (.055, .05, .075)), (-.1,) * 3, (.1,) * 3, .0125); e.add(v + np.array((.33, sy * .075, .04)), f)
    e = e.obj('flyeye', ey); e.parent = root; W = []
    for sy in (1, -1):
        v, f, uv = sheet(.5, .10, .05, cup=.1, nu=12, nv=5, prof=lambda u: ip(u, [0, .15, .6, .9, 1], [.2, .6, 1, .7, .05])); w = mesh_obj('fw', xf(v, (0, 0, 0), math.pi - sy * .35), f, wm, uv=uv); w.parent = root; w.location = (.12, sy * .07, .13); W.append((w, sy))
    return root, W


# =====================================================================  SHOTS
def shot_egg(D):
    mt = light('winter', 2600); mt['stem'] = plant_mat('tw', '5b4632', '8a7258', veins=False, trans=0.); frost(mt['stem']); pt = perch(mat=mt['stem'], r=.2, zc=0, sag=.2, tilt=.05); near_plants(mt, ymin=24, seed=9, n=16); e = ootheca(pt(0) - V((0, 0, .55))); frost(e.data.materials[0], .8)
    v = mesh_obj; at, fl = snow(130, ((-9, 9), (-8, 14), (-5, 6)), .045, 3); c = camera((0, -14, 0), (0, 0, 0), 60, .12)
    def f(t): at(t); u = t / D; cam(c, lerpv((3.8, -15.5, .9), (1.2, -11.2, .1), ss(-.1, 1.15, u)), lerpv((-.9, 0, -.2), (.0, 0, -.45), ss(-.1, 1.15, u)), (0, -1.0, -.4), t)
    def key(fr): kcam(c, fr); [o.keyframe_insert('location', frame=fr) for o in fl]
    return f, key


def shot_hatch(D, kind='spring', n=15, endpush=False):
    mt = light(kind, 2300, sunk=1.1); mt['stem'] = plant_mat('tw', '6b5538', '9a8058', veins=False, trans=0.); pt = perch(mat=mt['stem'], r=.2, zc=0, sag=.2, tilt=.05); near_plants(mt, ymin=22, n=20); dress(pt, mt, (6.8, -6.6), L=(2.5, 4), W=.45); c0 = pt(0) - V((0, 0, .55)); ootheca(c0); r = np.random.default_rng(4); sm = silk_mat()
    base = bake(nymph(0)); N = [base] + [clone(base, f'n{i}') for i in range(1, n)]; W = [clone(base, f'w{i}') for i in range(5)]; Q = []; S = base.scale
    for i, m in enumerate(N):
        x = r.uniform(-1.05, 1.05); y = -.55 + r.normal(0, .22); top = c0 + V((x * .85, y * .7, -.80 + .28 * abs(x))); L = r.uniform(.45, 2.3) * (1.1 - .35 * abs(x)); th = stem_obj(np.linspace((0, 0, 0), (0, 0, -1), 3), .0055, sm, 'silk', n=5); th.rotation_mode = 'QUATERNION'
        Q.append(dict(m=m, top=top, L=L, t0=r.uniform(-.38, .55) * D * .9, yaw=r.uniform(0, 6.28), pit=r.uniform(68, 108), s=r.uniform(0, 60), th=th, turn=r.uniform(-.25, .25)))
    WX = [(1.7, 4.6, .0), (-1.6, -4.4, .15), (3.1, 6.6, -.4), (1.5, 3.3, .42), (-1.5, -3.0, .5)] if not endpush else [(1.5, 3.4, -.05), (-1.6, -4.4, .1), (3.3, 6.4, .05), (1.3, 2.3, .45), (-1.5, -3.0, .4)]
    c = camera((2.6, -14.5, .2), (.5, 0, -1.15), 60, .13)
    def f(t):
        for q in Q:
            k = ss(0, 4.2, t - q['t0']); L = q['L'] * k + .02; sw = V((.05 * wob(t, q['s']) * L, .04 * wob(t, q['s'] + 9) * L, 0)); p = q['top'] + sw + V((0, 0, -L)); q['th'].location = q['top']; q['th'].rotation_quaternion = (p - q['top']).to_track_quat('-Z', 'Y'); q['th'].scale = (1, 1, (p - q['top']).length)
            em = ss(0, 1.6, t - q['t0']); M = T0(p - V((0, 0, .10 * em))) @ R0(q['yaw'] + q['turn'] * t, 4, 'Z') @ R0(rad(q['pit'] + 7 * wob(t, q['s'] + 4, 1.4)), 4, 'Y'); a = q['s']; op = ss(1.0, 4.5, t - q['t0'])
            ft = {j + k2: M @ (V((dx + .7 * wob(t, a + b, 2.2) * op - (1 - op) * (dx * .4), sy * (.35 + op * (1.0 + .5 * wob(t, a + b + 3, 2.))), -1.2 - .5 * op + .4 * wob(t, a + b + 6, 1.8) * op)) * S) for b, (j, k2, dx, sy) in enumerate((('m', 'L', 1.2, 1), ('m', 'R', 1.1, -1), ('h', 'L', -2.3, 1), ('h', 'R', -2.4, -1)))}
            q['m'].pose(M=M, pro=(6 + 14 * op + 8 * wob(t, a), 6 * wob(t, a + 2)), head=(20, 22 * twitch(t, a, .5) * op, 0), abd=5 + 3 * wob(t, a + 5), fore=fore((-70 - 20 * wob(t, a + 1), 14, 95 + 20 * wob(t, a + 8), 90), (-70 + 20 * wob(t, a + 3), 14, 100, 95)), ant=ants(t, a, 55, 40, .5), feet=ft)
        for i, (m, (x0, x1, dt)) in enumerate(zip(W, WX)):
            back = x1 < x0; M, ft, ph = walk(pt, x0, x1, dt * D, dt * D + abs(x1 - x0) / .62, t, m, zup=1.28, stride=.9, spread=((1.2, 1), (1.1, -1), (-2.3, 1), (-2.4, -1)))
            m.ground = None if back else pt
            if back: M = T0(M.translation) @ R0(math.pi, 4, 'Z'); ft = {k: (V((2 * M.translation.x - v.x - 0, v.y, v.z)) if not k.endswith('d') else (-v[0], v[1], v[2])) for k, v in ft.items()}; ft = {a + b: ft[a + ('R' if b == 'L' else 'L')] for a in 'mh' for b in 'LR'} | {a + b + 'd': ft[a + b + 'd'] for a in 'mh' for b in 'LR'}
            if back: ft = {k: (v if k.endswith('d') else V((v.x, v.y + pt(v.x).y - pt(2 * M.translation.x - v.x).y, v.z + pt(v.x).z - pt(2 * M.translation.x - v.x).z))) for k, v in ft.items()}; m.ground = pt
            m.pose(M=M, pro=(48 + 4 * wob(t, i), 0), head=(0, (52 if back else -40) * (.6 + .4 * twitch(t, i * 1.7, .4)), 0), abd=7 + wob(t, i), feet=ft, ant=ants(t, i + 20, 50, 30, .4))
        u = t / D
        if endpush:      # the ending starts close on the first ones out, then draws back to the whole twig
            k = ss(-.05, .92, u); cam(c, lerpv((3.2, -6.4, .55), (-1.6, -19.0, .1), k), lerpv((2.15, 0, .22), (-.9, 0, -.95), k), lerpv((2.2, -.15, .25), (0, -.7, -1.0), k), t); return
        cam(c, lerpv((4.4, -16.2, .4), (3.0, -12.8, -1.0), ss(-.1, 1.1, u)), lerpv((2.0, 0, -1.0), (1.75, 0, -1.35), ss(-.1, 1.1, u)), (.2, -.75, -1.3), t)
    def key(fr):
        kcam(c, fr)
        for m in N + W: m.key(fr)
        for q in Q: kobj(q['th'], fr, 'location', 'rotation_quaternion', 'scale')
    return f, key


def shot_hunt(D):
    mt = light('late', 2300); pt = perch(mat=mt['stem'], r=.12, zc=-.55, sag=.25, tilt=.04); near_plants(mt, ymin=18, n=22, seed=12); dress(pt, mt, (-5.2, 5.4), L=(3.5, 5.5), W=.6)
    P = dict(Mantis.PAL['nymph'], main='9a9a55', second='b59a5e', leg='6f6a30', eye='a5a25a', eyelow='7f7440'); Mantis.PAL['young'] = P; m = bake(Mantis('y', 'female', scale=.42, wings=False, nymph=True, pal='young')); S = .42; m.ground = pt; fl, W = fly(); c = camera((0, -12, 1), (0, 0, 0), 62, .12); tl = .24 * D; hit = .545 * D
    M0 = T0(V((-.75, 0, pt(-.75).z + 1.28 * S))) @ R0(rad(-4), 4, 'Y'); feet = {k: pt(x, sy * .7) for k, x, sy in (('mL', -.10, 1), ('mR', -.28, -1), ('hL', -1.72, 1), ('hR', -1.95, -1))}; feet.update({k + 'd': (.85 if k[0] == 'm' else -.95, 0, -.05) for k in list(feet)}); land = pt(1.02) + V((0, 0, .20))
    def f(t):
        g = t - hit; pre = ss(hit - 1.6, hit - .15, t); st = ss(-.10, .0, g); hold = ss(.0, .16, g); eat = ss(.7, 1.5, g); lean = 14 * pre + 14 * st - 12 * eat; M = M0 @ T0(V((.16 * pre + .26 * st - .18 * eat, 0, -.03 * pre)))
        co = lerp(-112, -28, st) - 62 * hold * .55 - 22 * eat; fe = lerp(148, 34, st) + (62 * hold + 16 * eat); ti = lerp(150, 28, st) + 78 * hold + 12 * eat; m.pose(M=M, pro=(52 - lean, 0), head=(-6 - 10 * eat + (2.5 * math.sin(t * 15) if eat > .9 else 0), -14 * (1 - pre) * (1 - st) + 3 * twitch(t, 2, .8) * (1 - st), 6 * wob(t, 3) * (1 - st)), abd=6 + wob(t, 1), feet=feet, fore=fore((co, 7, fe, ti), (co - 5 * (1 - st), 7, fe - 3, ti)), ant=ants(t, 4, 50, 30, .3))
        if g < 0:
            k = ss(tl - 1.5, tl, t); p = V(lerpv((5.6, 1.2, 3.6), land, k)) + V((.35 * math.sin(t * 5), .3 * math.cos(t * 4), .25 * math.sin(t * 7))) * (1 - k); fl.location = p; fl.rotation_quaternion = (T0(p) @ R0(math.pi * (1 - .06 * wob(t, 2)) + .4 * (1 - k), 4, 'Z')).to_quaternion(); fold = k
        else:
            B = m.world['femurL']; A = m.world['femurR']; p = ((B @ V((.95 * S, 0, -.20 * S))) + (A @ V((.95 * S, 0, -.20 * S)))) * .5; fl.location = V(lerpv(land, p, ss(-.03, .05, g))); fl.rotation_quaternion = (R0(math.pi, 4, 'Z') @ R0(rad(25 * hold + 40 * eat), 4, 'Y') @ R0(rad(10 * math.sin(t * 24) * (1 - eat)), 4, 'X')).to_quaternion(); fold = .75
        for w, sy in W: a = (1 - fold) * (55 + 60 * math.sin(t * 2 * math.pi * 9.7)); w.rotation_mode = 'QUATERNION'; w.rotation_quaternion = (R0(sy * rad(60) * (1 - fold), 4, 'Z').inverted() @ R0(rad(sy * -a), 4, 'X')).to_quaternion()
        u = t / D; cam(c, lerpv((3.4, -12.5, 1.3), (2.4, -9.4, .9), ss(-.1, 1.1, u)), lerpv((.35, 0, .25), (.25, 0, .35), u), (.35, -.1, .5), t)
    def key(fr): kcam(c, fr); m.key(fr); kobj(fl, fr); [kobj(w, fr, 'rotation_quaternion') for w, _ in W]
    return f, key


def shot_molt(D):
    mt = light('late', 2700); tw = plant_mat('tw2', '6b5a36', '94794c', veins=False, trans=0.); pt = perch(mat=tw, r=.17, zc=4.6, sag=.3, tilt=-.03, x1=17, x0=-13); near_plants(mt, ymin=20, n=22, seed=15); dress(pt, mt, (4.6, -4.8, 6.3), L=(4, 6))
    Mantis.PAL['last'] = dict(Mantis.PAL['female'], main='93a058', second='bba873'); Mantis.PAL['fresh'] = dict(Mantis.PAL['female'], main='a9b96c', second='c9c48c', wing='c3b987', edge='9db35c', eye='b4bd74', eyelow='98965c', leg='98a05a')
    sh = bake(Mantis('sh', 'female', scale=.80, wings=False, nymph=False, pal='last')); shed = clone(sh, 'shed', skin('shed', 'd6c08c', .5)); [setattr(o, 'hide_render', True) for o in sh.parts.values()]; m = bake(Mantis('ad', 'female', scale=.94, pal='fresh')); c = camera((0, -20, 1), (0, 0, 0), 50, .10)
    hang = lambda x, z, p: T0(V((x, -.62, z))) @ R0(rad(p), 4, 'Y')
    # the old skin grips the twig from below, head down
    MS = hang(.55, 2.35, 97); fs = {k: pt(x, sy * .8) - V((0, 0, .16)) for k, x, sy in (('mL', 1.6, 1), ('mR', 1.35, -1), ('hL', -.55, 1), ('hR', -.85, -1))}; fs.update({k + 'd': (.85, .1, .12) for k in list(fs)})
    def f(t):
        u = t / D; out = ss(.05, .62, u); grow = ss(.62, .98, u); shed.pose(M=MS @ R0(rad(1.2 * wob(t, 2)), 4, 'Y'), pro=(-6, 0), head=(10, 0, 0), abd=[4, 4, 4, 3, 3, 2, 2, 2, 2], feet=fs, fore=fore((-78, 16, 70, 60), (-74, 16, 75, 70)), ant=((20, 20, .8), (20, 24, .9)))
        dn = lerp(.0, 4.9, out); back = math.sin(out * math.pi * .5); M = MS @ T0(V((dn, 0, .55 * back))) @ R0(rad(-16 * back + 2 * wob(t, 1)), 4, 'Y'); op = ss(.30, .75, u)
        ft = {k: M @ V((dx + .22 * wob(t, i, 1.5) * op, sy * lerp(.55, 1.6, op), lerp(-.9, -2.0, op) + .2 * wob(t, i + 4, 1.4) * op)) for i, (k, dx, sy) in enumerate((('mL', lerp(-1.2, 1.2, op), 1), ('mR', lerp(-1.2, .9, op), -1), ('hL', lerp(-3.8, -1.6, op), 1), ('hR', lerp(-3.8, -1.9, op), -1)))}
        m.pose(M=M, pro=(lerp(-4, 14, op) + 2 * wob(t, 5), 0), head=(lerp(30, 6, op), -34 * ss(.55, .8, u), 5 * wob(t, 2)), abd=[2 * back] * 9, feet=ft, fore=fore((lerp(-150, -100, op), 10, lerp(150, 128, op) + 8 * wob(t, 8), 130), (lerp(-150, -106, op), 10, lerp(150, 122, op) + 8 * wob(t, 3), 125)), ant=ants(t, 7, lerp(150, 60, op), 24, .3), wings=lerp(.16, 1., grow), wingp=lerp(6, 0, grow))
        cam(c, lerpv((9.5, -22, 1.4), (7.5, -28.5, -1.2), ss(-.05, .95, u)), lerpv((.9, 0, .9), (.6, 0, -1.25), ss(-.05, .85, u)), (.6, -.4, lerp(.6, -1.8, u)), t)
    def key(fr): kcam(c, fr); shed.key(fr); m.key(fr)
    return f, key


def shot_adult(D):
    mt = light('autumn', 2600); near_plants(mt, seed=6, n=18); pt = perch(mat=mt['stem'], tilt=.10); dress(pt, mt, (4.6, -7.2, 6.4, -5.9, 8.1)); m = bake(Mantis('f', 'female')); c = camera((0, -20, 1), (0, 0, 0), 62, .11); M = R0(rad(-7), 4, 'Y')
    def f(t):
        u = t / D; k = ss(.12, .30, u); k2 = ss(.62, .78, u); a = lerp(6, -40, k); a = lerp(a, -56, k2); clean = ss(.36, .46, u) * (1 - ss(.56, .64, u))
        stand(m, pt, M=M @ T0(V((0, 0, .03 * wob(t, 1)))) @ R0(rad(1.3 * wob(t, 3, .7)), 4, 'X'), pro=(46 + 1.2 * wob(t, 2), -3 * k), head=(-10 + 4 * k2, a + 1.5 * twitch(t, 3, .7), lerp(0, 14, k) - 22 * k2), abd=[-.6 + .5 * wob(t, 4, 1.4)] * 9, fore=fore((-110 + 2 * wob(t, 6), 10, 150, 150), (-122 + 24 * clean + 3 * clean * math.sin(t * 9), 8 - 4 * clean, 146 - 10 * clean, 148 - 40 * clean)), ant=ants(t, 2, 50, 28, .3))
        cam(c, lerpv((9.2, -14.5, 1.9), (7.4, -8.6, 3.1), ss(-.1, 1.05, u)), lerpv((1.1, 0, 1.2), (2.7, -.1, 2.35), ss(-.1, .95, u)), (2.95, -.5, 2.95), t)
    def key(fr): kcam(c, fr); m.key(fr)
    return f, key


def shot_arrive(D):
    mt = light('autumn', 2600); near_plants(mt, seed=8, n=18, xw=48); pt = perch(mat=mt['stem'], tilt=.05, x0=-22, x1=16, sag=.35); dress(pt, mt, (9.4, -19, 11.5, 13)); m = bake(Mantis('f', 'female')); h = bake(Mantis('h', 'male', veins=bpy.data.images['veins'])); c = camera((0, -20, 1), (0, 0, 0), 50, .085)
    m.ground = pt; X = 5.0; g = pt(X); M = T0(V((X, 0, g.z + 1.32))) @ R0(rad(-6), 4, 'Y'); ff = {k: pt(X + x, sy) for k, x, sy in (('mL', 1.35, 1), ('mR', .75, -1), ('hL', -3.15, 1), ('hR', -3.85, -1))}; ff.update({k + 'd': (.85 if k[0] == 'm' else -.95, 0, -.05) for k in list(ff)})
    def f(t):
        u = t / D; m.pose(M=M @ R0(rad(1.2 * wob(t, 3, .7)), 4, 'X'), pro=(46 + wob(t, 1), 0), head=(-10, 8 + 6 * twitch(t, 1, .45), 3 * wob(t, 6)), abd=-.6 + .4 * wob(t, 4), feet=ff, fore=fore(*FOLD), ant=ants(t, 2, 50, 28, .3))
        # two bursts of walking with a frozen pause between
        a = ss(0, .40, u); t1 = .42 * D
        if t < .50 * D: Mh, ft, ph = walk(pt, -9.6, -6.2, -.02 * D, .42 * D, t, h, zup=1.18, stride=1.15)
        else: Mh, ft, ph = walk(pt, -6.2, -3.4, .62 * D, 1.02 * D, t, h, zup=1.18, stride=1.0)
        rock = 2.2 * math.sin(t * 3.4) * ss(.42, .48, u) * (1 - ss(.62, .7, u)); h.pose(M=Mh @ T0(V((0, 0, -.12))) @ R0(rad(rock), 4, 'X'), pro=(20 + 2 * wob(t, 5), 0), head=(2, 3 * twitch(t, 5, .6), rock), abd=[-1 + 2.2 * math.sin(t * 5.5) * ss(.42, .48, u) * (1 - ss(.62, .7, u))] * 9, feet=ft, fore=fore((-112, 9, 150, 150), (-118, 8, 148, 148)), ant=ants(t, 12, 32, 22, .15))
        r = ss(.10, .34, u); cam(c, lerpv((4.4, -21.5, 2.6), (.6, -21, 2.2), ss(-.05, 1.05, u)), lerpv((2.6, 0, .95), (.2, 0, .8), ss(-.05, 1.05, u)), lerpv((X + 2.8, -.4, 2.6), (-3.2, -.3, .6), r), t)
    def key(fr): kcam(c, fr); m.key(fr); h.key(fr)
    return f, key


def pair(cut=False):
    mt = light('autumn', 2700); near_plants(mt, seed=6, n=18); pt = perch(mat=mt['stem'], tilt=.10); dress(pt, mt, (5.2, -9.4, 7.0, 8.4)); f = bake(Mantis('f', 'female')); m = bake(Mantis('m', 'male', veins=bpy.data.images['veins'])); M = R0(rad(-7), 4, 'Y')
    MM = M @ T0((-3.15, .10, 1.24)) @ R0(rad(3), 4, 'Y'); fk, d = tail_fk(f, M, [-.6] * 9); b, yaw, fun = solve_tail(m, MM, fk + V((.06, -.05, -.03)), (1, 0, .25)); print('tail miss', round((tail_fk(m, MM, b, yaw)[0] - fk).length, 2))
    ft = {'mL': M @ V((-1.9, .66, .02)), 'mR': M @ V((-1.9, -.66, .02)), 'hL': M @ V((-5.0, .56, -.12)), 'hR': M @ V((-5.0, -.56, -.12)), 'mLd': (-.75, -.05, -.35), 'mRd': (-.75, .05, -.35), 'hLd': (-.75, -.12, -.3), 'hRd': (-.75, .12, -.3)}
    return mt, pt, f, m, M, MM, ft, b, yaw


SIDE = -9; GRIP = ((-112, 14, 58, 74), (-108, 22, 54, 78))   # his forelegs, holding on at her wing bases
def shot_mate(D):
    mt, pt, f, m, M, MM, ft, b, yaw = pair(); c = camera((0, -20, 1), (0, 0, 0), 50, .085)
    def fn(t):
        u = t / D; p = 1.6 * math.sin(t * 4.2); stand(f, pt, M=M, pro=(44 + wob(t, 1), 0), head=(-10, -10 + 8 * twitch(t, 1, .4), 3 * wob(t, 5)), abd=-.6, fore=fore(*FOLD), ant=ants(t, 2, 48, 28, .3))
        m.pose(M=MM @ T0(V((0, 0, .02 * wob(t, 3)))), pro=(30 + 1.2 * wob(t, 4), SIDE), head=(4, -16 + 7 * twitch(t, 4, .45), 0), abd=[q + (p if 2 < i < 6 else -p * .9 if i > 5 else 0) * .5 for i, q in enumerate(b)], abdy=yaw, feet=ft, knee=.6, fore=fore(*GRIP), ant=ants(t, 9, 50, 30, .3), wingp=-3)
        a = lerp(-74, -58, ss(-.1, 1.1, u)); cam(c, (-1.4 + 17.5 * math.cos(rad(a)), 17.5 * math.sin(rad(a)), lerp(1.6, 2.9, u)), (-1.35, 0, .95), (-.6, -.4, 1.4), t)
    def key(fr): kcam(c, fr); m.key(fr); f.key(fr)
    return fn, key


SIDE = -9; TW = -164
def shot_turn(D):
    """she turns her head right round, then strikes back over her shoulder"""
    mt, pt, f, m, M, MM, ft, b, yaw = pair(); c = camera((0, -20, 1), (0, 0, 0), 55, .085); hit = .72 * D
    nk = lambda: m.world['neck'] @ V((.10, 0, .0)); m.pose(M=MM, pro=(30, SIDE - 4), head=(4, 0, 0)); G1, e1 = grab(f, M, (84, TW), nk(), 2, 100, (-60, 90)); print('grab', [round(x) for x in G1], round(e1, 3))
    def fn(t):
        u = t / D; k = ss(.14, .30, u); k2 = ss(.42, .56, u); g = t - hit; st = ss(-.12, 0, g); hold = ss(0, .14, g); p = 1.4 * math.sin(t * 4.2) * (1 - st)
        pr = lerp(lerp(44, 72, k2), 84, st) - 2 * hold; tw = lerp(-78 * k2, TW, ss(-.16, -.02, g)); hy = lerp(lerp(-10, -112, k), -150, k2); hy = lerp(hy, TW, st) - tw
        co = lerp(lerp(-110, -98, k2), G1[0], st); fe = lerp(lerp(150, 138, k2), G1[2], st); ti = lerp(lerp(150, 132, k2), 20, ss(-.12, -.02, g)) + 92 * ss(-.02, .07, g)
        stand(f, pt, M=M, pro=(pr + .8 * wob(t, 1) * (1 - st), tw), head=(lerp(-10, -20, k2) - 26 * st - 8 * ss(.4, 1.2, g) + 2.5 * math.sin(t * 13) * ss(.8, 1.2, g), hy + 2 * twitch(t, 1, .8) * (1 - st), lerp(0, -8, k2)), abd=-.6, fore=fore((co, 8, fe, ti), (co, 8, fe, ti)), ant=ants(t, 2, 48, 28, .3))
        jolt = math.exp(-max(0, g) * 7) * math.sin(max(0, g) * 38) * (g > 0); m.pose(M=MM @ T0(V((.10 * hold + .05 * jolt, 0, .05 * jolt))), pro=(30 + 1 * hold + 3 * jolt, SIDE - 4 * ss(.4, .56, u)), head=(4 - 16 * hold, lerp(-16 + 5 * twitch(t, 4, .45), 0, max(st, ss(.5, .7, u))), 0), abd=[q + (p if 2 < i < 6 else -p * .9 if i > 5 else 0) * .5 for i, q in enumerate(b)], abdy=yaw, feet=ft, knee=.6, fore=fore(*GRIP), ant=ants(t, 9, 50 + 30 * hold, 30, .3), wingp=-3 + 3 * jolt)
        cam(c, lerpv((5.6, -16.6, 3.0), (3.0, -13.8, 3.0), ss(-.1, 1., u)), lerpv((-.7, 0, 1.35), (-.1, 0, 1.95), ss(-.1, 1., u)), lerpv((.0, -.4, 1.7), (.6, -.4, 2.6), ss(0, .5, u)), t)
    def key(fr): kcam(c, fr); m.key(fr); f.key(fr)
    return fn, key


def shot_headless(D):
    """she eats; his body goes on"""
    mt, pt, f, m, M, MM, ft, b, yaw = pair(); c = camera((0, -20, 1), (0, 0, 0), 55, .085); hd = ['head', 'eyes', 'antL', 'antR']
    st_ = cuticle('stump', '6b4a2c', '8a6a40', rough=.25, sss=.3, bump=.4); mb = MB(); v, ff = sdf_mesh(lambda X, Y, Z: ell(X, Y, Z, (0, 0, 0), (.09, .10, .10)) + .012 * np.sin(X * 60 + 1) * np.sin(Y * 55) * np.sin(Z * 50), (-.15,) * 3, (.15,) * 3, .012); mb.add(v, ff); cap = mb.obj('cap', st_)
    def fn(t):
        u = t / D; chew = math.sin(t * 13); p = 2.6 * math.sin(t * 5.0)
        stand(f, pt, M=M, pro=(62 + 1.2 * wob(t, 1), -24), head=(-24 + 2.2 * chew, -14 + 4 * twitch(t, 1, .4), 4 * wob(t, 5)), abd=-.6, fore=fore((-98 + 1.5 * chew, 4, 136, 92), (-108 + 1.5 * chew, 4, 134, 92)), ant=ants(t, 2, 52, 30, .35))
        m.pose(M=MM @ T0(V((.02 * math.sin(t * 5), 0, .02 * wob(t, 3)))), pro=(24 + 3 * wob(t, 4, 1.6), SIDE - 4 + 5 * wob(t, 7, 1.2)), head=(0, 0, 0), abd=[q + (p if 2 < i < 6 else -p * .9 if i > 5 else 0) * .6 for i, q in enumerate(b)], abdy=yaw, feet=ft, knee=.6, fore=fore((-112 + 4 * wob(t, 2, 2), 14, 58, 74), (-108 + 4 * wob(t, 8, 2), 22, 54, 78)), ant=ants(t, 9), wingp=-3)
        n = m.world['neck']; cap.matrix_world = n @ T0(V((.16, 0, .02)))
        # his head, held at her mouth between her forelegs
        H = m.world['head']; F1, F2 = f.world['femurL'], f.world['femurR']; q = (F1 @ V((1.42, 0, -.30)) + F2 @ V((1.42, 0, -.30))) * .5; Hn = T0(q) @ R0(rad(-62), 4, 'Z') @ R0(rad(-18 + 4 * chew), 4, 'Y') @ R0(rad(24), 4, 'X') @ Matrix.Scale(m.hs, 4); dl = Hn @ H.inverted()
        for k in hd: o = m.parts[k]; W = dl @ m.world[k]; lo, qq, sc = W.decompose(); o.location = lo; o.rotation_quaternion = qq
        cam(c, lerpv((4.2, -14.2, 3.3), (2.2, -17.5, 2.6), ss(-.05, 1.05, u)), lerpv((1.0, 0, 2.2), (-1.3, 0, 1.05), ss(.05, 1.0, u)), lerpv((1.3, -.4, 3.2), (-.6, -.3, 1.5), ss(.2, .7, u)), t)
    def key(fr): kcam(c, fr); m.key(fr); f.key(fr); cap.rotation_mode = 'QUATERNION'; kobj(cap, fr)
    return fn, key


def shot_inside(D):
    """her abdomen lit through from behind: what she ate, and the eggs it goes into"""
    mt = light('autumn', 1700, sunk=1.7); m = bake(Mantis('f', 'female')); M = R0(rad(-4), 4, 'Y'); sk = skin('glass', 'd8cf9a', .07); c = camera((0, -20, 1), (0, 0, 0), 60, .16); pt = perch(mat=mt['stem'], tilt=.07, x1=17)
    for i in range(9): o = m.parts[f'abd{i}']; o.data = o.data.copy(); o.data.materials.clear(); o.data.materials.append(sk)
    for k in 'LR': m.parts['teg' + k].hide_render = True
    for k in ('mfemL', 'mtibL', 'mtarL', 'hfemL', 'htibL', 'htarL'): pass
    eg = cuticle('eggm', 'e8b84a', 'f6dc8c', rough=.3, sss=.45, bump=.04); gut = cuticle('gut', 'a8683a', 'c98a50', rough=.35, sss=.4, bump=.3); r = np.random.default_rng(6); EG = []; gl, gt, go = nt('glow'); g = G(gt); e = g.n('ShaderNodeEmission', i={0: (1., .60, .20), 1: 7.}); gt.links.new(e.outputs[0], go.inputs[0]); stand(m, pt, M=M, pro=(40, 0), abd=-.8, fore=fore(*FOLD))
    ax = [m.world[f'abd{i}'].translation.copy() for i in range(9)] + [m.tail.copy()]; A = lambda s: V(ax[int(min(8, s * 9))]).lerp(ax[int(min(8, s * 9)) + 1], min(1, s * 9 - int(min(8, s * 9)))); W = lambda s: float(np.interp(s * 9, range(10), [.36, .50, .60, .65, .64, .58, .48, .37, .25, .10]))
    P = np.array([A(s) + V((0, 0, -.18 * W(s) + .10 * math.sin(s * 9))) for s in np.linspace(.0, .97, 40)]); R = ip(np.linspace(0, 1, 40), [0, .12, .35, .5, .7, 1], [.07, .19, .16, .08, .10, .06]); mb = MB(); v, f, uv = loft(P, R, R, 18); mb.add(v, f, uv=uv, tint=.5); mb.obj('gut', gut, None, 1)
    me = None
    for sy in (1, -1):        # two rows of long eggs, like rice, in the rear two thirds
        for j in range(30):
            s = .20 + .60 * j / 30 + r.normal(0, .004); ring = (j % 3) * 1.0 - .75; q = A(s); w = W(s); ob = None
            if me is None: a, ff = sdf_mesh(lambda X, Y, Z: ell(X, Y, Z, (0, 0, 0), (.27, .075, .08)), (-.3, -.1, -.1), (.3, .1, .1), .011); ob = mesh_obj('egg', a, ff, eg); me = ob.data
            else: ob = bpy.data.objects.new('egg', me); bpy.context.scene.collection.objects.link(ob)
            ob.rotation_mode = 'QUATERNION'; p = q + V((0, sy * w * .52 * math.cos(ring * .8), w * .50 * math.sin(ring) + .16 * w)); ob.location = p; ob.rotation_quaternion = (A(min(1, s + .05)) - q).to_track_quat('X', 'Z') @ Quaternion((0, 0, 1), sy * -.32); EG.append((ob, s, p))
    DOTS = []; dm = None
    for i in range(64):
        if dm is None: a, ff = sdf_mesh(lambda X, Y, Z: ell(X, Y, Z, (0, 0, 0), (.02, .02, .02)), (-.03,) * 3, (.03,) * 3, .008); ob = mesh_obj('dot', a, ff, gl); dm = ob.data
        else: ob = bpy.data.objects.new('dot', dm); bpy.context.scene.collection.objects.link(ob)
        DOTS.append((ob, r.uniform(0, 1), EG[r.integers(len(EG))], r.normal(0, .05, 3), r.uniform(.2, .55)))
    def f_(t):
        u = t / D; stand(m, pt, M=M, pro=(40 + wob(t, 1), 0), head=(-10, -20, 0), abd=-.8, fore=fore(*FOLD), ant=ants(t, 2))
        for ob, ph, (eo, s, p), j, off in DOTS:
            k = (ph + t * .13) % 1.; a = min(1, k / .55); b_ = ss(.55, 1, k); path = V(P[int(a * off * 39)]).lerp(P[min(39, int(a * off * 39) + 1)], (a * off * 39) % 1); ob.location = path.lerp(p, b_) + V(j) * (1 - b_) * (1 if a > .02 else 0); z = min(1, k * 12) * (1 - ss(.93, 1, k)) * ss(.08, .25, u) * 1.15; ob.scale = (z + 1e-4,) * 3
        gr = lerp(.80, 1.06, ss(.25, 1, u))
        for ob, s, p in EG: ob.scale = (gr,) * 3
        cam(c, lerpv((.6, -19.5, 1.6), (-3.3, -13.2, .5), ss(-.05, .9, u)), lerpv((-1.2, 0, .5), (-3.6, 0, -.30), ss(-.05, .9, u)), (-3.5, -.35, -.25), t)
        P2 = dict(eggs=EG[18][2], food=V(P[5])); f_.marks = P2
    def key(fr): kcam(c, fr); m.key(fr); [kobj(d[0], fr, 'location', 'scale') for d in DOTS]; [e[0].keyframe_insert('scale', frame=fr) for e in EG]
    return f_, key


def shot_lay(D):
    """head down on a twig, laying the froth that hardens round her eggs"""
    mt = light('autumn', 2600); near_plants(mt, seed=21, n=18); tw = plant_mat('tw3', '6b5538', '94784e', veins=False, trans=0.); pt = perch(mat=tw, tilt=-.10, zc=-1.4, sag=.3); dress(pt, mt, (6.2, -10.5), L=(3.5, 5)); m = bake(Mantis('f', 'female')); M = R0(rad(9), 4, 'Y') @ T0(V((1.0 - .0, 0, .30))); c = camera((0, -20, 1), (0, 0, 0), 55, .085)
    m.ground = pt; e = ootheca((0, 0, 0), pale=True); base = pt(-6.95); ff = {k: pt(1.0 + x, sy) for k, x, sy in (('mL', 1.35, 1), ('mR', .75, -1), ('hL', -2.75, 1), ('hR', -3.35, -1))}; ff.update({k + 'd': (.85 if k[0] == 'm' else -.95, 0, -.05) for k in list(ff)}); mv = [m]
    def f(t):
        u = t / D; g = ss(-.35, 1.0, u); L = lerp(.42, 1.0, g); e.location = base + V((-.25 + .55 * L, 0, .42)); e.scale = (L, .72 + .28 * L, .70 + .30 * L); tip = e.location + V((1.02 * L * 1.18 + .02, .16 * math.sin(t * 3.3), .15 + .13 * math.cos(t * 3.3)))
        M1 = T0(V((1.75 * (L - 1), 0, 0))) @ M; b, yaw, fun = solve_tail(m, M1, tip, (-1, 0, -.25))
        m.pose(M=M1, pro=(24 + wob(t, 1), 0), head=(-6, -30 + 5 * twitch(t, 1, .35), 4 * wob(t, 5)), abd=b, abdy=yaw, feet=ff, fore=fore(*FOLD), ant=ants(t, 2, 40, 28, .3), wingp=5)
        cam(c, lerpv((-1.6, -19.0, 1.9), (-4.4, -14.2, 1.0), ss(-.05, 1.05, u)), lerpv((-2.6, 0, .15), (-4.6, 0, -.45), ss(-.05, 1.05, u)), (-4.6, -.6, -.5), t)
    def key(fr): kcam(c, fr); m.key(fr); kobj(e, fr, 'location', 'scale')
    return f, key


def shot_frost(D):
    """first freeze: she is still, frost on her back"""
    mt = light('winter', 2300); frost(mt['stem'], 1.); near_plants(mt, seed=6, n=16); pt = perch(mat=mt['stem'], tilt=.02); dress(pt, mt, (5.4, -8.2, 7.2)); frost(mt['leaf'], .7); m = bake(Mantis('f', 'female')); V_ = [frost(mm, 0.) for mm in (m.cut, m.legm, m.parts['tegL'].data.materials[0])]; frost(m.eye, .5); M = R0(rad(4), 4, 'Y') @ R0(rad(9), 4, 'X') @ T0(V((0, 0, -.62)))
    m.ground = pt; at, fl = snow(110, ((-9, 9), (-8, 12), (-5, 6)), .04, 5); c = camera((0, -20, 1), (0, 0, 0), 55, .085); ff = {k: pt(x, sy) for k, x, sy in (('mL', 1.75, 1), ('mR', 1.25, -1), ('hL', -3.4, 1), ('hR', -3.9, -1))}; ff.update({k + 'd': (.85 if k[0] == 'm' else -.95, 0, -.05) for k in list(ff)})
    def f(t):
        u = t / D; at(t); dr = ss(-.2, .5, u); m.pose(M=M @ T0(V((0, 0, -.10 * dr))), pro=(lerp(10, 2, dr), 0), head=(lerp(-26, -42, dr), -26, 14), abd=-2.2, feet=ff, fore=fore((-88, 12, 128, 118), (-80, 14, 112, 100)), ant=((12, 26, .75), (6, 30, .9)), knee=1.2)
        for v in V_: v.default_value = lerp(.35, 1.0, ss(-.1, .9, u))
        cam(c, lerpv((5.8, -15.5, 1.8), (5.0, -18.8, 2.6), ss(-.05, 1.05, u)), lerpv((.6, 0, -.1), (-.6, 0, .2), u), (1.6, -.5, .2), t)
    def key(fr): kcam(c, fr); m.key(fr); [o.keyframe_insert('location', frame=fr) for o in fl]; [v.keyframe_insert('default_value', frame=fr) for v in V_]
    return f, key


def shot_spring(D): return shot_hatch(D, 'spring', 13, True)


if __name__ == '__main__':
    name, W, spp, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]; f0, f1, step = [int(x) for x in sys.argv[5:8]]; D = DUR[name] * PACE; NF = round(D * FPS); f1 = min(f1, NF - 1) if f1 >= 0 else NF - 1; os.makedirs(out, exist_ok=True)
    s = reset(W, W * 9 // 16, spp, FPS); t0 = time.time(); fn, key = globals()['shot_' + name](D); s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_mode = 'RGB'; todo = [i for i in range(f0, f1 + 1, step) if not os.path.exists(f'{out}/{name}_{i:04d}.png')]
    if step == 1:
        s.render.use_motion_blur = True; s.render.motion_blur_shutter = .42; bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
        for i in range(f0 - 1, f1 + 5): fn(i / FPS); key(i)
    import json; from bpy_extras.object_utils import world_to_camera_view as wcv; marks = {}
    print('BUILD', name, round(time.time() - t0, 1), flush=True)
    if step == 1 and todo:
        # the soft plants behind her are drawn first, small, then shown through the camera only: same picture, a third of the time
        pl = [o for o in bpy.data.objects if o.instance_collection]; rest = [o for o in s.objects if o not in pl and o.type in ('MESH',) and not o.hide_render]; bg = f'{out}/bg_{name}'; os.makedirs(bg, exist_ok=True); im = s.render.image_settings
        for o in rest: o.hide_render = True
        s.render.use_motion_blur = False; s.render.resolution_percentage = 30; s.cycles.samples = 16; im.file_format = 'OPEN_EXR'; im.color_depth = '16'; t1 = time.time()
        BK = 3; near = lambda i: (i // BK * BK, i // BK * BK + BK)
        for i in sorted({q for j in todo for q in near(j)}):
            if os.path.exists(f'{bg}/{i:04d}.exr'): continue
            s.frame_set(i); s.render.filepath = f'{bg}/{i:04d}.exr'; bpy.ops.render.render(write_still=True)
        print('BG', round(time.time() - t1, 1), flush=True)
        for o in rest: o.hide_render = False
        for o in pl: o.hide_render = True
        s.render.use_motion_blur = True; s.render.resolution_percentage = 100; s.cycles.samples = spp; im.file_format = 'PNG'; im.color_mode = 'RGB'; im.color_depth = '8'
        s.cycles.use_adaptive_sampling = False; s.cycles.max_bounces = 5; s.cycles.denoising_quality = 'BALANCED'; s.cycles.sampling_pattern = 'BLUE_NOISE'
        wt = s.world.node_tree; g = G(wt); W0 = [n for n in wt.nodes if n.type == 'OUTPUT_WORLD'][0]; src = W0.inputs[0].links[0].from_socket; pic = bpy.data.images.load(f'{bg}/{near(todo[0])[0]:04d}.exr'); pic2 = bpy.data.images.load(f'{bg}/{near(todo[0])[1]:04d}.exr'); TX = [g.n('ShaderNodeTexImage', image=q, interpolation='Cubic', extension='EXTEND') for q in (pic, pic2)]; [wt.links.new(g.n('ShaderNodeTexCoord').outputs['Window'], q.inputs[0]) for q in TX]; mb_ = g.n('ShaderNodeMix'); mb_.data_type = 'RGBA'; wt.links.new(TX[0].outputs[0], mb_.inputs[6]); wt.links.new(TX[1].outputs[0], mb_.inputs[7])
        b2 = g.n('ShaderNodeBackground'); wt.links.new(mb_.outputs[2], b2.inputs[0]); mx = g.n('ShaderNodeMixShader'); wt.links.new(g.n('ShaderNodeLightPath').outputs['Is Camera Ray'], mx.inputs[0]); wt.links.new(src, mx.inputs[1]); wt.links.new(b2.outputs[0], mx.inputs[2]); wt.links.new(mx.outputs[0], W0.inputs[0])
    for i in todo:
        t1 = time.time()
        if step == 1: pic.filepath = f'{bg}/{near(i)[0]:04d}.exr'; pic.reload(); pic2.filepath = f'{bg}/{near(i)[1]:04d}.exr'; pic2.reload(); mb_.inputs[0].default_value = (i % BK) / BK; s.frame_set(i)
        else: fn(i / FPS)
        s.render.filepath = f'{out}/{name}_{i:04d}.png'; bpy.ops.render.render(write_still=True)
        print('F', name, i, round(time.time() - t1, 1), flush=True)
    if name == 'inside':
        for i in range(0, NF):
            fn(i / FPS); bpy.context.view_layer.update() if step != 1 else s.frame_set(i); marks[i] = {k: list(wcv(s, s.camera, V(p)))[:2] for k, p in fn.marks.items()}
        json.dump(marks, open(f'{out}/marks.json', 'w'))
