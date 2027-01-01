"""Plants, ground and light for the mantis film."""
from mlib import *
from paths import *
R=np.random.default_rng(11)

def plant_mat(name,main,second,trans=.4,rough=.5,veins=True,scale=1.):
    m,t,o=nt(name); g=G(t); uv=g.n('ShaderNodeTexCoord').outputs['UV']; sep=g.n('ShaderNodeSeparateXYZ'); t.links.new(uv,sep.inputs[0])
    n=g.noise(1.1/scale,5); c=g.mix(n,hexc(main),hexc(second)); info=g.n('ShaderNodeObjectInfo').outputs['Random']
    c=g.mix(g.math('MULTIPLY',info,.35),c,hexc(second)); h=n
    if veins:
        d=g.math('ABSOLUTE',g.math('SUBTRACT',sep.outputs[1],.5)); mid=g.ramp(d,[(0,(1,1,1)),(.05,(0,0,0))])
        w=g.math('SINE',g.math('MULTIPLY',g.math('SUBTRACT',sep.outputs[0],g.math('MULTIPLY',d,.35)),130.)); w2=g.ramp(g.math('MULTIPLY_ADD',w,.5,.5),[(.86,(0,0,0)),(1,(1,1,1))])
        c=g.mix(g.math('MULTIPLY',mid,.6),c,g.mix(.6,c,hexc('dfe3a8'))); c=g.mix(g.math('MULTIPLY',w2,.18),c,hexc('dfe3a8')); h=g.math('ADD',g.math('MULTIPLY',w2,-.4),g.math('ADD',n,g.math('MULTIPLY',mid,-.6)))
    h=h if veins else g.math('ADD',h,g.math('MULTIPLY',g.math('SINE',g.math('MULTIPLY',sep.outputs[1],75.)),.35))
    b=g.n('ShaderNodeBump',i={'Strength':.35,'Distance':.03*scale,'Height':h})
    p=g.n('ShaderNodeBsdfPrincipled',i={'Base Color':c,'Roughness':rough,'Normal':b.outputs[0],'Specular IOR Level':.35}); tr=g.n('ShaderNodeBsdfTranslucent',i={'Color':g.mix(.35,c,hexc('c9d84a'))})
    mx=g.n('ShaderNodeMixShader',i={0:trans}); t.links.new(p.outputs[0],mx.inputs[1]); t.links.new(tr.outputs[0],mx.inputs[2]); t.links.new(mx.outputs[0],o.inputs[0]); return m

def sheet(L,W,bend=.5,cup=.25,twist=0.,nu=22,nv=7,prof=None):
    """leaf or blade along +X, returns verts, faces, uv"""
    u=np.linspace(0,1,nu); wv=(ip(u,[0,.08,.35,.75,1],[.12,.45,1,.55,.01]) if prof is None else prof(u))*W; a=-bend*u; x=np.cumsum(np.cos(a))*L/nu; z=np.cumsum(np.sin(a))*L/nu; vs=[];uv=[]
    for i in range(nu):
        for j in range(nv):
            q=j/(nv-1)*2-1; tw=twist*u[i]; y=q*wv[i]; zz=cup*wv[i]*q*q+.03*W*math.sin(u[i]*17+q*2)*abs(q); vs.append((x[i]-math.sin(a[i])*zz*1, y*math.cos(tw)-zz*math.sin(tw), z[i]+zz*math.cos(tw)+y*math.sin(tw))); uv.append((u[i],j/(nv-1)))
    return np.array(vs),[(i*nv+j,(i+1)*nv+j,(i+1)*nv+j+1,i*nv+j+1) for i in range(nu-1) for j in range(nv-1)],np.array(uv)

def xf(v,loc=(0,0,0),yaw=0,pitch=0,roll=0,s=1.):
    M=Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(-pitch,3,'Y')@Matrix.Rotation(roll,3,'X'); return np.asarray(v)*s@np.array(M).T+np.asarray(loc)

def stem_obj(P,r,mat,name='stem',coll=None,n=14):
    P=np.asarray(P,float); mb=MB(); v,f,uv=loft(P,r,r,n,up=(.1,.97,.2)); mb.add(v,f,uv=uv); return mb.obj(name,mat,coll,1)

def hidden(name):
    c=bpy.data.collections.new(name); return c

def goldenrod(name,H=60,leafm=None,stemm=None,flm=None,seed=0,plume=True,leaves=26):
    """one plant in its own collection, base at origin"""
    r=np.random.default_rng(seed); c=hidden(name); t=np.linspace(0,1,24); P=np.c_[1.5*np.sin(t*2+seed)*t,1.5*np.cos(t*1.5+seed)*t,t*H]; stem_obj(P,.28-.17*t,stemm,name+'s',c)
    mb=MB()
    for k in range(leaves):
        q=.08+.72*k/leaves; b=P[int(q*23)]; v,f,uv=sheet(r.uniform(6,9)*(1.1-.5*q),r.uniform(.55,.8),bend=r.uniform(.5,1.2),nu=14,nv=5); mb.add(xf(v,b,k*2.4+r.uniform(-.3,.3),r.uniform(.3,.8)),f,uv=uv)
    mb.obj(name+'l',leafm,c)
    if plume:
        mb=MB(); ph=(1+5**.5)/2; ico=np.array([(0,1,ph),(0,-1,ph),(0,1,-ph),(0,-1,-ph),(1,ph,0),(-1,ph,0),(1,-ph,0),(-1,-ph,0),(ph,0,1),(ph,0,-1),(-ph,0,1),(-ph,0,-1)])/1.9
        F=[(0,1,8),(0,8,4),(0,4,5),(0,5,10),(0,10,1),(1,6,8),(8,6,9),(8,9,4),(4,9,2),(4,2,5),(5,2,11),(5,11,10),(10,11,7),(10,7,1),(1,7,6),(3,9,6),(3,2,9),(3,11,2),(3,7,11),(3,6,7)]
        for k in range(26):
            q=.74+.26*k/26; b=P[min(23,int(q*23))]+(0,0,(q*23%1)*H/23); L=(1.05-q)*26+1.2; a=k*2.4; 
            for j in range(int(7+L*3)):
                d=(j+1)/(7+L*3)*L; p=b+np.array([math.cos(a)*d,math.sin(a)*d,d*.55-d*d*.045])+r.normal(0,.16,3); mb.add(ico*r.uniform(.13,.24)+p,F)
        mb.obj(name+'f',flm,c)
    return c

def grasstuft(name,mat,H=45,n=36,seed=0,spread=6,W=.35):
    r=np.random.default_rng(seed); c=hidden(name); mb=MB()
    for k in range(n):
        v,f,uv=sheet(r.uniform(.5,1.1)*H,W*r.uniform(.6,1.2),bend=r.uniform(.3,1.6),cup=.5,nu=12,nv=3,prof=lambda u:ip(u,[0,.2,.7,1],[.6,1,.7,.01])); mb.add(xf(v,(r.normal(0,spread),r.normal(0,spread),0),r.uniform(0,6.28),r.uniform(1.1,1.5)),f,uv=uv)
    mb.obj(name+'b',mat,c); return c

def inst(c,loc,rot=0,s=1.,tilt=(0,0)):
    o=bpy.data.objects.new('i',None); o.instance_type='COLLECTION'; o.instance_collection=c; o.location=loc; o.rotation_euler=(tilt[0],tilt[1],rot); o.scale=(s,)*3; bpy.context.scene.collection.objects.link(o); return o

def blob(name,mat,seed,n=26):
    r=np.random.default_rng(seed); c=hidden(name); mb=MB()
    for k in range(n):
        p=r.normal(0,1,3)*(1.1,1.1,.75); s=r.uniform(.45,.9); th=np.linspace(0,np.pi,9); ph=np.linspace(0,2*np.pi,13)[:-1]
        v=np.array([(math.sin(a)*math.cos(b),math.sin(a)*math.sin(b),math.cos(a)) for a in th for b in ph]); v*=(1+.18*np.sin(v@r.normal(0,5,3))+.12*np.sin(v@r.normal(0,11,3)))[:,None]
        mb.add(v*s+p,[(i*12+j,(i+1)*12+j,(i+1)*12+(j+1)%12,i*12+(j+1)%12) for i in range(8) for j in range(12)])
    mb.obj(name+'m',mat,c); return c

def haze_mat(m,color,near,far,amount=1.):
    """mix distant things toward the sky colour, cheaper than real haze"""
    t=m.node_tree; g=G(t); o=[n for n in t.nodes if n.type=='OUTPUT_MATERIAL'][0]; src=o.inputs[0].links[0].from_socket; d=g.n('ShaderNodeCameraData').outputs['View Distance']
    f=g.n('ShaderNodeMapRange',i={'From Min':near,'From Max':far,'To Min':0.,'To Max':amount}); g.set(f.inputs['Value'],d); e=g.n('ShaderNodeEmission',i={0:hexc(color) if isinstance(color,str) else color})
    mx=g.n('ShaderNodeMixShader'); t.links.new(f.outputs[0],mx.inputs[0]); t.links.new(src,mx.inputs[1]); t.links.new(e.outputs[0],mx.inputs[2]); t.links.new(mx.outputs[0],o.inputs[0]); return m

PALS=dict(
 summer=dict(leaf=('4f7a2c','86a344'),grass=('6f8f3a','a9b45c'),fl=('d9a41c','f0cf4a'),stem=('6f7f3c','8d7a4a'),tree=('3f5f2c','6d8a42'),ground=('6e8a3c','b3a75c'),sky=[(.40,hexc('b9c79a')),(.49,hexc('e6ecec')),(.56,hexc('bcd4ea')),(.8,hexc('6f9fd8'))],haze='dfe8ea',sun=((.45,.65,-.75),4.2,(1,.93,.80))),
 autumn=dict(leaf=('8a6a2e','b5863c'),grass=('8f7a3a','e0c27a'),fl=('b9a58a','e3d6c0'),stem=('7a5a36','9a7a4c'),tree=('7d4c22','d9a545'),ground=('8c7a3c','d8b868'),sky=[(.40,hexc('d9b98a')),(.49,hexc('ffe2b0')),(.56,hexc('f6d9b6')),(.8,hexc('a9b8cc'))],haze='f6d8a8',sun=((-.35,-.93,-.24),6.5,(1,.74,.42))))

PALS['spring']=dict(PALS['autumn'],leaf=('5f7a2e','9a9a44'),grass=('87934a','c2b468'),fl=('e6dcae','f3e9c8'),stem=('6d6238','8d7a4a'),tree=('6c7434','a99a46'),ground=('8d9248','c4b468'),sun=((-.35,-.93,-.26),6.0,(1,.80,.52)))
PALS['late']=dict(PALS['autumn'],leaf=('66752c','a8903e'),grass=('9c8f48','cfb970'),fl=('d3a032','ecc65a'),stem=('6f6a36','94764a'),tree=('78702f','b9923e'),ground=('9a8d48','cbb16c'))
PALS['winter']=dict(PALS['autumn'],leaf=('7d6248','a08a70'),grass=('b3a184','ddd0b8'),fl=('a89a88','d8cfc2'),stem=('6b5540','94806a'),tree=('8a7466','b7a292'),ground=('cfc6bb','ece6de'),sky=[(.40,hexc('d9ccc0')),(.49,hexc('ffe6cc')),(.56,hexc('f0dcd2')),(.8,hexc('b4c0d0'))],haze='f4dfcf',sun=((-.35,-.93,-.20),5.0,(1,.80,.58)))
def meadow(kind='summer',z0=-84,clear=70,seed=5,density=1.):
    r=np.random.default_rng(seed); p=PALS[kind]; world_grad(p['sky'],1.0); sun(p['sun'][0],p['sun'][1],2.,p['sun'][2])
    lm=plant_mat('leaf',*p['leaf']); gm=plant_mat('grass',*p['grass'],veins=False,trans=.45); fm=plant_mat('flower',*p['fl'],veins=False,trans=.35); sm=plant_mat('stemm',*p['stem'],veins=False,trans=0.); tm=plant_mat('tree',*p['tree'],veins=False,trans=.15,scale=8.); grd=plant_mat('ground',*p['ground'],veins=False,trans=0.,scale=30.)
    for m in (lm,gm,fm,sm): haze_mat(m,p['haze'],60,900,.75)
    haze_mat(tm,p['haze'],200,2600,.85); haze_mat(grd,p['haze'],60,1800,.8)
    G1=[goldenrod(f'gr{i}',r.uniform(48,66),lm,sm,fm,i) for i in range(4)]; G2=[grasstuft(f'gt{i}',gm,r.uniform(34,52),40,i) for i in range(4)]; T=[blob(f'tr{i}',tm,i) for i in range(4)]
    mesh_obj('ground',[(-4000,-4000,z0),(4000,-4000,z0),(4000,4000,z0),(-4000,4000,z0)],[(0,1,2,3)],grd,smooth=False)
    # plants thin out near the subject; everything sits behind it on +Y or well to the sides
    for k in range(int(1700*density)):
        d=clear+620*r.random()**1.4; a=r.uniform(-3.14,3.14); x=d*math.sin(a); y=d*math.cos(a)
        c=(G1 if r.random()<.30 else G2)[r.integers(4)]; inst(c,(x,y,z0+r.uniform(-10,6)),r.uniform(0,6.28),r.uniform(.8,1.15),(r.normal(0,.08),r.normal(0,.08)))
    for k in range(int(380*density)):
        d=r.uniform(900,2600); a=r.uniform(-3.14,3.14); s=r.uniform(55,130); inst(T[r.integers(4)],(d*math.sin(a),d*math.cos(a),z0+s*.55),r.uniform(0,6),s)
    return dict(leaf=lm,grass=gm,flower=fm,stem=sm)

def studio(bg='f3ecdf',floor_z=None):
    c=hexc(bg); world_grad([(0,c),(1,c)],.95); t=bpy.context.scene.world.node_tree; g=G(t); b=[n for n in t.nodes if n.type=='BACKGROUND'][0]
    lp=g.n('ShaderNodeLightPath').outputs['Is Camera Ray']; g.set(b.inputs[1],g.math('MULTIPLY_ADD',lp,2.6,.75)); area((-14,-16,22),(0,0,0),12,5200,(1,.96,.9)); area((18,14,14),(0,0,1),7,2600,(1,.98,.95)); area((6,-26,2),(0,0,0),12,700,(.92,.96,1))
    if floor_z is not None:
        m,t,o=nt('floor'); g=G(t); p=g.n('ShaderNodeBsdfPrincipled',i={'Base Color':c,'Roughness':.9,'Specular IOR Level':.1}); t.links.new(p.outputs[0],o.inputs[0]); mesh_obj('floor',[(-400,-400,floor_z),(400,-400,floor_z),(400,400,floor_z),(-400,400,floor_z)],[(0,1,2,3)],m,smooth=False)

def perch(M=None,mat=None,r=.17,seed=1,x0=-13,x1=9,zc=-1.55,sag=.6,tilt=0.):
    """a stem under the animal; returns f(x)-> point on top of the stem, in world space"""
    x=np.linspace(x0,x1,60); c=lambda q:np.array([q,.22*math.sin(q*.45+seed),zc+tilt*q-sag*(q/12)**2+.07*math.sin(q*.9)]); P=np.array([c(q) for q in x])
    stem_obj(P,r*(1.08-.02*(x-x0)),mat,'perch'); 
    R=lambda q:.975*r*(1.08-.02*(min(x1,max(x0,q))-x0))      # the stem thins along its length
    def pt(q,s=0): return V(c(q))+V((0,s*R(q)*.75,R(q)*(1-min(1,(s*.75)**2))**.5))
    pt.r=r; pt.top=lambda x,y:c(x)[2]+R(x)*max(0.,1-min(1.,((y-c(x)[1])/R(x))**2))**.5; return pt
def stand(m,pt,**kw):
    """put all six... four walking feet on the perch"""
    m.ground=pt
    f=dict(mL=pt(1.35,1),mR=pt(.75,-1),hL=pt(-3.15,1),hR=pt(-3.85,-1)); 
    for k in list(f): f[k+'d']=(.85 if k[0]=='m' else -.95,0,-.05)
    f.update(kw.pop('feet',{})); m.pose(feet=f,**kw)

def plate(kind,R=7,rot=0.,strength=1.,light=1.):
    """pre-rendered, lens-blurred meadow wrapped round the scene, plus its sun"""
    w=bpy.context.scene.world; t=w.node_tree
    for n in list(t.nodes): t.nodes.remove(n)
    g=G(t); mp=g.n('ShaderNodeMapping'); mp.inputs['Rotation'].default_value=(0,0,rot-math.pi/2); t.links.new(g.n('ShaderNodeTexCoord').outputs['Generated'],mp.inputs[0])
    e=g.n('ShaderNodeTexEnvironment',image=bpy.data.images.load(f'{WORK}/bg_{kind}_{R}.exr')); t.links.new(mp.outputs[0],e.inputs[0]); b=g.n('ShaderNodeBackground',i={0:e.outputs[0],1:strength}); t.links.new(b.outputs[0],t.nodes.new('ShaderNodeOutputWorld').inputs[0])
    p=PALS[kind]; return sun(p['sun'][0],p['sun'][1]*light,1.5,p['sun'][2])
def mats(kind,scale=1.):
    p=PALS[kind]; return dict(leaf=plant_mat('leaf',*p['leaf']),grass=plant_mat('grass',*p['grass'],veins=False,trans=.45),flower=plant_mat('flower',*p['fl'],veins=False,trans=.35),stem=plant_mat('stemm',*p['stem'],veins=False,trans=0.))

def near_plants(mt,seed=2,n=26,ymin=16,ymax=70,xw=40,z=-52,front=2):
    """a few real plants behind the subject, and one or two soft ones in front of the lens"""
    r=np.random.default_rng(seed); G1=[goldenrod(f'ng{i}',r.uniform(48,60),mt['leaf'],mt['stem'],mt['flower'],i+20) for i in range(2)]; G2=[grasstuft(f'nt{i}',mt['grass'],r.uniform(40,54),26,i+20,spread=8) for i in range(2)]
    for k in range(n):
        y=r.uniform(ymin,ymax); c=(G1 if r.random()<.45 else G2)[r.integers(2)]; inst(c,(r.uniform(-xw,xw)*(1+y/60),y,z+r.uniform(-12,2)-.10*y),r.uniform(0,6.28),r.uniform(.8,1.1),(r.normal(0,.12),r.normal(0,.12)))

def dress(pt,mt,xs,seed=4,L=(4.5,7.5),W=.75):
    """leaves growing from the perch, each with a short stalk"""
    r=np.random.default_rng(seed)
    for i,x in enumerate(xs):
        yaw=r.uniform(-.9,.9)+(math.pi if i%2 else 0)*.0; v,f,uv=sheet(r.uniform(*L),W*r.uniform(.8,1.15),r.uniform(.5,1.2),cup=.35,twist=r.uniform(-.5,.5),nu=44,nv=15); mesh_obj('lf',xf(v,pt(x)-V((0,0,.12)),yaw+(1.9 if i%2 else -.6),r.uniform(.5,1.)),f,mt['leaf'],uv=uv)
