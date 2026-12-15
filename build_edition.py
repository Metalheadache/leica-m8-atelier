"""Build and verify the complete M8 Atelier Performance Edition from stock 2.014."""
import subprocess
import sys

import sources


def main():
    stock = sources.LOCAL / "m8-2_014.upd"
    if not stock.is_file():
        sys.exit(f"Supply your original Leica M8 2.014 update at {stock}")
    sources.prepare(fetch=True)
    import atelier
    import film_page
    import edition

    def run(script, *args):
        subprocess.run([sys.executable, str(sources.ROOT / script), *args], check=True)

    for script, target, options in [
        ("atelier.py", atelier.TUNGSTEN, ["--tungsten"]),
        ("film_page.py", film_page.OUTPUT, []),
    ]:
        if target.exists():
            options.append("--verify")
        run(script, *options)

    for script in ("awb_build.py", "trix_fix.py", "edition.py"):
        run(script)
    print("Verified Performance Edition:", edition.OUTPUT)
    print("Experimental firmware. No physical camera test.")


if __name__ == "__main__":
    main()
