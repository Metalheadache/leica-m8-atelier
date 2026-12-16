"""Fit native M8 matrices to spektrafilm output. Never train on evaluation photos."""
import argparse
import json
import numpy as np
from scipy.optimize import least_squares
from skimage.color import rgb2lab, deltaE_ciede2000

import atelier as fw
import film
from film import lut, srgb, linear, apply_cube
from sample_film import CREDIT, PIN, STOCKS


def summarize(a, b):
    # Both arrays are display sRGB in [0,1].
    err = deltaE_ciede2000(rgb2lab(a), rgb2lab(b))
    return np.percentile(err,[50,95]).round(3).tolist()


def training(stock, n=4800):
    rng = np.random.default_rng(1483)
    # Vary both hue and exposure. Include low-chroma scenes, and bright colours.
    x = linear(rng.uniform(.05,1,(n,3)))
    x = x * rng.uniform(.15,1,(n,1)) + rng.uniform(0,.16,(n,1))
    x *= 2**rng.uniform(-2, .5, (n,1))
    g = fw.gamma(stock)
    a, b = [np.linalg.inv(lut.matrix(stock,g,i)) for i in (14,15)]
    cam = np.where((x[:,1]>x[:,2])[:,None], x@b.T, x@a.T)
    # More cameras see subdued colours in open shade than pure primaries.
    neutral = 2**rng.uniform(-7,-1,(n//2,1))
    shade = neutral*rng.uniform(.65,1.35,(n//2,3))
    return np.vstack((cam,shade)).clip(0,1)


def anchors(stock, cube, strength):
    # Calibrate each print channel to the stock black, middle grey and white.
    axis = np.linspace(0,1,257)
    ramp = apply_cube(cube, np.repeat(axis[:,None],3,axis=1))
    mid = apply_cube(cube, np.full((1,3),srgb(.18)))[0]
    y = np.interp(.18*2047, np.arange(2048), lut.curve(stock,fw.gamma(stock),7))/255
    points = np.stack([ramp[0],mid,ramp[-1]])
    fw.require(np.all(np.diff(points,axis=0)>0),'Bad print anchors')
    fit = dict(anchors=points.tolist(), output=[0,y,1], strength=strength, axis=axis.tolist())
    fit['tone'] = np.maximum.accumulate(balance(ramp,fit).mean(1)).tolist()
    return fit


def balance(rgb, fit):
    return np.stack([np.interp(rgb[...,i], np.array(fit['anchors'])[:,i],fit['output'])
                     for i in range(3)],axis=-1)


def reference(stock, cam, cube, fit):
    scene = film.scene(stock, cam)
    print_rgb = apply_cube(cube, srgb(scene))
    target = balance(print_rgb,fit)
    native = np.interp(scene, np.arange(2048)/2047, lut.curve(stock,fw.gamma(stock),7))/255
    if fit.get('stock') == 'tungsten':
        # Favour blue in cool, coloured shadows while keeping the M8 neutral axis.
        shade = np.clip(1 - scene.mean(axis=-1)/.22, 0, 1)
        cool = np.maximum(0, scene[...,2]-scene[...,0])
        target[...,2] += .10*shade*np.sqrt(cool)
        target[...,1] += .025*shade*np.sqrt(cool)
        target = target.clip(0,1)
    return native + fit['strength']*(target-native), print_rgb


def fit_one(stock, name, cube):
    space = 0 if name == 'tungsten' else film.SPACES[name]
    fit = anchors(stock, cube, {'portrait':.65, 'night':.60, 'tungsten':.70}[name])
    if name == 'tungsten':
        fit.update(stock=name, negative=STOCKS[name][0], paper=STOCKS[name][1])
    cam = training(stock)
    target = reference(stock, cam, cube, fit)[0]
    # Optimise in Lab. Limit outlier influence, retaining a small prior towards Leica.
    truth = rgb2lab(target)
    a,b = (np.array(lut.matrix(stock, fw.gamma(stock), space*10+i)) for i in (4,5))
    initial = np.concatenate((a[:,0], a[:,2], b[:,2]))
    inv = np.linalg.inv(lut.space_tools(space)[0])
    tone = film.tone(stock,space,fit)/255
    pick = (cam[:,1]>cam[:,2])[:,None]
    def residual(z):
        ma, mb = film.pair(z)
        signal = np.where(pick, cam@mb.T, cam@ma.T)
        enc = np.interp(signal, np.arange(2048)/2047,tone)
        display = (enc**(1.8 if space==2 else 563/256)) @ inv.T
        y = srgb(display.clip(0,1))
        # Penalise undershooting zero even where the display transform clips flat.
        floor = np.minimum(linear(target)*.20,.004)
        shortfall = np.minimum(0,display-floor) / (.01+cam.mean(1,keepdims=True))
        return np.concatenate(((rgb2lab(y)-truth).ravel(), 220*shortfall.ravel(),20*(z-initial)))
    fit_result = least_squares(residual, initial, loss='soft_l1',f_scale=3,ftol=1e-6,max_nfev=100)
    fw.require(fit_result.success,'Matrix fit did not converge')
    fit['params'] = fit_result.x.round(8).tolist()
    return fit


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--tungsten',action='store_true')
    tungsten = ap.parse_args().tungsten
    destination = film.TUNGSTEN_FIT if tungsten else film.FIT
    stock = fw.DEFAULT.read_bytes()
    fw.require(fw.sha(stock)==fw.STOCK, 'Unexpected stock file')
    profiles = dict(source=PIN,credit=CREDIT)
    for name in (['tungsten'] if tungsten else film.SPACES):
        path = fw.sources.LOCAL/f'{name}-print.npz'
        with np.load(path,allow_pickle=False) as d:
            fw.require(str(d['source'])==PIN and str(d['credit'])==CREDIT, 'Unexpected model')
            cube = d['cube'].astype(float)
            fit = fit_one(stock, name, cube)
            file = film.DIR/f'{name}.cube'
            if not file.exists():
                film.write_cube(file,name,cube)
            saved = film.read_cube(file)
            fw.require(np.allclose(saved,cube,atol=1e-7,rtol=0),'Existing LUT differs')
            fit['cube_sha256'] = fw.sha(file.read_bytes())
            fit['interpolation_de00'] = summarize(apply_cube(saved,d['probes']).clip(0,1),d['expected'].clip(0,1))
            print(name,fit['interpolation_de00'],fit['params'],fit['anchors'])
            profiles[name] = fit
    text = json.dumps(profiles,indent=2)+'\n'
    if destination.exists():
        fw.require(destination.read_text()==text,'Existing fit differs. No files replaced.')
    else:
        with destination.open('x') as f:
            f.write(text)


if __name__ == '__main__':
    main()
