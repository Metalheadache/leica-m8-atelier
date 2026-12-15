"""Local M8 JPEG table simulator. Reads DNGs, leaves them intact."""
import argparse
import base64
from html import escape
import io
from pathlib import Path
import tempfile
import webbrowser
import numpy as np
from PIL import Image
import rawpy
import atelier as fw
from atelier import lut

# (name, colour space, saturation, contrast, suggestion)
LOOKS = [
    ('Leica Classic', 1, 2, 2, 'Original colour and contrast. Use as a reference.'),
    ('Portrait 160', 2, 2, 2, 'Portra-inspired colour for faces and daylight.'),
    ('Tungsten 800', 0, 2, 2, 'Vision3 500T and Endura Premier inspired this look for dusk and neon.'),
    ('Tri-X 400', 1, 0, 3, 'Yellow-filter monochrome with a Polymax print curve.'),
]
SPACES = ['Adobe RGB', 'sRGB', 'ECI RGB']


def read_frame(path):
    with rawpy.imread(str(path)) as r:
        cfa = r.raw_image_visible
        h, w = cfa.shape
        fw.require(2600 <= h <= 2650 and 3900 <= w <= 3980 and r.raw_pattern.shape == (2, 2),
                   'Expected an M8 Bayer frame')
        if w == 3976:
            cfa = cfa[2:-2, 2:3966]
        h, w = (n//4*4 for n in cfa.shape)
        channels = dict(R=[], G=[], B=[])
        for y, x in np.ndindex(2, 2):
            k = r.raw_pattern[y, x]
            plane = cfa[y:h:2, x:w:2].astype(np.float32)
            black = r.black_level_per_channel[k]
            plane = (plane - black) / (r.white_level - black)
            channels[chr(r.color_desc[k])].append(plane)
        rgb = np.stack([np.mean(channels[k], 0) for k in 'RGB'], axis=-1)
        wb = np.array(r.camera_whitebalance[:3], float)
        fw.require(np.all(np.isfinite(wb) & (wb > 0)), 'Missing camera WB')
        rgb = np.clip(rgb * (wb / wb[1]), 0, 1)
        rgb = rgb.reshape(h//4, 2, w//4, 2, 3).mean(axis=(1, 3))
        return np.rot90(rgb, {3: 2, 5: 1, 6: -1}.get(r.sizes.flip, 0))


def test_chart():
    # Synthetic post-WB camera RGB patches, from warm to cool, plus a neutral step wedge.
    samples = np.array([[.38,.29,.21], [.22,.15,.11], [.16,.09,.07], [.34,.18,.10],
                        [.42,.12,.09], [.21,.095,.155], [.28,.24,.08], [.10,.15,.08],
                        [.11,.20,.18], [.12,.24,.32], [.07,.10,.24], [.13,.105,.19]])
    values = np.array([0, .003, .008, .02, .05, .10, .18, .3, .45, .65, .85, 1])
    chips = np.stack([samples * .22, samples, samples * 2.1, np.repeat(values[:, None], 3, 1)])
    return chips.repeat(100, 0).repeat(80, 1)


def render(data, rgb, look):
    _, space, sat, contrast, _ = look
    g = fw.gamma(data)
    idx = 10*space + 2*sat
    a, b = (np.array(lut.matrix(data, g, i)) for i in (idx, idx+1))
    linear = np.where((rgb[..., 1] > rgb[..., 2])[..., None], rgb @ b.T, rgb @ a.T)
    curve = np.array(lut.curve(data, g, 5*space+contrast))
    encoded = curve[np.rint(linear.clip(0, 1)*2047).astype(int)] / 255
    if space != 1:
        transform = lut.space_tools(space)[0]
        linear = (encoded ** (563/256 if space == 0 else 1.8)) @ np.linalg.inv(transform).T
        encoded = lut.space_tools(1)[1](linear.clip(0, 1))
    return np.rint(encoded*255).astype('uint8')


def compare(data, rgb, label):
    panels = []
    for i, look in enumerate(LOOKS):
        name, space, sat, contrast, note = look
        buf = io.BytesIO()
        Image.fromarray(render(data, rgb, look)).save(buf, 'PNG')
        src = base64.b64encode(buf.getvalue()).decode('ascii')
        recipe = (f'{SPACES[space]} &nbsp;·&nbsp; Saturation {"Low" if sat==0 else "Standard"}'
                  f' &nbsp;·&nbsp; Contrast {"Medium High" if contrast==3 else "Standard"}')
        panels.append(f'<article><img alt="{name} simulation" src="data:image/png;base64,{src}">'
                      f'<h2><b>0{i}</b>{name}</h2><div>{recipe}</div><p>{note}</p></article>')
    return f'''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>M8 Atelier · Proofs</title>
<style>
body{{background:#191919;color:#faf8f5;margin:4% auto;padding:0 5%;max-width:1550px;font:16px/1.5 system-ui}}
header{{letter-spacing:.18em;font:bold 13px monospace;color:#c6c2bc}}h1{{font:normal clamp(28px,4vw,50px) Georgia;margin:12px 0;overflow-wrap:anywhere}}
main{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px;margin:30px 0}}
img{{width:100%;display:block}} h2{{font-size:21px;margin:12px 0 5px}} b{{font:14px monospace;color:#fc725e;margin-right:12px}}
p{{margin:4px 0;color:#bcb8b2;font-size:14px}}div{{font-size:14px}}footer{{border-top:1px solid #444;padding-top:16px}}
@media(max-width:820px){{main{{grid-template-columns:1fr}}}}
</style><header>M8 &nbsp; / &nbsp; ATELIER &nbsp; + &nbsp; 2.014</header>
<h1>{escape(label)}</h1><p>Simulated JPEG colour and tone from the actual build tables. All four views use the same input.</p>
<main>{''.join(panels)}</main><footer>Use the camera’s colour, saturation and contrast settings shown above.
<p>Press INFO once to choose a film preset. These numbers do not change ISO.
These previews approximate the processor. They omit sharpening, noise reduction, lens shading and JPEG compression.</p></footer></html>'''


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('file', type=Path, nargs='?', help='M8 DNG or Atelier RAW. Omit for a synthetic chart.')
    ap.add_argument('--stock', type=Path, default=fw.DEFAULT)
    ap.add_argument('--open', action='store_true', help='Open in the default browser')
    args = ap.parse_args()
    data, _ = fw.build(args.stock.read_bytes(), tungsten=True)
    if args.file:
        rgb, label = read_frame(args.file), args.file.name
    else:
        rgb, label = test_chart(), 'Synthetic colour and grey steps'
    page = compare(data, rgb, label)
    dest = fw.OUTPUT.parent
    dest.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile('w', dir=dest, prefix='proof-', suffix='.html',
                                     encoding='utf8', delete=False) as f:
        f.write(page)
    print(f.name)
    if args.open:
        webbrowser.open(Path(f.name).as_uri())


if __name__ == '__main__':
    main()
