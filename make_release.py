"""Package only the differences between the verified M8 stock and Atelier images."""
import base64
import html
import struct
from pathlib import Path

import atelier
import atelier_ui

ROOT = Path(__file__).resolve().parent


def make_patcher(stock, result):
    atelier.require(atelier.sha(stock) == atelier.STOCK, "Unsupported Leica update")
    atelier.require(atelier.sha(result) == atelier_ui.DIGEST, "Unrecognized Atelier output")
    atelier.require(len(stock) == len(result) < 2**24, "Unexpected image size")
    # Each difference is a three-byte offset and one XOR mask. No stock bytes are copied.
    masks = b"".join(struct.pack(">I", (i << 8) | (a ^ b))
                     for i, (a, b) in enumerate(zip(stock, result)) if a != b)
    files = [ROOT / "LICENSE", *sorted((ROOT / "notices").glob("*.txt")),
             ROOT / "colour/CHANGELOG.txt", ROOT / "colour/SPEKTRAFILM_LICENSE.txt"]
    notices = "M8 Atelier · https://github.com/Metalheadache/leica-m8-atelier\n"
    notices += "Independent project. Leica firmware is excluded from these licences.\n"
    for path in files:
        notices += f"\n{path.relative_to(ROOT).as_posix()}\n{path.read_text(encoding='utf-8')}\n"
    page = (ROOT / "packaging/patcher.template").read_text(encoding="utf-8")
    return (page.replace("__STOCK__", atelier.STOCK).replace("__RESULT__", atelier_ui.DIGEST)
            .replace("__SIZE__", str(len(stock))).replace("__NOTICES__", html.escape(notices))
            .replace("__DELTA__", base64.b64encode(masks).decode("ascii"))).encode("utf-8")


def package():
    firmware = atelier_ui.verify()
    patcher = make_patcher(atelier.DEFAULT.read_bytes(), firmware)
    dest = ROOT / "build/release" / atelier_ui.VERSION
    dest.mkdir(parents=True, exist_ok=True)
    assets = {"M8-2_014.UPD": firmware, "M8-Atelier-2.014.html": patcher}
    assets["SHA256SUMS.txt"] = "".join(
        f"{atelier.sha(data)}  {name}\n" for name, data in assets.items()).encode()
    for name, data in assets.items():
        path = dest / name
        if not path.exists():
            with path.open("xb") as output:
                output.write(data)
        atelier.require(path.read_bytes() == data, f"Existing {name} differs from this build")
        print(atelier.sha(data), path)


if __name__ == "__main__":
    package()
