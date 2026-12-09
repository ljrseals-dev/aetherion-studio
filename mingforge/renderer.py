"""Procedural Pillow renderer used only for offline pipeline smoke tests and README samples."""
from __future__ import annotations
from PIL import Image, ImageDraw, ImageFilter
import math, random
from .schemas import DesignSpec, PipelineWeights

def _rgb(h):
    h=h.lstrip("#"); return tuple(int(h[i:i+2],16) for i in (0,2,4))

def render(spec: DesignSpec, weights: PipelineWeights, size=(1024,1024)) -> Image.Image:
    weights.validate()
    w,h=size
    colors=[_rgb(c) for c in spec.palette]
    im=Image.new("RGB", size, colors[0]); px=im.load()
    # Smooth atmospheric gradient, deliberately procedural rather than generative AI.
    for y in range(h):
        t=y/max(1,h-1)
        c=tuple(int(colors[0][i]*(1-t)+colors[1][i]*t) for i in range(3))
        for x in range(w): px[x,y]=c
    d=ImageDraw.Draw(im,"RGBA")
    rng=random.Random(spec.seed)
    # distant skyline / mountain bands
    for layer in range(5):
        yy=int(h*(.40+layer*.095))
        col=colors[(layer+1)%len(colors)]
        pts=[(0,h)]
        for x in range(0,w+1,32):
            y=yy+int(math.sin(x/(75+layer*18)+layer)*30)+rng.randint(-12,12)
            pts.append((x,y))
        pts.extend([(w,h)])
        alpha=int(75+layer*24*weights.depth_separation)
        d.polygon(pts, fill=(*col,alpha))
    # focal form: stylized luminous orb / subject silhouette
    cx,cy=int(w*.52),int(h*.47)
    r=int(min(w,h)*(.13+.045*weights.detail))
    d.ellipse((cx-r,cy-r,cx+r,cy+r), fill=(*colors[2],245), outline=(*colors[3],255), width=max(2,int(5*weights.edge_preservation)))
    # foreground framing shapes
    for side in (0,1):
        x0=0 if side==0 else int(w*.78)
        x1=int(w*.17) if side==0 else w
        d.polygon([(x0,h),(x0,int(h*.54)),(x1,int(h*.69)),(x1,h)], fill=(*colors[0],235))
    # light rays and grain
    overlay=Image.new("RGBA",size,(0,0,0,0)); od=ImageDraw.Draw(overlay)
    for k in range(9):
        x=int(w*(.25+k*.055))
        od.polygon([(cx,cy-r),(x-18,0),(x+18,0)], fill=(*colors[3],int(9+22*weights.lighting)))
    im=Image.alpha_composite(im.convert("RGBA"),overlay).convert("RGB")
    if weights.grain:
        p=im.load(); amp=int(weights.grain*30)
        for _ in range(int(w*h*weights.grain*.08)):
            x=rng.randrange(w); y=rng.randrange(h); old=p[x,y]
            n=rng.randint(-amp,amp)
            p[x,y]=tuple(max(0,min(255,c+n)) for c in old)
    if weights.detail < .25: im=im.filter(ImageFilter.GaussianBlur(1.2))
    return im

