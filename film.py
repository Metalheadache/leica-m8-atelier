"""Colour transforms for the M8. The desktop LUT and camera paths are separate."""
from pathlib import Path
import json
import numpy as np
from sample_film import CREDIT, PIN, STOCKS
from atelier import lut, require, encode, gamma, sha

DIR = Path(__file__).resolve().parent / 'colour'
SPACES = {'portrait': 2, 'night': 0}
FIT = DIR/'fits.json'
TUNGSTEN_FIT = DIR/'tungsten.json'


def srgb(x):
    return np.where(x <= .0031308, 12.92*x, 1.055 * np.maximum(x, 0)**(1/2.4) - .055)


def linear(x):
    return np.where(x <= .04045, x / 12.92, ((x+.055)/1.055)**2.4)


def scene(stock, cam):
    """Approximate scene-linear sRGB using the M8's standard colour matrices before tone."""
    g = gamma(stock)
    a, b = [np.array(lut.matrix(stock, g, i)) for i in (14,15)]
    return np.where((cam[...,1] > cam[...,2])[...,None], cam@b.T, cam@a.T).clip(0,1)


def write_cube(file, name, cube):
    text = (f'# {CREDIT}\n# Revision {PIN}\n# Scene RGB encoded with sRGB transfer -> display sRGB\n'
            f'TITLE "M8 Atelier / {" + ".join(STOCKS[name])}"\nLUT_3D_SIZE {len(cube)}\n'
            'DOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n')
    with file.open('x') as f:
        f.write(text)
        np.savetxt(f, cube.reshape(-1,3), fmt='%.8f')


def read_cube(path):
    """Strict 3D .cube reader, unit domain, red fastest, no 1D shaper."""
    require(path.stat().st_size <= 32*1024**2, 'Cube too large')
    n, rows = None, []
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        tokens = line.partition('#')[0].split()
        if not tokens or tokens[0] == 'TITLE':
            continue
        key, vals = tokens[0], tokens[1:]
        if key == 'LUT_3D_SIZE':
            require(n is None and len(vals)==1 and 2<=int(vals[0])<=65, 'Expected 2–65 nodes per axis')
            n = int(vals[0])
        elif key in ('DOMAIN_MIN','DOMAIN_MAX'):
            require(list(map(float,vals)) == [float(key=='DOMAIN_MAX')]*3, 'Expected unit input domain')
        else:
            require(n and len(tokens)==3 and len(rows)<n**3, 'Expected a 3D RGB LUT')
            rows.append(tuple(map(float,tokens)))
    require(n and len(rows)==n**3 and np.isfinite(rows).all(), 'Missing or invalid LUT entries')
    return np.array(rows).reshape(n,n,n,3)


def apply_cube(cube, rgb):
    from scipy.ndimage import map_coordinates
    pos = rgb.reshape(-1,3).T[::-1].clip(0,1) * (len(cube)-1)
    return np.stack([map_coordinates(cube[...,i], pos, order=1, mode='nearest')
                     for i in range(3)], axis=1).reshape(rgb.shape)


def pair(params):
    # Shared red column plus a distinct blue column on each side of G=B.
    red, a, b = np.array(params).reshape(3,3)
    return [np.column_stack([red, 1-red-blue, blue]) for blue in (a,b)]


def tone(stock, space, fit, c=2):
    """Reapply the original contrast steps to the adapted film tone in each gamut."""
    g = gamma(stock)
    base = np.array(lut.curve(stock,g,5*space+2), float)
    old = np.array(lut.curve(stock,g,5*space+c), float)
    x = np.arange(2048)/2047
    target = np.interp(srgb(x), fit['axis'], fit['tone'])
    film = 255 * lut.space_tools(space)[1](linear(target))
    # Keep the existing contrast response, including the white clip point.
    # Ease out of the paper toe in the deepest shadows to reduce display clipping.
    weight = .6 + .4*np.minimum(x/.035, 1)
    blended = base + weight * fit['strength'] * (film-base)
    if c != 2:
        eps = np.arange(2048)*1e-7
        blended = np.interp(blended+eps, base+eps, old)
    blended[old<255] = np.minimum(blended[old<255], 254)
    return np.maximum.accumulate(blended).clip(0,255)


def patches(stock, fits):
    """Only the two colour slots change. Silver and reference are left intact."""
    g = gamma(stock)
    out = {}
    for name, space in SPACES.items():
        fit = fits[name]
        matrices = pair(fit['params'])
        idx = space*10
        for sat in range(5):
            # Transfer Leica's saturation steps in the native gamut.
            mats = []
            for v in (0,1):
                orig = np.array(lut.matrix(stock, g, idx+2*sat+v))
                std = np.array(lut.matrix(stock, g, idx+4+v))
                mats.append(matrices[v] @ np.linalg.solve(std,orig))
            common = (mats[0][:,0] + mats[1][:,0])/2
            for v, m in enumerate(mats):
                m[:,0] = common
                out[g+lut.MAT_OFF+18*(idx+2*sat+v)] = encode(m)
        for c in range(5):
            out[g+lut.CURVE_OFF+2048*(space*5+c)] = np.rint(tone(stock,space,fit,c)).astype('uint8').tobytes()
    return out


def load_fits(path=FIT):
    raw = path.read_bytes()
    data = json.loads(raw)
    require(data['source']==PIN and data['credit']==CREDIT, 'Wrong profile source or credits')
    return data, sha(raw)


def mono_print(name):
    """One-dimensional negative and print density approximation for a neutral wedge."""
    data = json.loads((DIR/'mono.json').read_text())
    def curve(key):
        return np.array(sorted((float(x),y) for x,y in data[key].items())).T
    neg_x, neg_y = curve(name)
    paper_x, paper_y = curve('paper')
    iso = {'tri':400,'double':250}[name]
    x = np.arange(2048)/2047
    # Place 18% grey ten times above the nominal speed point for this comparison.
    mid = np.log10(8/iso)
    density = np.interp(mid+np.log10(x.clip(1e-6)/.18),neg_x,neg_y)
    # Set print exposure to place the midtone near Leica's output grey.
    enlarger = np.interp(mid,neg_x,neg_y) + np.interp(.55,paper_y,paper_x)
    reflectance = 10**-np.interp(enlarger-density,paper_x,paper_y)
    base = (reflectance-reflectance[0])/(reflectance[-1]-reflectance[0])
    gray = np.interp(.18,x,base)
    return 255*srgb(np.interp(base,[0,gray,1],[0,linear(150/255),1]))


def mono_patches(stock):
    g = gamma(stock)
    # Blend the published spectral mix with Leica luminance after a yellow-filter
    # interpretation. Pure blue weighting makes unfiltered CCD shadows noisy.
    with np.load(TRI,allow_pickle=False) as source:
        trix = source['M_white'].mean(0) * [1.,1.,.30]
    mix = .5*trix/trix.sum() + .5*np.array([.2126,.7152,.0722])
    changes = {}
    for i in (10,11):
        gray = mix @ np.array(lut.matrix(stock,g,i))
        changes[g+lut.MAT_OFF+18*i] = encode(np.tile(gray, (3,1)))
    # sRGB Medium High is shared across saturations. Preserve the existing
    # first nonzero step and never cause earlier white clipping.
    leica = np.array(lut.curve(stock,g,8))
    curve = np.rint(.5*mono_print('tri')+.5*leica)
    curve = np.where(leica>0,np.maximum(curve,1),0)
    curve[leica<255] = np.minimum(curve[leica<255],254)
    changes[g+lut.CURVE_OFF+8*2048] = curve.astype('uint8').tobytes()
    return changes


TRI = DIR.parent/'.local/LeicaM8-mod/research/fits/fit_SFL_Tri-X_400_Polymax.npz'
