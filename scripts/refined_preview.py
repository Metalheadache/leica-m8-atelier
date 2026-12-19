"""Render the same recorded WB through both verified table sets for private review."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image
from collection_preview import simulate
import preview
import refined as r

def limit(data,cam):
    a,b=[np.array(r.lut.matrix(data,r.gamma(data),k))[2] for k in (18,19)]
    blue=np.where(cam[...,1]>cam[...,2],cam@b,cam@a)
    return f'{(blue>=1).mean():.2%}'

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('dng',nargs='+',type=Path)
    args=ap.parse_args()
    before,after=r.cl.verify(),r.verify()
    frames=[]
    r.FOLDER.mkdir(exist_ok=True)
    for path in args.dng:
        cam=preview.read_frame(path)
        blue=[limit(d,cam) for d in (before,after)]
        print(path.name,blue,flush=True)
        images=[]
        for i in (2,5):
            look=r.cl.LOOKS[i]
            images.extend(simulate(d,cam,look) for d in (before,after))
            if (path.stem,i) in [('leica_m82_12',2),('leica_m82_04',5),('leica_m82_11',2)]:
                panels=[preview.render(d,cam,look) for d in (before,after)]
                gap=np.full((len(cam),8,3),24,dtype=np.uint8)
                sheet=np.concatenate((panels[0],gap,panels[1]),axis=1)
                Image.fromarray(sheet).save(r.FOLDER/f'{path.stem}-{i}.png')
        frames.append(dict(name=path.name,blue=blue,images=images))
    template=(r.ROOT/'ui/refined.template').read_text()
    (r.FOLDER/'Compare.html').write_text(template.replace('__FRAMES__',json.dumps(frames).replace('<',r'\u003c')))

if __name__=='__main__':
    main()
