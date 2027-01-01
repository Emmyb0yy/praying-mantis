"""sound.py cuts.json OUT.wav MODE PACE   MODE: chord | none | notes.  All of it is made in code; nature sits in front."""
import sys,json,re,numpy as np
from paths import *
from scipy.signal import butter,sosfilt,fftconvolve
from scipy.io import wavfile
J=json.load(open(sys.argv[1])); C=J['cues']; T=J['total']+.02; out=sys.argv[2]; mode=sys.argv[3]; pace=float(sys.argv[4]); DUR=eval(re.search(r'DUR = (dict\(.*?\))',open(FILM).read()).group(1)); DUR={k:v*pace for k,v in DUR.items()}
sr=48000; n=int(sr*T); t=np.arange(n)/sr; r=np.random.default_rng(5)
def bp(x,a,b,o=2): return sosfilt(butter(o,[a,b],'band',fs=sr,output='sos'),x)
def lp(x,a,o=2): return sosfilt(butter(o,a,'low',fs=sr,output='sos'),x)
def slow(rate,seed,lo=0,hi=1): q=np.random.default_rng(seed); k=int(T*rate)+4; return lo+(hi-lo)*np.interp(t,np.arange(k)/rate,q.random(k))
def st(x,p): return np.stack([x*np.cos(p*1.5708),x*np.sin(p*1.5708)])
def ease(a,b): x=np.clip((t-a)/(b-a),0,1); return x*x*(3-2*x)
def on(s,a=.7,b=.7): return ease(C[s]-.1,C[s]+a)*(1-ease(C[s]+DUR[s]-b,C[s]+DUR[s]+.1)) if s in C else np.zeros(n)
o=np.zeros((2,n))
cold=np.clip(on('egg')+on('frost'),0,1); ins=on('inside'); spr=np.clip(on('hatch')+on('spring'),0,1); hit=C['turn']+.72*DUR['turn']; hush=1-.92*ease(C['turn']+.12*DUR['turn'],C['turn']+.45*DUR['turn'])*(1-ease(hit+1.6,hit+5)); insects=np.clip(1-cold-spr*.75,0,1)*hush*(1-.85*ins)
for c in (0,1):      # air: low body, grass above it, a thin whistle in winter
    w=r.standard_normal(n); body=lp(w,340)*.050*slow(.4,c+1,.5,1); grass=bp(w,1700,5200)*.011*slow(.8,c+5,.1,1)**2*(1-.6*cold); wh=bp(w,620,760)*.10*slow(.35,c+11,0,1)**2*cold; x=(body*(1+.7*cold)+grass+wh)*(1-.75*ins)*(.45+.55*hush); o[c]+=x
for f,p,per,g,off in ((4350,.2,.62,.017,.1),(4720,.78,.71,.012,.35),(4120,.55,.90,.007,.2)):   # field crickets
    e=np.zeros(n)
    for k in np.arange(off,T,per):
        k+=r.normal(0,.02)
        for j in range(3):
            a=int((k+j*.052)*sr); L=int(.030*sr)
            if 0<=a<n-L: e[a:a+L]+=np.sin(np.pi*np.arange(L)/L)**1.4*(.8+.2*j)
    o+=st(np.sin(2*np.pi*np.cumsum(f*(1+.002*np.sin(t*7+p*9)))/sr)*e*g*insects,p)
o+=st(bp(r.standard_normal(n),6200,9200)*(.5+.5*np.sign(np.sin(2*np.pi*23*t)))*.009*slow(.3,9,.2,1)*insects,.35)
if spr.max()>0:      # two small birds, far off, in spring
    for s in ('hatch','spring'):
        if s not in C: continue
        for k in np.arange(C[s]+.8,C[s]+DUR[s]-1,2.6):
            for j in range(r.integers(2,5)):
                L=int(.13*sr); a=int((k+j*.19)*sr); x=np.arange(L)/L; f0=r.uniform(2700,3600)
                if a+L<n: o[:,a:a+L]+=st(np.sin(2*np.pi*np.cumsum(f0*(1+.16*np.sin(x*np.pi)))/sr)*np.sin(np.pi*x)**1.3*.011,.2+.6*(int(k)%2))
F=np.zeros((2,n))
def tick(a,f,d,g,p,nz=.6):
    L=int(d*8*sr); i=int(a*sr); x=np.arange(L)/sr
    if i<0 or i+L>=n: return
    F[:,i:i+L]+=st((np.sin(2*np.pi*f*x)*np.exp(-x/d)*.6+nz*bp(r.standard_normal(L),f*.7,min(f*3,16000))*np.exp(-x/(d*.6)))*np.minimum(1,x/.0008)*g,p)
def rustle(a,d,g,p,lo=2500,hi=9000):
    i=int(a*sr); L=min(int(d*sr),n-i-1)
    if L<100 or i<0: return
    x=np.arange(L)/L; m=np.abs(lp(r.standard_normal(L),28)); m/=m.max()+1e-9; F[:,i:i+L]+=st(bp(r.standard_normal(L),lo,hi)*m*np.sin(np.pi*x)*g,p)
def at(s,u): return C[s]+u*DUR[s]
def buzz(a,b,p0,p1,g):
    i,j=int(a*sr),min(n,int(b*sr)); L=j-i; x=np.arange(L)/sr; f=205+18*np.sin(x*5)+10*np.sin(x*13); ph=2*np.pi*np.cumsum(f)/sr; s=sum(np.sin(ph*h+h)*(.9/h**1.1) for h in range(1,12)); k=np.linspace(0,1,L); e=(.12+.88*k**2.2)*np.minimum(1,(1-k)*L/sr/.05); p=p0+(p1-p0)*k; F[:,i:j]+=np.stack([s*np.cos(p*1.57),s*np.sin(p*1.57)])*lp(e,40)*g
for s in ('hatch','spring'):
    if s in C:
        for a in np.sort(r.uniform(.05,.97,46)): tick(at(s,a),r.uniform(3200,6200),.0025,r.uniform(.008,.026),r.uniform(.3,.7))
        for a in (.1,.33,.56,.78): rustle(at(s,a),1.2,.012,.5,4000,11000)
if 'hunt' in C:
    tl=C['hunt']+.24*DUR['hunt']; h=C['hunt']+.545*DUR['hunt']; buzz(max(C['hunt'],tl-1.5),tl,.95,.60,.018); tick(tl,1500,.004,.03,.6); [tick(tl+q,2100,.003,.014,.6) for q in (.4,.47,.9,.97)]
    tick(h,2300,.006,.13,.52,1.); tick(h+.012,900,.010,.08,.52); i=int((h+.05)*sr); buzz(h+.08,h+.55,.52,.52,.022); [tick(h+a+r.normal(0,.02),r.uniform(2200,4200),.0035,r.uniform(.02,.05),.52,1.) for a in np.arange(.95,DUR['hunt']*.42,.21)]
if 'molt' in C:
    for a in np.arange(.06,.60,.085): rustle(at('molt',a),.75,.030,.5,1800,7500); tick(at('molt',a+.02),r.uniform(1600,2800),.004,.018,.5,1.)
    rustle(at('molt',.62),DUR['molt']*.33,.022,.5,900,4200)
if 'arrive' in C:
    for a,b,q in ((.02,.42,8),(.62,1.0,7)):
        for k in np.linspace(a,b,q): [tick(at('arrive',k)+j*.05+r.normal(0,.01),r.uniform(900,1500),.006,r.uniform(.025,.045),.2+.25*k) for j in (0,1,2)]
if 'mate' in C: [rustle(at('mate',a),.8,.018,.45) for a in (.12,.42,.72)]
k0=C['turn']; rustle(at('turn',.42),.7,.026,.55); [tick(at('turn',a),1200,.005,.024,.55) for a in (.16,.20,.44)]
tick(hit-.02,2000,.009,.26,.5,1.); tick(hit,680,.016,.20,.48); tick(hit+.045,3200,.005,.09,.52,1.); rustle(hit+.02,.55,.075,.45,1500,8000); [tick(hit+a,r.uniform(1400,2600),.004,.045,.5,1.) for a in (.42,.70,.92)]
for a in np.arange(.3,DUR['headless']-.4,.483): [tick(C['headless']+a+j*r.uniform(.014,.03),r.uniform(1300,3000),.0045,r.uniform(.025,.07),.56,1.) for j in range(r.integers(2,5))]
for a in np.arange(.8,DUR['headless']-.5,1.256): rustle(C['headless']+a,.5,.012,.35)
if 'lay' in C:
    for a in np.sort(r.uniform(.03,.97,int(DUR['lay']*16))): f0=r.uniform(500,1500); L=int(.022*sr); i=int(at('lay',a)*sr); x=np.arange(L)/L; F[:,i:i+L]+=st(np.sin(2*np.pi*np.cumsum(f0*(1+.8*x))/sr)*np.sin(np.pi*x)*r.uniform(.004,.016),r.uniform(.3,.45)) if i+L<n else 0
if 'frost' in C: [tick(at('frost',a),r.uniform(4200,7500),.0030,r.uniform(.008,.02),r.uniform(.2,.8),.4) for a in np.sort(r.uniform(.05,.9,16))]
def room(x,g=.10,d=.28):
    L=int(d*4*sr); q=np.random.default_rng(2); ir=np.stack([lp(q.standard_normal(L),3800)*np.exp(-np.arange(L)/sr/d) for _ in (0,1)]); ir/=np.sqrt((ir**2).sum(1,keepdims=True)); return x+g*np.stack([fftconvolve(x[c],ir[c])[:n] for c in (0,1)])
M=np.zeros((2,n)); ch=[(110,164.81,220,277.18),(98,146.83,196,246.94),(92.5,138.59,185,220),(82.41,123.47,164.81,207.65)]; calm=1-.55*ease(C['turn']+1,hit)*(1-ease(hit+2,hit+5))
if mode=='chord':
    L=8.6*pace/.82; a=0;i=0
    while a<T:
        e=np.clip((t-a+1.4)/2.4,0,1)*np.clip((a+L+1.0-t)/2.2,0,1); e=np.sin(e*np.pi/2)**2
        for f in ch[i%4]:
            for d,p in ((-.25,.25),(0,.5),(.3,.75)): M+=st(np.sin(2*np.pi*(f+d)*t+p*9)*e*(110/f)**.6*.0145*(1+.15*np.sin(t*.8+f)),p)
        a+=L; i+=1
    M*=calm
if mode=='notes':
    # sparse, soft struck notes; one bar of rest around the strike, one low note after it
    seq=[(440,.8),(554.37,.55),(659.25,.5),(493.88,.55),(369.99,.7),(440,.5),(329.63,.6),(415.3,.45)]; a=1.6; i=0; gap=3.05
    def note(a,f,g):
        x=np.clip(t-a,0,None); s=sum(np.sin(2*np.pi*f*h*x*(1+.0004*h*h))*np.exp(-x*(1.1+h*1.3))/h**2.0 for h in (1,2,3,4))*(1-np.exp(-x/.009))*(t>=a); return st(lp(s,2300)*g*.062,.5+.12*np.sin(a))
    while a<T-2.5:
        f,g=seq[i%8]
        if not (C['turn']+.35*DUR['turn']<a<hit+2.0): M+=note(a,f,g); M+=note(a+.02,f/2,g*.35) if i%4==0 else 0
        a+=gap*(1 if i%3 else 1.45); i+=1
    M+=note(hit+2.4,146.83,.5); M=room(M,.45,.7)*.55
x=room(o+F*1.75)+M; fade=np.clip(t/1.0,0,1)*np.clip((T-t)/1.6,0,1); x*=fade; x*=.050/np.sqrt((x**2).mean()); x=np.tanh(x/.62)*.62; wavfile.write(out,sr,(x.T*32767).astype(np.int16)); print('ok',round(T,2))
