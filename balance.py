"""Preview or save an optional white balance refinement for Atelier 14-bit shots."""
import argparse
from pathlib import Path
import struct
import numpy as np

from atelier import require
import m8_wrapdng as wd
import m8_dngpatch as capture
import awbpatch  # LiJianle's two-pass integer model, no M9 machine code


def inspect(raw):
    require(len(raw) == wd.RAW_SIZE and raw[:8] == struct.pack('<4sI', b'II*\0', wd.BASE),
            'Expected an original Atelier .RAW (14-bit DNG)')
    template, slots = capture.serial_template()
    buf = bytearray(raw[wd.BASE:wd.BASE+len(template)])
    for offset, size, _ in slots.values():
        buf[offset:offset+size] = template[offset:offset+size]
    require(bytes(buf) == template, 'Unrecognized DNG layout')
    offset = wd.BASE + slots['AsShotNeutral'][0]
    ratio = np.array(struct.unpack_from('<6I', raw, offset)).reshape(3, 2)
    require(np.all(ratio[:, 0] == 16384) and ratio[1, 1] == 16384 and
            np.all((ratio[:, 1] >= 8192) & (ratio[:, 1] <= 65535)), 'Unexpected WB gains')
    maker = wd.tiff_maker(raw)
    require(b''.join(maker[i][1] for i in (0x322, 0x323, 0x324)) == raw[offset:offset+24],
            'Fallback, modified or unverified camera WB')
    def value(name):
        return struct.unpack_from('<H', raw, wd.BASE + slots[name][0])[0]
    black, iso = value('BlackLevel'), value('ISO')
    require(black == wd.black_for_iso(iso) and 0 < iso <= 2500, 'Unexpected ISO or black level')
    return offset, tuple(map(int, ratio[:, 1])), black


def metering_grid(raw, black):
    # 30 x 20 cells from the central 3960 x 2640 samples, ignoring row padding.
    cfa = np.frombuffer(raw, '<u2', count=wd.W*wd.H, offset=wd.HDR).reshape(wd.H, wd.W)
    cfa = cfa[2:2642, 4:3964].reshape(20, 132, 30, 132)
    def channel(y, x):
        return cfa[:, y::2, :, x::2].mean(axis=(1, 3))
    rgb = np.stack([channel(0, 0), .5*(channel(0, 1) + channel(1, 0)), channel(1, 1)], -1)
    grid = np.rint(rgb - black).astype(int)
    # Exclude cells with substantial clipping, and values too close to the pedestal.
    grid[((cfa >= 16380).mean(axis=(1, 3)) > .01) | (grid.min(axis=2) <= max(100, black))] = 0
    return grid.reshape(-1, 3)


def refine(gains, grid):
    # Stricter support than M9. A nearly uniform wall is weak evidence of neutral light.
    valid = grid[(grid.min(axis=1) > 100) & (grid.max(axis=1) <= 13499)]
    if len(valid) < 36:
        return gains
    balanced = valid * np.array(gains) / 16384
    neutral = balanced[np.max(abs(balanced / balanced[:, 1:2] - 1), axis=1) <= .20]
    if len(neutral) < 36 or np.percentile(neutral[:, 1], 90) < 1.5 * np.percentile(neutral[:, 1], 10):
        return gains
    # M8-specific rejection already applied above. Use the lowest M9 threshold here.
    candidate = np.array(awbpatch.model(gains, 0, grid.tolist()), dtype=float)
    relative = candidate / candidate[1] * 16384 / np.array(gains)
    # Retain atmosphere. Limit each channel to a 5% change relative to green.
    change = np.clip(.5 * (relative - 1), -.05, .05)
    return tuple(map(int, np.clip(np.rint(gains * (1 + change)), 8192, 65535)))


def adjust(raw):
    pos, gains, black = inspect(raw)
    new = refine(gains, metering_grid(raw, black))
    wb = struct.pack('<6I', 16384, new[0], 16384, new[1], 16384, new[2])
    return raw[:pos] + wb + raw[pos+24:], gains, new


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('shot', type=Path)
    ap.add_argument('--out', type=Path, help='New .DNG copy. Omit for dry run.')
    ap.add_argument('--auto', action='store_true', help='I shot this frame on Auto WB.')
    args = ap.parse_args()
    if not args.auto:
        ap.error('Use --auto only for an Auto WB capture. The file does not reliably identify WB mode.')
    require(args.shot.stat().st_size == wd.RAW_SIZE, 'Wrong file size')
    data, gains, corrected = adjust(args.shot.read_bytes())
    print('As shot gains', gains, 'proposed', corrected)
    if gains == corrected:
        print('Kept as shot. No copy needed.')
    elif args.out:
        require(args.out.suffix.lower() == '.dng', 'Output must end in .DNG')
        with args.out.open('xb') as file:
            file.write(data)
        print('Saved', args.out)


if __name__ == '__main__':
    main()
