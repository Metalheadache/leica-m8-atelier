"""Fit the Collection III slide and two desktop-only reference studies."""
import argparse
from pathlib import Path
import numpy as np
from sample_film import CREDIT, PIN, SPK, lattice

# None indicates a direct positive scan. The other two use print simulation.
PROFILES = {
    'velvia': ('fujifilm_velvia_100', None),
    'ektar': ('kodak_ektar_100', 'kodak_endura_premier'),
    '50d': ('kodak_vision3_50d', 'kodak_2393'),
}


def sample(dest):
    import sys
    import subprocess
    def git(*args):
        return subprocess.check_output(['git','-C',str(SPK),*args],text=True).strip()
    if git('rev-parse','HEAD')!=PIN or git('status','--porcelain'):
        raise ValueError('Use the pinned clean spektrafilm checkout')
    sys.path.insert(0,str(SPK/'src'))
    from spektrafilm import init_params, simulate
    cubes = {}
    for key,(stock,printer) in PROFILES.items():
        p=init_params(stock,printer or 'kodak_endura_premier')
        p.io.input_color_space=p.io.output_color_space='sRGB'
        p.io.input_cctf_decoding=p.io.output_cctf_encoding=True
        p.io.scan_film=printer is None
        p.debug.lut_mode=True
        p.camera.auto_exposure=False
        y=np.asarray(simulate(lattice().astype('float32')[None],p))[0,:,:3]
        assert y.shape==(33**3,3) and np.isfinite(y).all()
        cubes[key]=y.reshape(33,33,33,3)
        print(key, y.min(), y.max(), flush=True)
    np.savez(dest,source=PIN,credit=CREDIT,**cubes)


def grade(key, rgb):
    """Creative print adjustments in display sRGB. Keep the neutral axis fixed."""
    if key == 'velvia':
        # Make the slide bolder than the ungraded scan, especially foliage and blue sky.
        y = (rgb @ np.array([.2126,.7152,.0722]))[...,None]
        rich = y + (rgb-y)*1.32
        return np.interp(rich, [0,.08,.27,.58,.80,.96,1],
                         [0,.063,.217,.58,.844,.971,1])
    return rgb


def develop(key, cube, stock):
    import atelier as fw
    import film
    import fit_film as ff
    from scipy.optimize import least_squares
    from skimage.color import rgb2lab

    space = 1 if key in ('velvia','ektar') else 0
    strength = {'velvia':.95,'ektar':.73,'50d':.92}[key]
    fit = ff.anchors(stock,cube,strength)
    fit.update(source=PIN,credit=CREDIT,stock=PROFILES[key][0],
               print_stock=PROFILES[key][1],space=space,grade=key)
    ramp = np.repeat(np.array(fit['tone'])[:,None],3,axis=1)
    fit['tone'] = grade(key,ramp).mean(axis=1).tolist()
    cam=ff.training(stock)
    signal=film.scene(stock,cam)
    g=fw.gamma(stock)
    grid=np.arange(2048)/2047
    classic=np.interp(signal,grid,fw.lut.curve(stock,g,7))/255
    scan=film.apply_cube(cube,film.srgb(signal))
    target=grade(key,ff.balance(scan,fit))
    goal=rgb2lab((1-strength)*classic+strength*target)
    curve=np.rint(film.tone(stock,space,fit))/255
    a,b=(np.array(fw.lut.matrix(stock,g,10*space+i)) for i in (4,5))
    initial=np.r_[a[:,0],a[:,2],b[:,2]]
    inverse=np.linalg.inv(fw.lut.space_tools(space)[0])
    def residual(z):
        ma,mb=film.pair(z)
        linear=np.where((cam[:,1]>cam[:,2])[:,None],cam@mb.T,cam@ma.T)
        encoded=np.interp(linear,grid,curve)
        disp=encoded if space==1 else film.srgb(((encoded**(563/256))@inverse.T).clip(0,1))
        clip=110*np.minimum(linear,0)/(.01+cam.mean(1,keepdims=True))
        return np.r_[(rgb2lab(disp)-goal).ravel(),clip.ravel(),20*(z-initial)]
    r=least_squares(residual,initial,loss='soft_l1',f_scale=3,ftol=1e-6,max_nfev=80)
    fw.require(r.success,'Colour fit did not converge')
    fit['params']=r.x.round(8).tolist()
    return fit


def fit(path, dest):
    import json
    import atelier as fw
    stock=fw.DEFAULT.read_bytes()
    fw.require(fw.sha(stock)==fw.STOCK,'Unexpected 2.014 stock')
    dest.mkdir(parents=True,exist_ok=True)
    with np.load(path,allow_pickle=False) as data:
        fw.require(str(data['source'])==PIN and str(data['credit'])==CREDIT,'Unrecognized source')
        for key in PROFILES:
            model=develop(key,data[key].astype(float),stock)
            output=dest/(key+'.json')
            text=json.dumps(model,indent=2)+'\n'
            if output.exists():
                fw.require(output.read_text()==text,'Existing fit differs')
            else:
                with output.open('x') as f:
                    f.write(text)
            print(output,flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode',choices=('sample','fit'))
    ap.add_argument('file',type=Path)
    ap.add_argument('--out',type=Path,default=Path('build/stock-fits'))
    args=ap.parse_args()
    if args.mode=='sample':
        sample(args.file)
    else:
        fit(args.file,args.out)
