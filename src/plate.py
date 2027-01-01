"""plate.py KIND   paints the far meadow once, all the way round. KIND: spring, late, autumn, winter"""
import sys
from env import *
import time
kind=sys.argv[-1]; s=reset(1920,960,8); s.cycles.adaptive_threshold=.08; s.cycles.max_bounces=3
meadow(kind); 
# soft clouds in the sky
t=s.world.node_tree; g=G(t); b=[n for n in t.nodes if n.type=='BACKGROUND'][0]; src=b.inputs[0].links[0].from_socket; tc=g.n('ShaderNodeTexCoord').outputs['Generated']
mp=g.n('ShaderNodeMapping',i={'Scale':(1.6,1.6,6.)}); t.links.new(tc,mp.inputs[0]); n=g.noise(1.7,6,.6,mp.outputs[0]); cl=g.ramp(n,[(.50,(0,0,0)),(.68,(1,1,1))]); g.set(b.inputs[0],g.mix(g.math('MULTIPLY',cl,.75),src,(1.1,1.08,1.04) if kind=='summer' else (1.25,.98,.72)))

if kind!='summer':
    d=g.n('ShaderNodeVectorMath',operation='DOT_PRODUCT'); t.links.new(tc,d.inputs[0]); d.inputs[1].default_value=V((.16,.98,.115)).normalized(); gl=g.math('POWER',g.math('MAXIMUM',d.outputs['Value'],0.),7.); g2=g.math('POWER',g.math('MAXIMUM',d.outputs['Value'],0.),70.)
    cur=b.inputs[0].links[0].from_socket; g.set(b.inputs[0],g.mix(1.,cur,g.mix(1.,g.mix(gl,(0,0,0),(1.5,.92,.42)),g.mix(g2,(0,0,0),(5.,3.6,2.)),'ADD'),'ADD'))
c=camera((0,0,0),(0,1,0),50,None); c.data.type='PANO'; c.data.panorama_type='EQUIRECTANGULAR'
s.render.image_settings.file_format='OPEN_EXR'; s.render.filepath=f'{WORK}/plate_{kind}.exr'; t=time.time(); bpy.ops.render.render(write_still=True); print('T',kind,time.time()-t)
