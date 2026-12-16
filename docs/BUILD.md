# Building and checking M8 Atelier

[Back to the camera controls and sample images](../README.md)

## Build the Performance Edition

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

Place your original Leica M8 2.014 update in `.local/m8-2_014.upd`. The builder only reads it. Run the following from the project root.

```sh
python scripts/build_edition.py
```

| File | SHA-256 |
|:--|:--|
| Input · `.local/m8-2_014.upd` | `99f5254847a92c68086f37b1a4140c359379801b479df12052136abb73f09ed0` |
| Base · `build/M8-Atelier-2_014-performance.upd` | `fcf6a46cefb37c3614f9150c647e0802035cb619be7f181a29e7aa1120ce06dd` |
| Final · `build/M8-Atelier-2_014-performance-2.upd` | `4395f65e9f9e822c957471533c17d26d54d4c9ab4561201711a11e469267346c` |

The final file is 5,017,486 bytes. Each stage writes a JSON manifest next to its output. Running the same command again verifies existing files. The intermediate colour, Film, WB and Tri-X images are build dependencies. Only the final image combines the features shown in the README. Keep firmware files out of version control.

**v2.014-atelier.2 has been tested on a Leica M8 and works well.** A camera that fails to start may require service. See the [upstream recovery notes](https://github.com/gasdevmco/leica-m8-firmware/tree/8e936322b887aa4c4e8eff505f54ee43b5feb1ad#safety-and-recovery).

## Reproduce the offline release

Run `python scripts/make_release.py` after the build. The [packager](../scripts/make_release.py) verifies both firmware hashes and writes three files to `build/release/v2.014-atelier.2/`. It checks existing files and refuses to overwrite different contents.

- `M8-2_014.UPD` is the final image under the filename expected by the camera.
- `M8-Atelier-2.014.html` is the offline patcher and verifier. It stores the 30,130 differences from stock as offsets and XOR masks, with the [browser code](../packaging/patcher.template) and licence notices. It checks SHA-256 before and after patching and can verify the card copy.
- `SHA256SUMS.txt` covers both downloads. The previous release uses the same filenames, so keep the releases in separate directories.

See [How to flash your Leica M8](../README.md#how-to-flash-your-leica-m8) for preparation, installation and rollback.

## How the looks work

Each Film selection updates three fields in the working profile. Saved user profiles retain their own settings. The original profile labels and ICC colour spaces still apply.

| Film | Colour management | Saturation | Contrast |
|:--|:--|:--|:--|
| Leica Classic | sRGB | Standard | Standard |
| Portrait 160 | ECI RGB | Standard | Standard |
| Tungsten 800 | Adobe RGB | Standard | Standard |
| Tri-X 400 | sRGB | Low | Medium High |

The camera has two 3 × 3 colour matrices per saturation step and one 2,048-entry tone curve per contrast step. [The fitting code](../scripts/fit_film.py) adapts the sampled print models to those constraints. The Portrait target weights the adapted print response at 65% and Leica at 35%. Tungsten uses 70% and 30%. These weights specify fitting targets, not an opacity blend on a finished JPEG. The camera uses the fitted matrices and curves directly.

[The table generator](../scripts/film.py) keeps each matrix row neutral at Q13 precision. The two variants agree where green equals blue. The Adobe RGB and ECI RGB slots carry the new looks across saturation and contrast steps. In sRGB, Low saturation produces monochrome. The Medium High contrast curve combines equal parts Tri-X print response and Leica contrast, so this contrast setting also affects sRGB colour. Classic at Standard retains the original tables.

The Auto WB adjustment is independent of film choice. [Natural and Ambient](../src/awb_gain.s) limit each eligible ratio change to 1/32 before normalization. The preference uses two bytes of inferred padding in the normal settings record. The firmware accepts a blank field or a recognized tag and preserves unknown data by keeping the choice in RAM. Preset, measured and Kelvin white balance bypass the adjustment.

## Render the comparisons

The sample DNGs are available in the **Sample RAW Images** section of [Photography Blog’s Leica M8.2 review by Kevin Carter](https://www.photographyblog.com/reviews/leica_m82_review). Place `leica_m82_04.dng` and `leica_m82_11.dng` in a directory such as `samples/`. After building, run the following once per output directory.

```sh
python scripts/comparison.py samples
python scripts/preview.py samples/leica_m82_04.dng --open
python scripts/preview.py samples/leica_m82_11.dng --open
```

[comparison.py](../scripts/comparison.py) reads the verified final image, bins the Bayer data, applies as-shot white balance and renders the full composition at 980 × 659 for each preset. The PNGs in `build/comparison/` use display sRGB. [preview.py](../scripts/preview.py) renders the full framing from the same colour tables in the Tungsten stage. Each generated HTML page contains the photographs. The preview omits lens corrections, sharpening, noise reduction and JPEG compression.

Median pixel difference from Classic across the two full frames, in CIEDE2000 units, is shown below. A larger value describes a bigger colour change. It does not grade image quality or accuracy against physical film.

| Frame | Portrait 160 | Tungsten 800 | Tri-X 400 |
|:--|--:|--:|--:|
| 04 · Giraffe | 5.55 | 8.49 | 10.22 |
| 11 · Blue car | 3.76 | 6.02 | 7.41 |

## Verify the results

Generate synthetic sensor and EXIF fixtures once after the build. The generator refuses to overwrite existing fixtures.

```sh
python scripts/synthetic.py
python -m unittest discover -s scripts
python scripts/check_capture.py --edition
python scripts/verify_ui.py
python scripts/screens.py --all
```

The full suite passed **52 tests** with the Blackfin tools installed. Without the simulator, the two BF561 table selection tests are skipped.

### Redesigned LCD

The [UI compiler](../scripts/atelier_ui.py) groups [shared drawing instructions](../ui/screens.json) into visibility masks for the six [ARM paint callbacks](../src/atelier_ui.s). It verifies the base image, the target memory ranges and the final digest. Only display code and data change. The 98 RGB hashes come from the design references. The rendering code uses the native fonts and draws the shot count, temperature and lens code from the body data.

[verify_ui.py](../scripts/verify_ui.py) runs the Performance Edition regression checks against the final release image and tests changing body readings, key navigation and dial switching. All 15 checks passed with the Blackfin tools installed. [screens.py](../scripts/screens.py) renders the six README examples by default. With `--all` it checks all 98 states at 320 × 240 against the reference RGB hashes. The output directory is `build/screens/v2.014-atelier.2/`. The statistics screen uses example values.

For the full DSP checks, set `BFIN_TOOLS` to an absolute directory containing GNU Blackfin `as-new`, `objcopy` and `run` for the `bfin-elf` target before running the suite. The reference run used binutils 2.44 and the GDB 16.3 BF561 simulator with signed 32-bit sign extension in `sim/bfin/bfin-sim.c`. The simulator’s `SIGNEXTEND(v, n)` expression was `((bs32)((bu32)(v) << (32 - (n))) >> (32 - (n)))`. The firmware builder uses [the hash-checked gain routine](../colour/awb_gain.hex) and does not require those tools.

```sh
python scripts/check_awb_dsp.py
```

- [The DSP check](../scripts/check_awb_dsp.py) reassembled the gain routine and matched 2,560 cases across 320 synthetic scenes and eight request variants. Natural changed 289 of 320 eligible test requests and Ambient changed 309. These are checks of the gain formula.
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
