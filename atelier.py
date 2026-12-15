"""Build and audit the intermediate Leica M8 2.014 colour images."""
import argparse
import hashlib
import json
import struct
from pathlib import Path
import numpy as np

import sources
sources.prepare()
import m8patch
import m8lut as lut

STOCK = '99f5254847a92c68086f37b1a4140c359379801b479df12052136abb73f09ed0'
BASE = 'b84e42a32c0e774918602e1caf1b466329129f0566726c7af16a0627702b51ed'
INTERMEDIATE_STATUS = 'Intermediate build only. Camera verification applies to the final Performance Edition.'
DEFAULT = sources.LOCAL / 'm8-2_014.upd'
OUTPUT = sources.ROOT / 'build' / 'M8-Atelier-2_014-base.upd'
SPECTRAL = OUTPUT.with_name('M8-Atelier-2_014-spectral.upd')
TUNGSTEN = OUTPUT.with_name('M8-Atelier-2_014-tungsten.upd')
# Matrix in linear sRGB. Nudge green towards blue and keep red lights distinct.
NIGHT = np.array([[1.035, -.035, 0.], [.025, .925, .050], [-.040, .135, .905]])
# De-emphasize the green/magenta axis while preserving the neutral line and Y.
# It also affects genuine colours. This is not an IR correction.
TAME = np.eye(3) - .09 * np.outer([.7152, -.2848, .7152], [.5, -1., .5])
MONO = np.array([.23, .73, .04])  # mild yellow-green filter in linear sRGB
FIT = sources.LOCAL / 'LeicaM8-mod/research/fits/fit_SFL_Portra_160_Endura.npz'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def gamma(data):
    g, size = lut.wad(data, lut.wad(data)['LUTS'][0])['GAMMA']
    require((g, size) == (3300, 31760), 'Unexpected GAMMA section')
    return g


def encode(matrix):
    # Anchor each row to precisely 8192, correcting only the green coefficient.
    # Preserve the common red coefficient of the two G/B variants.
    quant = np.rint(matrix * 8192).astype(np.int64)
    quant[:, 1] += 8192 - quant.sum(axis=1)
    require(np.all((quant >= -32768) & (quant <= 32767)), 'Matrix overflow')
    return struct.pack('<9h', *quant.ravel())


def recipes(stock):
    g = gamma(stock)
    with np.load(FIT, allow_pickle=False) as fit:
        portra, _ = lut.build_look(stock, g, fit, space=2)
        portrait = .25 * np.eye(3) + .75 * fit['M_white']
    edits = {}
    for space, effect in [(0, NIGHT), (2, portrait)]:
        transform, _ = lut.space_tools(space)
        effect = transform @ TAME @ effect @ np.linalg.inv(transform)
        for i in range(10*space, 10*space + 10):
            matrix = effect @ np.array(lut.matrix(stock, g, i))
            edits[g + lut.MAT_OFF + 18*i] = encode(matrix)
        for i in range(5*space, 5*space + 5):
            addr = g + lut.CURVE_OFF + i*2048
            original = np.array(lut.curve(stock, g, i), dtype=float)
            if space == 2:
                # Less of the fitted paper toe to retain dark textures.
                film = np.frombuffer(portra[addr], dtype=np.uint8)
                tone = .55 * original + .45 * film
            else:
                # Darker lower midtones, retain the black point, smooth the shoulder.
                tone = np.interp(original, [0, 18, 48, 90, 146, 195, 220, 245, 255],
                                           [0, 18, 44, 85, 146, 196, 217, 240, 255])
            edits[addr] = np.rint(tone).astype(np.uint8).tobytes()
    for i in (10, 11):
        gray = MONO @ np.array(lut.matrix(stock, g, i))
        edits[g + lut.MAT_OFF + 18*i] = encode(np.tile(gray, (3, 1)))
    return edits


def audit(stock, base, out, spectral=False):
    require(sha(stock) == STOCK and sha(base) == BASE, 'Unrecognized input')
    require(len(out) == len(base) == len(stock), 'Size changed')
    g = gamma(stock)
    p, size = lut.wad(stock)['PXA']
    require(stock[:p] == base[:p] and stock[p+size:] == base[p+size:], 'Base changed outside PXA')
    # Independent allowlist. Remove exactly these table ranges and compare the entire file.
    restored = bytearray(out)
    for offset, stride, start, stop in [(0x1d0, 18, 0, 12), (0x1d0, 18, 20, 30),
                                         (0x410, 2048, 0, 5), (0x410, 2048, 10, 15)]:
        a, b = g + offset + stride*start, g + offset + stride*stop
        restored[a:b] = base[a:b]
    if spectral:
        start = g+0x410+8*2048
        restored[start:start+2048] = base[start:start+2048]
    require(bytes(restored) == base, 'Change outside allowed JPEG tables')
    for i in (0, 2, 4, 6, 8, 10, 20, 22, 24, 26, 28):
        a, b = [np.array(lut.matrix(out, g, j)) for j in (i, i+1)]
        for m in (a, b):
            require(np.all(m.sum(axis=1) == 1), f'Neutral drift at matrix {i}')
            if i == 10:
                require(np.all(m[0] == m), 'Colour leakage in mono')
            else:
                require(np.linalg.det(m) > 0, 'Invalid colour matrix')
        require(np.all(a[:, 0] == b[:, 0]), f'G=B seam at matrix {i}')
    for i in (*range(5), *range(10, 15), *([8] if spectral else [])):
        tone = np.array(lut.curve(out, g, i))
        require(tone[0] == 0 and tone[-1] == 255 and np.all(np.diff(tone) >= 0), 'Invalid curve')
        old = np.array(lut.curve(stock, g, i))
        require(np.argmax(tone == 255) >= np.argmax(old == 255), 'Earlier white clip')
        require(abs(int(tone[369]) - int(old[369])) <= 2, 'Middle grey shifted')
    return dict(stock_sha256=STOCK, capture_base_sha256=BASE, candidate_sha256=sha(out),
                bytes=len(out), pxa_sha256=sha(out[p:p+size]), sources=sources.PINS,
                changed_jpeg_bytes=sum(x != y for x, y in zip(base, out)),
                changed_pxa_bytes=sum(x != y for x, y in zip(base, stock)),
                hardware_status=INTERMEDIATE_STATUS)


def build_tungsten(stock):
    """Replace only the Adobe RGB tables in the known Spectral revision."""
    import film
    previous, report = build(stock, spectral=True)
    require(sha(previous) == 'f4e8c8d1ef29c382bfb3b3de0ad19691544961cc534d03969e71c438aecc97bf',
            'Unexpected Spectral base')
    fits, _ = film.load_fits()
    new, digest = film.load_fits(film.TUNGSTEN_FIT)
    profile = new['tungsten']
    require(profile['stock'] == 'tungsten' and profile['strength'] == .70 and
            (profile['negative'],profile['paper']) == film.STOCKS['tungsten'], 'Unexpected recipe')
    fits['night'] = profile
    out = bytearray(previous)
    for addr, patch in film.patches(stock, fits).items():
        out[addr:addr+len(patch)] = patch
    g = gamma(stock)
    restored = bytearray(out)
    for start, size in [(g+0x1d0, 180), (g+0x410, 10240)]:
        restored[start:start+size] = previous[start:start+size]
    require(bytes(restored) == previous, 'Only Adobe RGB can change')
    _, base, _ = m8patch.build(stock, info='info', dial='red')
    report.update(audit(stock,base,out,spectral=True))
    report.update(spectral_sha256=sha(previous), tungsten_fit_sha256=digest,
                  tungsten_cube_sha256=profile['cube_sha256'],
                  changed_from_spectral=sum(x!=y for x,y in zip(previous,out)),
                  adobe='Tungsten 800 / Vision3 500T + Endura Premier', halation='Desktop only')
    return bytes(out), report


def build(stock, spectral=False, *, tungsten=False):
    require(not (spectral and tungsten), 'Choose one firmware revision')
    if tungsten:
        return build_tungsten(stock)
    require(__debug__, 'Run Python without -O for upstream checks')
    require(sha(stock) == STOCK, 'Requires original Leica M8 2.014, SHA-256 mismatch')
    _, base, _ = m8patch.build(stock, info='info', dial='red')
    require(sha(base) == BASE, 'Unexpected capture base')
    out = bytearray(base)
    for addr, patch in recipes(stock).items():
        out[addr:addr+len(patch)] = patch
    if not spectral:
        return bytes(out), audit(stock, base, out)
    import film
    fits, digest = film.load_fits()
    original = bytes(out)
    for addr, patch in (film.patches(stock, fits) | film.mono_patches(stock)).items():
        out[addr:addr+len(patch)] = patch
    g = gamma(stock)
    for a, b in [(0x1d0+216, 0x1d0+360), (0x410+5*2048, 0x410+8*2048),
                 (0x410+9*2048, 0x410+10*2048)]:
        require(original[g+a:g+b] == out[g+a:g+b], 'Unexpected sRGB change')
    report = audit(stock, base, out, spectral=True)
    report.update(spektrafilm=fits['source'], credit=fits['credit'], fits_sha256=digest,
                  original_sha256=sha(original), mono_sha256=sha((film.DIR/"mono.json").read_bytes()))
    return bytes(out), report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stock', type=Path, nargs='?', default=DEFAULT)
    ap.add_argument('--out', type=Path)
    revisions = ap.add_mutually_exclusive_group()
    revisions.add_argument('--tungsten', action='store_true', help='Use Tungsten 800 for Adobe RGB')
    revisions.add_argument('--spectral', action='store_true', help='Use the spektrafilm-derived colour tables')
    ap.add_argument('--verify', action='store_true', help='Compare existing output to a fresh build')
    args = ap.parse_args()
    args.out = args.out or (TUNGSTEN if args.tungsten else SPECTRAL if args.spectral else OUTPUT)
    out, report = build(args.stock.read_bytes(), spectral=args.spectral, tungsten=args.tungsten)
    manifest = args.out.with_suffix('.json')
    if not args.verify:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        require(not manifest.exists(), 'Manifest already exists. Use --verify or choose another --out.')
        with args.out.open('xb') as f:
            f.write(out)
        with manifest.open('x') as f:
            json.dump(report, f, indent=2)
            f.write('\n')
    require(args.out.read_bytes() == out, 'File differs from rebuild')
    require(json.loads(manifest.read_text()) == report, 'Manifest mismatch')
    print(args.out, json.dumps(report, indent=2), sep='\n')


if __name__ == '__main__':
    main()
