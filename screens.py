"""Capture three INFO pages and the Quick RAW prompt from the ARM emulator."""
from pathlib import Path
from test_edition import Edition


def main():
    Edition.setUpClass()
    emu = Edition()
    emu.setUp()
    camera = emu.c
    dest = Path("build/screens")
    dest.mkdir(parents=True, exist_ok=True)

    def snap(name):
        with (dest / f"{name}.png").open("xb") as fp:
            camera.draw().save(fp, format="PNG")

    emu.double()
    snap("quick-raw")
    camera.key("s")
    camera.open()
    camera.key("d")
    snap("film")
    camera.key("i")
    camera.key("d")
    snap("awb")
    camera.key("i")
    snap("stats")


if __name__ == "__main__":
    main()
