"""Sample spektrafilm print pipelines in an isolated Python 3.13 environment."""
import argparse
from pathlib import Path
import subprocess
import sys
import numpy as np

ROOT = Path(__file__).resolve().parent
SPK = ROOT / '.local/spektrafilm'
PIN = '3bb2c2d2801ff68b92019cf1dbcbb133d60832bc'
STOCKS = {'portrait': ('kodak_portra_160', 'kodak_portra_endura'),
          'night': ('kodak_vision3_500t', 'kodak_2383'),
          'tungsten': ('kodak_vision3_500t', 'kodak_endura_premier')}
CREDIT = ('Derived from spektrafilm by Andrea Volpato | https://github.com/andreavolpato/spektrafilm | '
          'CC BY-SA 4.0 | Sampled and modified by M8 Atelier | '
          'https://github.com/andreavolpato/spektrafilm/blob/main/SPEKTRAFILM_LICENSE.txt')
N = 33


def lattice(n=N):
    # Blue varies slowest, red fastest per .cube convention.
    return np.indices((n,n,n), dtype=float).reshape(3,-1)[::-1].T / (n-1)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--tungsten', action='store_true', help='Sample only 500T on Endura Premier')
    tungsten = ap.parse_args().tungsten
    if not SPK.is_dir():
        subprocess.run(['git','clone','--no-checkout','https://github.com/andreavolpato/spektrafilm.git',str(SPK)],check=True)
        subprocess.run(['git','-C',str(SPK),'checkout','--detach',PIN], check=True)
    def git(*args):
        return subprocess.check_output(['git','-C',str(SPK),*args], text=True).strip()
    if git('rev-parse','HEAD') != PIN or git('status','--porcelain'):
        sys.exit('Unexpected spektrafilm version or edits')
    sys.path.insert(0, str(SPK/'src'))
    from spektrafilm import init_params, simulate
    # Add independent off-grid probes for interpolation checks.
    rand = np.random.default_rng(908).random((2048,3))
    values = np.vstack((lattice(),rand)).astype('float32')
    for name, pair in STOCKS.items():
        if (name == 'tungsten') != tungsten:
            continue
        p = init_params(*pair)
        p.io.input_color_space = p.io.output_color_space = 'sRGB'
        p.io.input_cctf_decoding = p.io.output_cctf_encoding = True
        p.io.scan_film = False
        p.debug.lut_mode = True
        p.camera.auto_exposure = False
        out = np.array(simulate(values[None], p))[0,:,:3]
        if out.shape != values.shape or not np.isfinite(out).all():
            raise ValueError('Bad simulator response')
        print(name, out.min(), out.max(), out[:N**3:N*N+N+1][::4])
        np.savez_compressed(ROOT/'.local'/f'{name}-print.npz', cube=out[:N**3].reshape(N,N,N,3),
                            probes=rand, expected=out[N**3:], source=PIN, credit=CREDIT)


if __name__ == '__main__':
    main()
