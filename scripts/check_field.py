"""Read four consecutive original M8 frames, starting at a selected JPEG."""
import argparse
from io import BytesIO
from pathlib import Path
import re

from PIL import Image, JpegImagePlugin
import rawpy
import tifffile


def reference(q):
    # Both M8 base tables match the standard libjpeg matrices. Match all 128 entries.
    buf = BytesIO()
    Image.new('RGB', (8, 8)).save(buf, 'JPEG', quality=q)
    with Image.open(buf) as image:
        return image.quantization


TABLES = {q: reference(q) for q in (94, 97, 98)}


def jpeg_info(path):
    with Image.open(path) as im:
        if im.format != 'JPEG':
            raise ValueError('Expected a JPEG')
        q = next((q for q, ref in TABLES.items() if im.quantization == ref), None)
        sampling = JpegImagePlugin.get_sampling(im)
        model = im.getexif().get(272, '').strip()
        im.load()
        width, height = im.size
        problems = []
        if q != 98:
            problems.append('expected Q98')
        if sampling != 1:
            problems.append('expected 4:2:2')
        if not (3900 <= width <= 3950 and 2600 <= height <= 2650):
            problems.append('select 10 MP')
        if 'M8' not in model.upper():
            problems.append('check M8 EXIF')
        sample = {0:'4:4:4', 1:'4:2:2', 2:'4:2:0'}.get(sampling, 'unknown sampling')
        return f'{width}×{height} Q{q or "unknown"} {sample}, {path.stat().st_size:,} bytes', problems


def check_raw(path):
    if path.stat().st_size != 21_049_052:
        raise ValueError('unexpected RAW size')
    with tifffile.TiffFile(path) as tf:
        page = tf.pages[0]
        if (page.shape != (2646, 3976) or page.bitspersample != 16
                or page.dataoffsets != (108,) or page.databytecounts != (21_040_992,)
                or 50706 not in page.tags or page.tags[50717].value != 16383
                or 'M8' not in page.tags[272].value.upper()):
            raise ValueError('unexpected Atelier DNG layout')
    with rawpy.imread(str(path)) as raw:
        pixels = raw.raw_image[:, 4:3964]
        if raw.white_level != 16383 or pixels.max() > 16383 or pixels.min() == pixels.max():
            raise ValueError('unexpected sensor values')


def inspect_sequence(first):
    match = re.fullmatch(r'(.+?)([0-9]{4})', first.stem.upper())
    if not match or first.suffix.lower() != '.jpg' or not first.is_file():
        raise ValueError('Select the first original M8 .JPG in the four-shot test.')
    prefix, number = match.groups()
    if int(number) > 9996:
        raise ValueError('Repeat with four consecutive frames in one folder.')
    files = {p.name.upper(): p for p in first.parent.iterdir() if p.is_file()}
    passed = True
    for i, label in enumerate(('Normal', 'Quick RAW', 'Automatic reset', 'Cancelled')):
        stem = f'{prefix}{int(number)+i:04d}'
        jpg, raw = files.get(stem+'.JPG'), files.get(stem+'.RAW')
        issues = []
        detail = 'Missing JPEG'
        if jpg:
            try:
                detail, issues = jpeg_info(jpg)
            except Exception as exc:
                issues.append(f'JPEG decode failed ({exc})')
                detail = 'Unreadable JPEG'
        else:
            issues.append('missing frame')
        if stem+'.DNG' in files:
            issues.append('unexpected .DNG')
        if raw is not None:
            if i != 1:
                issues.append('unexpected .RAW')
            try:
                check_raw(raw)
                detail += ' + decoded 14-bit Atelier RAW'
            except Exception as exc:
                issues.append(f'RAW check failed ({exc})')
        elif i == 1:
            issues.append('missing .RAW')
        print(f'{i+1}. {label}  {stem}  {detail}')
        if issues:
            passed = False
            print('   CHECK — ' + ', '.join(issues))
    print('PASS — All four filesets match the expected sequence.' if passed
          else 'CHECK — Review the flagged files and confirm the shooting sequence.')
    return passed


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('first', type=Path, help='First JPG in the four-shot sequence')
    try:
        ok = inspect_sequence(parser.parse_args().first)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    raise SystemExit(0 if ok else 1)
