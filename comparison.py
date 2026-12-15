"""Render matched detail samples with the final firmware's JPEG tables."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from skimage.color import deltaE_ciede2000, rgb2lab

import edition
import preview

# Positions on the 980 x 659 binned frames from the Photography Blog M8.2 review.
DETAILS = [
    ("04", slice(137, 377), slice(266, 650)),
    ("11", slice(192, 432), slice(302, 686)),
]
NAMES = ("classic", "portrait", "tungsten", "trix")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory containing leica_m82_04.dng and leica_m82_11.dng")
    parser.add_argument("--out", type=Path, default=Path("build/comparison"))
    args = parser.parse_args()
    data = edition.verify()
    args.out.mkdir(parents=True, exist_ok=True)
    for number, rows, cols in DETAILS:
        frame = preview.read_frame(args.folder / f"leica_m82_{number}.dng")
        if frame.shape != (659, 980, 3):
            raise ValueError("Unexpected sample dimensions")
        crop = frame[rows, cols]
        classic = preview.render(data, crop, preview.LOOKS[0])
        for name, look in zip(NAMES, preview.LOOKS, strict=True):
            result = preview.render(data, crop, look)
            delta = deltaE_ciede2000(rgb2lab(classic), rgb2lab(result))
            print(f"{number}  {look[0]:14}  median ΔE00 vs Classic {np.median(delta):.2f}")
            with (args.out / f"{number}-{name}.png").open("xb") as fp:
                Image.fromarray(result).save(fp, format="PNG", optimize=True)


if __name__ == "__main__":
    main()
