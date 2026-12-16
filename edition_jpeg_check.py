"""Offline comparison. Same linear input, 3920 x 2624 crop, Pillow's 4:2:2 codec, no output photos."""
import argparse
from io import BytesIO
from pathlib import Path
import numpy as np
from PIL import Image
import rawpy
import preview
import atelier_ui

def compare(path,data):
    with rawpy.imread(str(path)) as raw:
        rgb=raw.postprocess(output_color=rawpy.ColorSpace.raw,output_bps=16,gamma=(1,1),
                            no_auto_bright=True,adjust_maximum_thr=0,use_camera_wb=True,user_flip=0)
    y,x=(rgb.shape[0]-2624)//2,(rgb.shape[1]-3920)//2
    assert min(y,x)>=0
    rgb=rgb[y:y+2624,x:x+3920]
    # Bound working set by applying the unchanged sRGB tables in strips.
    image=Image.fromarray(np.concatenate([preview.render(data,rows/65535.,preview.LOOKS[0])
                                         for rows in np.array_split(rgb,41)]))
    y=np.asarray(image.convert('L'),dtype=np.float32)
    for q in [97,98]:
        stream=BytesIO()
        image.save(stream,format='JPEG',subsampling=1,quality=q,optimize=False)
        with Image.open(stream) as decoded:
            mse=np.mean((y-np.asarray(decoded.convert('L'),np.float32))**2)
            print(path.name,q,len(stream.getvalue()),round(10*np.log10(255**2/mse),2),'dB luma PSNR')

if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path, help="M8 DNG samples")
    args = parser.parse_args()
    data = atelier_ui.verify()
    for path in args.files:
        compare(path, data)
