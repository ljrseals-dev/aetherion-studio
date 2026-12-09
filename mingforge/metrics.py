"""Image pipeline metrics. These are diagnostics, not a universal perceptual-quality score."""
from __future__ import annotations
import numpy as np
from PIL import Image, ImageFilter

def image_metrics(image: Image.Image) -> dict[str,float]:
    a=np.asarray(image.convert("RGB"),dtype=np.float32)/255.0
    gray=a.mean(axis=2)
    gx=np.diff(gray,axis=1); gy=np.diff(gray,axis=0)
    edge=float((np.abs(gx).mean()+np.abs(gy).mean())/2)
    contrast=float(gray.std())
    saturation=float((a.max(axis=2)-a.min(axis=2)).mean())
    return {"contrast":contrast,"edge_activity":edge,"mean_saturation":saturation}

def compare_images(a: Image.Image,b: Image.Image) -> dict[str,float]:
    x=np.asarray(a.convert("RGB").resize((256,256)),dtype=np.float32)
    y=np.asarray(b.convert("RGB").resize((256,256)),dtype=np.float32)
    mse=float(np.mean((x-y)**2))
    psnr=99.0 if mse==0 else 10.0*np.log10((255.0**2)/mse)
    return {"mse":mse,"psnr_db":float(psnr)}
