# Building and checking M8 Atelier

[Back to the camera controls and sample images](../README.md)

## Build the Refined Edition

Use Git, Python 3.11 and Clang with an ARMv5TE target. The Python tools and tests are in [scripts/](../scripts/). The assembly sources and [JPEG scanner](../src/jpeg_scan.c) are in [src/](../src/). Run commands from the repository root. The build uses Python assertions, so leave optimization disabled. The three source dependencies and their commit IDs are listed in [sources.py](../scripts/sources.py). The builder downloads these sources on first use and checks their revisions and working trees on each run.

If you downloaded a source archive, extract it, open its top-level directory and skip the first two commands.

```sh
git clone https://github.com/Metalheadache/leica-m8-atelier.git
cd leica-m8-atelier
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p .local
```

Place your original Leica M8 2.014 update in `.local/m8-2_014.upd`. The builder only reads it. The final stages also need the GNU Blackfin assembler and object copier for the `bfin-elf` target. Install or link them as `.local/bfkit/bin/as-new` and `.local/bfkit/bin/objcopy`. The processor tests use `.local/bfkit/bin/run` as well. The [offline patcher](#reproduce-the-offline-release) supplied with the release can create the same update in a browser without these build tools.

Run these steps in order. The first command builds through Performance Edition 2.

```sh
python scripts/build_edition.py
python scripts/collection.py
python scripts/refined.py
python scripts/awb_hold.py
```

| File | SHA-256 |
|:--|:--|
| Input · `.local/m8-2_014.upd` | `99f5254847a92c68086f37b1a4140c359379801b479df12052136abb73f09ed0` |
| Base · `build/M8-Atelier-2_014-performance.upd` | `fcf6a46cefb37c3614f9150c647e0802035cb619be7f181a29e7aa1120ce06dd` |
| Performance Edition 2 · `build/M8-Atelier-2_014-performance-2.upd` | `4395f65e9f9e822c957471533c17d26d54d4c9ab4561201711a11e469267346c` |
| Collection III · `build/M8-Atelier-2_014-collection-3.upd` | `e8774caa8ed64c39e1d57c44bb19b07372567b86932cc87bfb29a18ad0bdf90e` |
| Refined base · `build/M8-Atelier-2_014-refined.upd` | `00f16dca84b289feba540bc9bd28fc337c8196169e0d6c95d22693e8da32d5f8` |
| **Final with AWB Hold** · `build/M8-Atelier-2_014-refined-hold.upd` | `0a3f750a6de42ec5996d6410c5d5f55b0b51d98bccc83db74dfe09e0b9faf61a` |

The final file is 5,017,486 bytes. Each stage writes a JSON manifest next to its output. Running the same command again verifies existing files. The intermediate colour, Film, WB and Tri-X images are build dependencies. Only the final image combines the features shown in the README. Keep firmware files out of version control.

**v2.014-atelier.3 passed a physical Leica M8 test, including AWB Hold.** A camera that fails to start may require service. See the [upstream recovery notes](https://github.com/gasdevmco/leica-m8-firmware/tree/8e936322b887aa4c4e8eff505f54ee43b5feb1ad#safety-and-recovery).

## Reproduce the offline release

Run `python scripts/make_release.py` after the build. The [packager](../scripts/make_release.py) verifies both firmware hashes and writes three files to `build/release/v2.014-atelier.3/`. It checks existing files and refuses to overwrite different contents.

- `M8-2_014.UPD` is the final image under the filename expected by the camera.
- `M8-Atelier-2.014.html` is the offline patcher and verifier. It stores the differences from stock as offsets and XOR masks, with the [browser code](../packaging/patcher.template) and licence notices. It checks SHA-256 before and after patching and can verify the card copy.
- `SHA256SUMS.txt` covers both downloads. The previous release uses the same filenames, so keep the releases in separate directories.

See [How to flash your Leica M8](../README.md#how-to-flash-your-leica-m8) for preparation, installation and rollback.

## How the looks work

Each Film selection updates three fields in the working profile. Saved user profiles retain their own settings. The original profile labels and ICC colour spaces still apply.

| Film | Colour management | Saturation | Contrast |
|:--|:--|:--|:--|
| Leica Classic | sRGB | Standard | Standard |
| Portrait 160 | ECI RGB | Standard | Standard |
| Velvia 100 | sRGB | High | High |
| Tungsten 800 | Adobe RGB | Standard | Standard |
| Tri-X 400 | sRGB | Low | Medium High |
| Double-X 5222 | ECI RGB | Low | High |

The camera has two 3 × 3 colour matrices per saturation step and one 2,048-entry tone curve per contrast step. [The fitting code](../scripts/fit_film.py) adapts the sampled print models to those constraints. The Portrait target weights the adapted print response at 65% and Leica at 35%. Tungsten uses 70% and 30%. Those weights apply during fitting. The camera uses the fitted matrices and curves directly.

[Collection III](COLLECTION.md) expands the menu to six presets and softens the highlights in Tri-X. [Refined Edition](REFINED.md) moderates Velvia’s red and blue response and adjusts the Double-X mix and shadow curve. Each row sums to unity at Q13 precision. The two matrix variants agree where green equals blue. Classic retains Leica’s standard sRGB tables. Both sRGB Low and ECI RGB Low saturation produce monochrome at any contrast. Changing contrast manually also affects other looks using that colour space and contrast setting.

The [Refined AWB code](../scripts/refined.py) limits each eligible ratio adjustment to approximately 2.34% before normalisation. The choice of Auto WB mode is global. Two bytes in the settings record store the preference when available. Unknown data is preserved. Fixed, measured and Kelvin white balance bypass the adjustment. [AWB Hold](../src/awb_hold.s) stores the current lock in volatile memory.

## Render the comparisons

The sample DNGs are available in the **Sample RAW Images** section of [Photography Blog’s Leica M8.2 review by Kevin Carter](https://www.photographyblog.com/reviews/leica_m82_review). Place `leica_m82_04.dng` and `leica_m82_11.dng` in a directory such as `samples/`. After building, run the following once per output directory.

```sh
python scripts/comparison.py samples
```

[comparison.py](../scripts/comparison.py) reads the verified AWB Hold update. It generates eight native 320 × 240 LCD captures and twelve 980 × 659 sRGB photographs in `build/comparison-refined/`. Use `--out` to select a fresh directory. The photographs use binned Bayer data and recorded white balance. They omit lens corrections, sharpening, noise reduction and JPEG compression.

Median pixel difference from Classic across each frame is expressed in CIEDE2000 units. These values measure differences between looks. The photographs do not establish film accuracy.

| Frame | Portrait 160 | Velvia 100 | Tungsten 800 | Tri-X 400 | Double-X 5222 |
|:--|--:|--:|--:|--:|--:|
| 04 · Giraffe | 5.55 | 9.09 | 8.49 | 10.22 | 10.66 |
| 11 · Blue car | 3.76 | 7.75 | 6.02 | 7.40 | 7.74 |

## Verify the results

Generate synthetic sensor and EXIF fixtures once after the build. The generator refuses to overwrite existing fixtures.

```sh
python scripts/synthetic.py
python -m unittest discover -s scripts
python scripts/verify_hold.py
python scripts/hold_lab.py
python scripts/check_capture.py --hold
```

The baseline suite passed 52 checks. [verify_hold.py](../scripts/verify_hold.py) ran 20 integrated checks on the final build, including 142 LCD states and 3,840 synthetic AWB cases. [hold_lab.py](../scripts/hold_lab.py) ran nine Hold checks, including the Right key, release, changing films, Quick RAW, resetting settings and passing the recorded gains to the BF561 for all six presets.

### LCD and processor checks

The [UI compiler](../scripts/atelier_ui.py) packs [shared drawing instructions](../ui/screens.json) for the native [ARM renderer](../src/atelier_ui.s). The [six-row menu](../src/collection_rows.s) and [Hold control](../src/awb_hold.s) use the original fonts. The Auto WB page changes only the hint line when a reading becomes available or a lock is engaged. The preview uses simulated gain replies and example camera statistics.

The reference run used GNU binutils 2.44 and the GDB 16.3 BF561 simulator with signed 32-bit sign extension in `sim/bfin/bfin-sim.c`. The simulator’s `SIGNEXTEND(v, n)` expression was `((bs32)((bu32)(v) << (32 - (n))) >> (32 - (n)))`. The baseline tests support an absolute `BFIN_TOOLS` directory. The Refined builder and its tests use the fixed paths above.

- [The gain tests](../scripts/verify_refined.py) compare the processor output against the expected fixed-point arithmetic, including the weak-signal fallback. A physical colour accuracy test requires separate reference captures.
- [The capture check](../scripts/check_capture.py) saved a 21,049,052-byte synthetic DNG in 166 blocks with the sensor strip unchanged. Its separate near-grey calculation exercises the [M9 reference model](../scripts/balance.py).
- [The combined ARM tests](../scripts/test_edition.py) compare the startup clear, boundary words and final register state. They also exercise the actual writer with three stream lengths and service intervals of 1, 3, 11 and 44 blocks. The README reports the complete RAW stream at interval 1. The separate writer test in [test_performance.py](../scripts/test_performance.py) uses small writes throughout. The Performance Edition returns to larger writes after the first transfer.

### JPEG measurements

[The encoder comparison](../scripts/edition_jpeg_check.py) uses rawpy with the camera white balance, linear 16-bit output and no automatic brightening. It applies Classic to a centered 3920 × 2624 crop, encodes the same input twice with Pillow 11.3.0 at 4:2:2 sampling, decodes each result and compares its 8-bit luma to the render. PSNR is `10 log10(255² / mean squared error)`. File sizes in the README use decimal MB.

```sh
python scripts/edition_jpeg_check.py samples/leica_m82_04.dng samples/leica_m82_11.dng
```

The same command accepts the night samples from [RAWSAMPLES.CH](https://rawsamples.ch/index.php/en/leica) and [Photography Blog](https://www.photographyblog.com/reviews/leica_m82_review).

| Input | Q97 bytes | Q98 bytes |
|:--|--:|--:|
| leica_m82_04.dng | 5,532,079 | 6,605,488 |
| leica_m82_11.dng | 3,480,276 | 4,384,061 |
| RAW_LEICA_M8.DNG | 3,922,173 | 4,960,237 |
| leica_m82_12.dng | 9,955,480 | 11,407,196 |

The firmware’s Fine setting changes quantization. Sampling, sharpening and the original Huffman tables are preserved. [The ARM test](../scripts/test_edition.py) checks both 64-entry quantization tables at qualities 94, 97 and 98.
