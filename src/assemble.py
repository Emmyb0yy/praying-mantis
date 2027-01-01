"""assemble.py FRAMES_DIR W OUT.mp4 STEP PACE shots...   joins shots with half-second dissolves and sets the captions"""
import sys,glob,json,os,subprocess,numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from paths import *
d,W,out,step,pace=sys.argv[1],int(sys.argv[2]),sys.argv[3],int(sys.argv[4]),float(sys.argv[5]); shots=sys.argv[6:]; H=W*9//16; fps=24//step; X=max(1,round(.5*fps)); K=W/1920
F6=lambda s:ImageFont.truetype(f'{FONTS}/InterTight-600.ttf',round(s*K)); F4=lambda s:ImageFont.truetype(f'{FONTS}/InterTight-400.ttf',round(s*K))
# (start, end) are fractions of the shot
CAP=dict(egg=[(.52,.97,'Up to 600 eggs wait out winter\nin a case of hardened foam.')],hatch=[(.10,.50,'They hatch together in spring\nand hang below the case.'),(.56,.95,'About 9 in 10 will die\nbefore they grow up.')],hunt=[(.10,.62,'They eat almost any animal\nthey can hold.')],
 molt=[(.10,.52,'She sheds her skin six or seven times.'),(.60,.95,'The last time, she has wings.')],adult=[(.14,.92,'By late summer she is full grown,\nabout 11 centimetres long.')],arrive=[(.14,.85,'A male comes up behind her, slowly.')],mate=[(.14,.90,'Mating takes more than three hours,\non average.')],
 turn=[(.16,.62,'Sometimes, she turns on him.')],headless=[(.08,.46,'She eats him, head first.'),(.52,.96,'His body can go on mating\nwithout it.')],inside=[(.10,.46,'In the wild, this happens in\n13 to 28% of encounters.'),(.53,.96,'What she eats of him\ngoes into her eggs.')],
 lay=[(.12,.88,'She lays them before the cold,\nin foam that hardens around them.')],frost=[(.16,.90,'The first freeze kills her.')],spring=[(.20,.62,'And in spring, they hatch.')])
def textlayer(lines,font,xy=None,align='center',base=.905):
    im=Image.new('L',(W,H),0); dr=ImageDraw.Draw(im); lh=font.size*1.28; ls=lines.split('\n'); y=H*base-lh*len(ls)
    for i,l in enumerate(ls): w=dr.textlength(l,font=font); dr.text(((W-w)/2 if align=='center' else xy[0],(y+i*lh) if xy is None else xy[1]+i*lh),l,font=font,fill=255)
    a=np.asarray(im,np.float32)/255; sh=np.asarray(im.filter(ImageFilter.GaussianBlur(9*K)),np.float32)/255; sh2=np.asarray(im.filter(ImageFilter.GaussianBlur(2.2*K)),np.float32)/255; return a,np.clip(sh*.85+sh2*.45,0,.75)
def put(f,l,k): a,s=l; return (f*(1-(s*k)[...,None]))*(1-(a*k)[...,None])+255*(a*k)[...,None]
def env(t,a,b,r=.45): return max(0,min(1,(t-a)/r,(b-t)/r))
layers={s:[(a,b,textlayer(x,F6(56))) for a,b,x in CAP.get(s,[])] for s in shots}
t1=textlayer('One Year',F6(118),(110*K,H*.70),'left'); t2=textlayer('The life of a praying mantis',F4(48),(116*K,H*.70+140*K),'left'); marks=json.load(open(f'{d}/marks.json')) if os.path.exists(f'{d}/marks.json') else {}
def frames(s):
    fs=sorted(glob.glob(f'{d}/{s}_*.png')); n=len(fs); D=n/fps
    for i,p in enumerate(fs):
        im=Image.open(p).convert('RGB'); im=im if im.size==(W,H) else im.resize((W,H),Image.LANCZOS); f=np.asarray(im,np.float32); y_=f@np.array([.2126,.7152,.0722],np.float32); f=y_[...,None]+(f-y_[...,None])*1.10; q=np.clip(f/255,0,1); f=255*(q+.22*(q-.5)*q*(1-q)*2); t=i/fps
        if s=='egg': k=env(t,.5,.47*D); f=put(put(f,t1,k),t2,env(t,.9,.47*D)) if k>0 else f
        for a,b,l in layers[s]:
            k=env(t,a*D,b*D)
            if k>0: f=put(f,l,k)
        if s=='inside' and marks:
            k=env(t,.55*D,.96*D,.5); m=marks.get(str(int(p[-8:-4])))
            if k>0 and m:
                L=Image.new('L',(W,H),0); dr=ImageDraw.Draw(L); fo=F6(46)
                for key,txt,dx,dy in (('eggs','Eggs',-130,-230),('food','His nutrients',250,-300)):
                    x,y=m[key][0]*W,(1-m[key][1])*H; x2,y2=x+dx*K,y+dy*K; g=min(1,k*1.0); dr.line((x,y,x+(x2-x)*g,y+(y2-y)*g),fill=255,width=max(1,round(3*K))); dr.ellipse((x-5*K,y-5*K,x+5*K,y+5*K),fill=255); w=dr.textlength(txt,font=fo); dr.text((x2-w/2,y2-62*K),txt,font=fo,fill=255)
                a=np.asarray(L,np.float32)/255; sh=np.asarray(L.filter(ImageFilter.GaussianBlur(6*K)),np.float32)/255; f=put(f,(a,np.clip(sh*.9,0,.6)),k)
        yield f
pipe=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-crf','17','-preset','medium','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',out],stdin=subprocess.PIPE)
tail=[]; tot=0; cues={}
for si,s in enumerate(shots):
    cues[s]=tot/fps; buf=[]
    for i,f in enumerate(frames(s)):
        if i<len(tail): k=(i+1)/(len(tail)+1); k=k*k*(3-2*k); f=tail[i]*(1-k)+f*k
        buf.append(f)
        if len(buf)>X: g=buf.pop(0); pipe.stdin.write(np.clip(g+.5,0,255).astype(np.uint8).tobytes()); tot+=1
    tail=buf
n=len(tail); fo=round(1.2*fps)
for g in tail: pipe.stdin.write(np.clip(g+.5,0,255).astype(np.uint8).tobytes()); tot+=1
pipe.stdin.close(); pipe.wait(); json.dump(dict(cues=cues,total=tot/fps),open(out+'.json','w')); print(round(tot/fps,2),{k:round(v,2) for k,v in cues.items()})
