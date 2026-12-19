"""Package the verified Refined Edition with AWB Hold and its offline patcher."""
import base64
import html
import struct
from sources import ROOT

import atelier
import awb_hold

VERSION = "v2.014-atelier.3"
NOTICES = (
    "LICENSE", "notices/LeicaM8-mod.txt", "notices/leica-m8-firmware.txt",
    "notices/leica-m9.txt", "notices/spectral_film_lut.txt",
    "colour/SPEKTRAFILM_LICENSE.txt",
)


def make_patcher(stock, result):
    atelier.require(atelier.sha(stock) == atelier.STOCK, "Unsupported Leica update")
    atelier.require(atelier.sha(result) == awb_hold.DIGEST, "Expected Refined Edition with AWB Hold")
    atelier.require(len(stock) == len(result) < 2**24, "Unexpected image size")
    # Each difference is a three-byte offset and one XOR mask. No stock bytes are copied.
    masks = b"".join(struct.pack(">I", (i << 8) | (a ^ b))
                     for i, (a, b) in enumerate(zip(stock, result)) if a != b)
    notices = "M8 Atelier · https://github.com/Metalheadache/leica-m8-atelier\n"
    notices += "Independent project. Leica firmware is excluded from these licences.\n"
    for name in NOTICES:
        notices += f"\n{name}\n{(ROOT / name).read_text(encoding='utf-8')}\n"
    page = (ROOT / "packaging/patcher.template").read_text(encoding="utf-8")
    return (page.replace("__STOCK__", atelier.STOCK).replace("__RESULT__", awb_hold.DIGEST)
            .replace("__VERSION__", VERSION)
            .replace("__SIZE__", str(len(stock))).replace("__NOTICES__", html.escape(notices))
            .replace("__DELTA__", base64.b64encode(masks).decode("ascii"))).encode("utf-8")


def package():
    firmware = awb_hold.OUT.read_bytes()
    atelier.require(firmware == awb_hold.verify(), "Saved firmware differs from verified build")
    patcher = make_patcher(atelier.DEFAULT.read_bytes(), firmware)
    dest = ROOT / "build/release" / VERSION
    dest.mkdir(parents=True, exist_ok=True)
    assets = {"M8-2_014.UPD": firmware, "M8-Atelier-2.014.html": patcher}
    assets["SHA256SUMS.txt"] = "".join(
        f"{atelier.sha(data)}  {name}\n" for name, data in assets.items()).encode()
    atelier.require(all(p.name in assets and p.is_file() and not p.is_symlink()
                        for p in dest.iterdir()), "Unexpected file in release directory")
    for name, data in assets.items():
        path = dest / name
        if not path.exists():
            with path.open("xb") as output:
                output.write(data)
        atelier.require(path.read_bytes() == data, f"Existing {name} differs from this build")
        print(atelier.sha(data), path)


if __name__ == "__main__":
    package()
