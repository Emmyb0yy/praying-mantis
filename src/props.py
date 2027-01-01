from env import *
def ootheca(loc=(0,0,0),mat=None,size=1.15,name='egg',pale=False):
    """dried froth egg case wrapped round a twig (twig runs along X here)"""
    m,t,o=nt(name+'m'); g=G(t); co=g.n('ShaderNodeTexCoord').outputs['Object']; vo=g.n('ShaderNodeTexVoronoi',i={'Scale':13.}); t.links.new(co,vo.inputs['Vector']); vo2=g.n('ShaderNodeTexVoronoi',i={'Scale':34.}); t.links.new(co,vo2.inputs['Vector'])
    n=g.noise(3.,6); h=g.math('ADD',g.math('MULTIPLY',vo.outputs[0],-1.),g.math('ADD',g.math('MULTIPLY',vo2.outputs[0],-.6),n)); c=g.mix(n,hexc('d8c39a' if pale else 'b08c58'),hexc('f1e6cb' if pale else 'dcc496')); c=g.mix(g.math('MULTIPLY',vo2.outputs[0],.9,clamp=True),c,hexc('a88a5c' if pale else '80603a'))
    b=g.n('ShaderNodeBump',i={'Strength':.75,'Distance':.06,'Height':h}); p=g.n('ShaderNodeBsdfPrincipled',i={'Base Color':c,'Roughness':.72,'Normal':b.outputs[0],'Subsurface Weight':.3,'Subsurface Radius':(1,.7,.35),'Subsurface Scale':.12,'Specular IOR Level':.25}); t.links.new(p.outputs[0],o.inputs[0])
    nu,nv=150,190; th=np.linspace(0,np.pi,nu); ph=np.linspace(0,2*np.pi,nv,endpoint=False); T,P=np.meshgrid(th,ph,indexing='ij'); d=np.stack([np.cos(T),np.sin(T)*np.cos(P),np.sin(T)*np.sin(P)],-1); r=np.random.default_rng(3)
    k=1+.016*np.sin(d[...,0]*30+1.5*np.sin(P*2)+.8*np.sin(P*5))*np.sin(T)**.5+sum(.026/(1+i*.4)*np.sin(d@r.normal(0,3+i*2.2,3)+r.uniform(0,6)) for i in range(7)); ridge=np.exp(-((P-np.pi/2)/.30)**2)*np.sin(T); k=k-.10*ridge+.05*np.exp(-((abs(P-np.pi/2)-.34)/.10)**2)*np.sin(T)*(1+.6*np.sin(d[...,0]*38))
    v=d*k[...,None]*np.array([1.18,.98,.95])*size; f=[(i*nv+j,(i+1)*nv+j,(i+1)*nv+(j+1)%nv,i*nv+(j+1)%nv) for i in range(nu-1) for j in range(nv)]
    ob=mesh_obj(name,v.reshape(-1,3),f,m); ob.location=loc; return ob

def nymph(i,S=.17,**kw):
    return Mantis(f'n{i}','female',scale=S,wings=False,nymph=True,**kw)
def silk(a,b,mat):
    P=np.linspace(a,b,8); return stem_obj(P,.006,mat,'silk',n=5)
def silk_mat():
    m,t,o=nt('silk'); g=G(t); p=g.n('ShaderNodeBsdfPrincipled',i={'Base Color':(.9,.9,.85),'Roughness':.3}); t.links.new(p.outputs[0],o.inputs[0]); return m
