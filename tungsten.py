"""Full-size M8 rendering with optional highlight halation. Never write to the input."""
import argparse
import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps
import rawpy
from scipy.ndimage import gaussian_filter

import atelier as fw
from film import linear, srgb
import preview

LOOK = ('Tungsten 800', 0, 2, 2, 'Vision3 500T on Endura Premier')
LEVELS = {'off': 0., 'subtle': 1., 'strong': 2.}
ICC = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB'))


def smoothstep(x, low, high):
    v = np.clip((x-low)/(high-low), 0, 1)
    return v*v*(3-2*v)


def halation(rgb, amount=1.):
    """Creative approximation in linear display light. The input/output are 8-bit sRGB."""
    fw.require(rgb.ndim == 3 and rgb.shape[2] == 3 and rgb.dtype == np.uint8,
               'Expected an 8-bit sRGB image')
    fw.require(0 <= amount <= 2, 'Amount must be between zero and two')
    if amount == 0:
        return rgb.copy()
    decode = linear(np.arange(256,dtype=np.float32)/255)
    # Hot white lamps and red neon can emit. Blue LEDs emit less.
    light = .2126*decode[rgb[...,0]] + .7152*decode[rgb[...,1]] + .0722*decode[rgb[...,2]]
    heat = np.maximum(light,.84*decode[rgb[...,0]]+.16*light)
    mask = smoothstep(heat, .68, .985)
    if not np.any(mask):
        return rgb.copy()
    # A large flat bright area should not cast a thick red contour.
    # Scale the two scatter radii with image dimensions, including portrait shots.
    radius = max(.8, max(rgb.shape[:2])*.0026)
    def blur(field, sigma):
        return gaussian_filter(field, sigma, mode='reflect', truncate=3.5)
    isolation = 1 - smoothstep(blur(mask, radius*2.4), .10, .75)
    emit = mask * isolation
    scatter = .70*blur(emit, radius) + .30*blur(emit, radius*3.2)
    # Leave the light source and its white core intact. Add light on the dark side.
    spill = np.maximum(0, scatter-mask) * (1-smoothstep(heat,.25,.88))
    out = rgb.copy()
    for i, gain in enumerate((.090, .012, .0025)):
        plane = decode[rgb[...,i]]
        lifted = plane + amount * gain * spill * (1-plane)
        out[...,i] = np.rint(255*srgb(lifted.clip(0,1))).astype(np.uint8)
    return out


def render_raw(path, firmware):
    """Demosaic in camera RGB and use the compiled Adobe RGB tables for colour."""
    with rawpy.imread(str(path)) as raw:
        height, width = raw.raw_image_visible.shape
        fw.require(2600<=height<=2650 and 3900<=width<=3980 and
                   raw.raw_pattern is not None and raw.raw_pattern.shape==(2,2),
                   'Expected an M8 Bayer frame')
        wb = np.array(raw.camera_whitebalance[:3])
        fw.require(np.isfinite(wb).all() and (wb>0).all(), 'Missing camera WB')
        data = raw.postprocess(output_color=rawpy.ColorSpace.raw, output_bps=16,
                               gamma=(1,1), no_auto_bright=True, adjust_maximum_thr=0,
                               use_camera_wb=True, user_flip=0)
        box = raw.sizes
        if 0<box.crop_width<=width and 0<box.crop_height<=height:
            y, x = box.crop_top_margin, box.crop_left_margin
            data = data[y:y+box.crop_height,x:x+box.crop_width]
        elif width==3976:
            data = data[2:-2,2:3966]
        rotate = {3:2, 5:1, 6:-1}.get(box.flip,0)
    # Develop in strips to cap memory. Scatter is applied to the entire result.
    rgb = np.empty(data.shape,dtype=np.uint8)
    for y in range(0, len(data), 96):
        rgb[y:y+96] = preview.render(firmware, data[y:y+96]/65535, LOOK)
    return np.ascontiguousarray(np.rot90(rgb,rotate))


def read_jpeg(path):
    # Preserve the camera's existing rendering, including its WB and lens corrections.
    with Image.open(path) as src:
        fw.require(src.format=='JPEG' and src.mode=='RGB', 'Expected an RGB JPEG')
        profile = src.info.get('icc_profile')
        pic = ImageOps.exif_transpose(src)
        if profile:
            pic = ImageCms.profileToProfile(pic,ImageCms.ImageCmsProfile(io.BytesIO(profile)),ICC)
        else:
            print('Untagged JPEG. Assuming sRGB.')
        return np.asarray(pic)


def export(path, dest, level):
    fw.require(dest.suffix.lower() in ('.jpg','.jpeg','.png'), 'Use .jpg or .png')
    if dest.exists():
        raise FileExistsError(f'{dest} already exists. Choose a different output.')
    if path.suffix.lower() in ('.jpg','.jpeg'):
        rgb = read_jpeg(path)
    else:
        fw.require(path.suffix.lower() in ('.dng','.raw'), 'Expected an M8 DNG, RAW or JPEG')
        rgb = render_raw(path,fw.build(fw.DEFAULT.read_bytes(), tungsten=True)[0])
    result = Image.fromarray(halation(rgb,LEVELS[level]))
    is_png = dest.suffix.lower()=='.png'
    with dest.open('xb') as f:
        result.save(f,'PNG' if is_png else 'JPEG',icc_profile=ICC.tobytes(),
                    **({} if is_png else dict(quality=97,subsampling=0)))
    return result.size


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('frame',type=Path,help='M8 DNG/RAW for Tungsten colour or existing JPEG for glow only')
    ap.add_argument('--halation',choices=LEVELS,default='subtle')
    ap.add_argument('--out',type=Path)
    a = ap.parse_args()
    kind = 'Glow' if a.frame.suffix.lower() in ('.jpg','.jpeg') else 'Tungsten-800'
    dest = a.out or (fw.OUTPUT.parent/f'{a.frame.stem}-{kind}-{a.halation}.jpg')
    if not a.out:
        dest.parent.mkdir(exist_ok=True)
    w,h = export(a.frame,dest,a.halation)
    print(f'{w} × {h} sRGB copy saved to {dest}')


if __name__=='__main__':
    main()
