"""Render the Refined Edition README from the verified AWB Hold update."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from skimage.color import deltaE_ciede2000, rgb2lab

import awb_hold
from collection import LOOKS
from hold_lab import Hold
import preview
from screens import PREVIEWS, X, enter, t
from verify_collection import NAMES, setlook

FRAMES = ("04", "11")


def screens(folder):
    """Use the PXA display code and a sample response for the Hold hints."""
    Hold.setUpClass()
    lab = Hold()
    lab.setUp()
    o = lab.o

    def save(name, reference=None):
        settings = o.c.settings()
        frame = o.c.draw()
        if frame.size != (320, 240) or settings != o.c.settings():
            raise ValueError(f"Invalid LCD state for {name}")
        if reference and awb_hold.sha(frame.tobytes()) != reference:
            raise ValueError(f"LCD pixel mismatch for {name}")
        with (folder / f"{name}.png").open("xb") as fp:
            frame.save(fp, format="PNG")

    layout = awb_hold.refined.cl.ui.geometry()
    for name in ("quick-raw", "exposure", "iso", "stats"):
        key = PREVIEWS[name]
        enter(o, key)
        save(name, layout[key]["rgb_sha256"])

    setlook(o, 1)
    o.double()
    o.c.call(X.TIMER, t.A, 0)
    o.c.open()
    o.c.key("d")
    save("film")
    o.c.key("m")

    lab.setUp()
    o = lab.o
    lab.open()
    save("awb", layout["wb-1-1"]["rgb_sha256"])
    o.c.key("m")
    lab.reply()
    lab.open()
    save("hold-ready")
    o.c.key("r")
    save("hold-active")
    return o.image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory containing leica_m82_04.dng and leica_m82_11.dng")
    parser.add_argument("--out", type=Path, default=Path("build/comparison-refined"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    data = screens(args.out)
    print("Firmware", awb_hold.sha(data))
    for number in FRAMES:
        frame = preview.read_frame(args.folder / f"leica_m82_{number}.dng")
        if frame.shape != (659, 980, 3):
            raise ValueError("Unexpected sample dimensions")
        reference = rgb2lab(preview.render(data, frame, LOOKS[0]))
        for name, look in zip(NAMES, LOOKS, strict=True):
            result = preview.render(data, frame, look)
            delta = deltaE_ciede2000(reference, rgb2lab(result))
            print(f"{number}  {look[0]:14}  median ΔE00 vs Classic {np.median(delta):.2f}")
            with (args.out / f"{number}-{name}.png").open("xb") as fp:
                Image.fromarray(result).save(fp, format="PNG", optimize=True)


if __name__ == "__main__":
    main()
