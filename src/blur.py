"""blur.py KIND...   gives each painted meadow the soft round blur of a close-up lens"""
import bpy,sys,numpy as np
from paths import *
from scipy.signal import fftconvolve
from PIL import Image
for kind in sys.argv[1:]:
    im=bpy.data.images.load(f'{WORK}/plate_{kind}.exr'); w,h=im.size; a=np.empty(w*h*4,np.float32); im.pixels.foreach_get(a); a=a.reshape(h,w,4)[...,:3]
    if kind!='summer':   # bokeh: backlit seed heads and dew catching the low sun
        q=np.random.default_rng(8); a=a.copy(); yy=np.arange(h)
        for i in range(360):
            x0=int(q.normal(w*.5,w*.17))%w; y0=int(h*.5-abs(q.normal(0,h*.075))+h*.03); g=q.uniform(1,16)*np.exp(-((x0-w*.527)/(w*.12))**2); c=np.array([1.,.58,.19])*.8*g*(1. if q.random()<.8 else 2.); a[max(0,min(h-2,y0)),x0]+=c*3
    for R in (7,):
        y,x=np.mgrid[-R:R+1,-R:R+1]; k=np.clip(R+.5-np.hypot(x,y),0,1); k/=k.sum(); p=np.concatenate([a[:,-R:],a,a[:,:R]],1); p=np.pad(p,((R,R),(0,0),(0,0)),'edge'); p=np.minimum(p,220)
        b=np.stack([fftconvolve(p[...,c],k,'valid') for c in range(3)],-1).astype(np.float32)
        o=bpy.data.images.new(f'o{R}',w,h,float_buffer=True,alpha=False); o.pixels.foreach_set(np.dstack([b,np.ones((h,w),np.float32)]).ravel()); o.file_format='OPEN_EXR'; o.filepath_raw=f'{WORK}/bg_{kind}_{R}.exr'; o.save()
        if R==7:
            v=np.clip(b[::-1]/(b[::-1]+.6)*1.35,0,1)**(1/2.2); Image.fromarray((v*255).astype(np.uint8)).save(f'{WORK}/bg_{kind}.jpg')
