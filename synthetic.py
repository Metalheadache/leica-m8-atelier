"""Make deterministic synthetic shots for the pinned M8 save emulator, never camera data."""
from pathlib import Path
import sys
import struct
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent / '.local/leica-m8-firmware'
sys.path.insert(0, str(ROOT / 'tools'))
import m8_wrapdng as wd


def exif():
    # Reuse the upstream EXIF directory layout at TIFF offset 8 in a synthetic JPG.
    old = wd.BASE
    try:
        wd.BASE = 8
        template, slots = wd.build_template(maker=True)
    finally:
        wd.BASE = old
    maker = wd.read_maker(template, slots['MakerNote'][0])
    for i, gain in enumerate((29230, 16384, 23110)):
        maker[0x322 + i] = (wd.RATIONAL, struct.pack('<II', 16384, gain))
    maker[0x303] = (wd.LONG, struct.pack('<I', 1234567))
    buf = bytearray(wd.fill_maker(template, slots, maker))
    for name, value in dict(ISO=160, ExposureProgram=3, DateTime='2026:12:15 16:50:00',
                            ExposureTime=[(1, 250)], FocalLength=[(35000, 1000)]).items():
        pos, n, typ = slots[name]
        buf[pos:pos+n] = wd.pack_value(typ, value)
    # JPG EXIF has WB in the MakerNote, no separate DNG AsShotNeutral.
    for i in range(struct.unpack_from('<H', buf)[0]):
        off = 2 + 12*i
        if struct.unpack_from('<H', buf, off)[0] == 50728:
            struct.pack_into('<H', buf, off, 65000)
    return b'Exif\0\0II*\0\x08\0\0\0' + buf


def main():
    dest = ROOT / 'sampleraws'
    dest.mkdir(exist_ok=True)
    header = [65535, 12, 54, 7] + [0]*6 + [87, 10, 0, 0, 136, 15, 1]
    for i in (1, 2):
        with (dest / f'L103190{i}.RAW').open('xb') as f:
            f.write(struct.pack('<17H', *header).ljust(wd.HDR, b'\0'))
            np.random.default_rng(i).integers(0, 16384, (wd.H+1, wd.W), dtype='<u2').tofile(f)
    with (dest / 'L1031902.JPG').open('xb') as f:
        Image.new('RGB', (320, 240), (102, 120, 154)).save(f, 'JPEG', exif=exif())


if __name__ == '__main__':
    main()
