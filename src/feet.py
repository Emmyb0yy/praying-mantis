"""feet.py SHOT...  gap (cm) between each foot and the twig surface, sampled through each shot; + = floating, - = inside"""
import sys; from film import *
import film
for name in sys.argv[1:]:
    reset(320,180,1); P=[]; op=film.perch
    def perch2(*a,**k):
        p=op(*a,**k); P.append((p,k.get('r',.17))); return p
    film.perch=perch2; Ms=[]; oi=Mantis.__init__
    D=DUR[name]*PACE; pl=film.plate; film.plate=lambda *a,**k:None; np_=film.near_plants; film.near_plants=lambda *a,**k:None
    fn,key=globals()['shot_'+name](D); film.perch=op; film.plate=pl; film.near_plants=np_; ani={}
    import gc
    for o in gc.get_objects():
        if isinstance(o,Mantis) and o.parts: ani[o.name]=o
    pt,r=P[0]; from mathutils.bvhtree import BVHTree; bpy.context.view_layer.update(); so=bpy.data.objects['perch']; bv=BVHTree.FromObject(so,bpy.context.evaluated_depsgraph_get())
    def hit(q): h=bv.ray_cast(V((q[0],q[1],q[2]+3)),V((0,0,-1))); return h[0].z if h[0] else pt(q[0]).z-r
    xs=np.linspace(-22,16,1500); C=np.array([pt(x)-V((0,0,r*.72)) for x in xs]); res={}
    for i in range(0,round(D*24),6):
        fn(i/24)
        for nm,m in ani.items():
            if nm.startswith('n'): continue
            if not hasattr(m,'world') : continue
            try: m.world
            except: continue
            for f in ('mL','mR','hL','hR'):
                w=m.world.get(f[0]+'tar'+f[1]); 
                if w is None: continue
                a=np.array(w.translation); b=np.array(w@V((m.legL[f[0]][2]*.95,0,0))); g=[q[2]-hit(q) for q in (a,b)]; res.setdefault((nm,f),[]).append(g)
    print('==',name); 
    for k,v in res.items(): v=np.array(v); print(k,'ankle',v[:,0].min().round(2),v[:,0].max().round(2),'toe',v[:,1].min().round(2),v[:,1].max().round(2))
    print('  reach short by', {k:round(max(0,getattr(m,'miss',0)),3) for k,m in ani.items()})
