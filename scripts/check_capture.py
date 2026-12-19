"""Exercise the final image's ARM save path on a synthetic M8 neutral ramp."""
import argparse
from pathlib import Path
import numpy as np

import atelier as fw
import balance
import m8_savetest as sim
from m8_dngpatch import pxa_of
import m8_wrapdng as wd


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group()
    group.add_argument('--spectral',action='store_true')
    group.add_argument('--tungsten',action='store_true')
    group.add_argument('--film-page',action='store_true')
    group.add_argument('--awb', action='store_true')
    group.add_argument('--trix', action='store_true')
    group.add_argument('--edition', action='store_true')
    group.add_argument('--collection', action='store_true')
    group.add_argument('--refined', action='store_true')
    group.add_argument('--hold', action='store_true')
    args = ap.parse_args()
    if args.hold:
        from awb_hold import verify
        image = verify()
    elif args.refined:
        from refined import verify
        image = verify()
    elif args.collection:
        from collection import verify
        image = verify()
    elif args.edition:
        from atelier_ui import verify
        image = verify()
    elif args.trix:
        from trix_fix import verify
        image = verify()
    elif args.awb:
        from awb_build import verify
        image = verify()
    elif args.film_page:
        from film_page import verify
        image = verify()
    else:
        image = (fw.TUNGSTEN if args.tungsten else fw.SPECTRAL if args.spectral else fw.OUTPUT).read_bytes()
        fw.require(image == fw.build(fw.DEFAULT.read_bytes(), args.spectral, tungsten=args.tungsten)[0], 'Candidate changed')
    seed = Path(sim.ROOT, sim.SAMPLES[0]).read_bytes()
    frame = np.zeros((wd.H, wd.W), dtype='<u2')
    grey = np.linspace(1000, 9000, wd.H//2)[:, None]
    for y, x, factor in [(0, 0, .62), (0, 1, 1), (1, 0, 1), (1, 1, .64)]:
        frame[y::2, x::2] = np.rint(grey * factor + wd.BLACK)
    raw = seed[:wd.HDR] + frame.tobytes() + seed[wd.BASE:]
    save = sim.save(pxa_of(image), raw)
    out = bytes(save.writer.out)
    fw.require(out[wd.HDR:wd.BASE] == raw[wd.HDR:wd.BASE], 'Sensor strip changed')
    fw.require(wd.check(out, raw) == 36, 'Unexpected DNG layout')
    result, old, new = balance.adjust(out)
    pos, _, _ = balance.inspect(out)
    fw.require(result[:pos] == out[:pos] and result[pos+24:] == out[pos+24:], 'Unexpected WB edits')
    def error(gain):
        return np.linalg.norm(np.array(gain) * [.62, 1, .64]/16384 - 1)
    fw.require(error(new) < error(old), 'Failed synthetic neutral test')
    print(f'{len(out)} bytes, {save.blocks} blocks, sensor strip unchanged')
    print(f'WB {old} -> {new}, neutral error {error(old):.4f} -> {error(new):.4f}')
    print('Simulated capture and desktop WB passed.')


if __name__ == '__main__':
    main()
