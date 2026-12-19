"""Build a portable, offline JPEG table comparison from M8 DNG inputs."""
import argparse
import base64
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

import collection
import preview
import atelier as fw
import film
from sources import ROOT


def reference_tables(path, slot):
    """Simulate an alternate profile in memory. Never write a firmware file."""
    stock=fw.DEFAULT.read_bytes()
    fw.require(fw.sha(stock)==fw.STOCK,'Unexpected reference image')
    look=collection.LOOKS[slot]
    _,space,sat,contrast,_=look
    fit=json.loads(path.read_text())
    fw.require(fit['source']==film.PIN and fit['credit']==film.CREDIT and
               fit.get('space',1)==space,'Unexpected study profile')
    g=fw.gamma(stock)
    image=bytearray(stock)
    tone=np.rint(film.tone(stock,space,fit))
    tone=np.where(np.array(fw.lut.curve(stock,g,7))==0,0,np.clip(tone,1,254))
    tone[-1]=255
    off=g+fw.lut.CURVE_OFF+2048*(5*space+contrast)
    image[off:off+2048]=tone.astype('uint8').tobytes()
    for i,m in enumerate(film.pair(fit['params'])):
        off=g+fw.lut.MAT_OFF+18*(10*space+2*sat+i)
        image[off:off+18]=fw.encode(m)
    return bytes(image),look



def simulate(image, frame, look):
    pixels=preview.render(image,frame,look)
    if look[0] in ('Tri-X 400','Double-X 5222'):
        # Equal ECI codes can differ by one display code after Bradford conversion.
        assert np.ptp(pixels,axis=2).max() <= (1 if look[1]==2 else 0)
    buf=io.BytesIO()
    Image.fromarray(pixels).save(buf,'PNG')
    return 'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode('ascii')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('dng',nargs='+',type=Path)
    ap.add_argument('--out',type=Path,default=collection.FOLDER/'Collection.html')
    args=ap.parse_args()
    firmware=collection.verify()
    released=collection.ui.OUTPUT.read_bytes()
    references=[
        ('Tri-X · previous',released,collection.LOOKS[4]),
        ('Chrome 64',*reference_tables(film.DIR/'chrome64.json',2)),
        ('Ektar 100',*reference_tables(film.DIR/'studies/ektar.json',2)),
        ('Cinema 50D',*reference_tables(film.DIR/'studies/50d.json',3)),
    ]
    data=[]
    for path in args.dng:
        print(path.name,flush=True)
        frame=preview.read_frame(path)
        images=[simulate(firmware,frame,k) for k in collection.LOOKS]
        images.extend(simulate(image,frame,look) for _,image,look in references)
        data.append(dict(name=path.name,images=images))
    looks=[(name,description) for name,_,_,_,description in collection.LOOKS]
    looks.extend((name,'Study only') for name,_,_ in references)
    template=(ROOT/'ui/collection.template').read_text()
    payload=json.dumps(dict(looks=looks,frames=data,digest=collection.DIGEST)).replace('<',r'\u003c')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as file:
        file.write(template.replace('__COLLECTION__',payload))
    print(args.out)


if __name__=='__main__':
    main()
