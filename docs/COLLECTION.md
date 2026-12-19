# M8 Atelier Collection III

**Intermediate build for the Leica M8 2.014.** This page documents the six-preset stage before the final changes to Velvia, Double-X and white balance. See [Refined Edition with AWB Hold](REFINED.md) for the camera-tested release.

## Shooting with the collection

Use a JPEG-capable mode. Press INFO, turn the dial or use the arrows, and press SET. The small square marks the current recipe. MENU cancels. Another INFO press leads to Auto WB and the next opens statistics. Leica Classic restores the original standard sRGB colour settings. ISO and white balance stay under separate control. The film choice affects JPEG rendering and leaves the RAW sensor samples untouched.

| Selection | Intended use | JPEG space | Saturation | Contrast |
|---|---|---|---|---|
| Leica Classic | Reference | sRGB | Standard | Standard |
| Portrait 160 | Daylight portraits | ECI RGB | Standard | Standard |
| Velvia 100 | Daylight travel | sRGB | High | High |
| Tungsten 800 | Night and mixed light | Adobe RGB | Standard | Standard |
| Tri-X 400 | Everyday monochrome | sRGB | Low | Medium High |
| Double-X 5222 | Stronger monochrome | ECI RGB | Low | High |

**Manual settings share the same tables.** Each space and saturation combination picks a matrix pair, while space and contrast choose a curve independently. For example, ECI RGB with Low saturation stays monochrome at every contrast. Adobe RGB Low saturation and Low contrast now use the Performance Edition tables. A previously saved Adobe RGB Low/Low combination appears as Custom. The six retained recipes keep their original settings and JPEG rendering. Pick a complete recipe again to restore its intended rendering. Keep the JPEG's embedded colour profile when editing.

## What changed

- **Tri-X 400** retains the yellow-filter conversion and the first 615 tone entries. The new shoulder lowers bright values by up to five output codes and first reaches pure white at input 2047, previously 1947. Sensor clipping still loses detail.
- **Double-X 5222** uses [Kodak 5222](https://www.kodak.com/content/products-brochures/Film/DOUBLEX-Technical-Data-EN.pdf) and [2302 print film](https://www.kodak.com/en/motion/product/post/print-films/black-and-white-2302-3302/). Curves 9 and 7 come from [Jan Lohse's digitizations](https://github.com/JanLohse/spectral_film_lut/tree/e6e94c40baa3ad905c236e84e0a2ec1917c03af3/src/spectral_film_lut/data) under [MIT](../notices/spectral_film_lut.txt). This interpretation uses a nominal 250 speed point, 0.68 print density at middle grey, 76% print and 24% Leica tone, and a 23/59/18 RGB mix. All three output rows are identical. Converting equal ECI values to display sRGB in the simulator can cause a one-code rounding difference.
- **Velvia 100** replaces Chrome 64. The [Velvia profile](https://github.com/andreavolpato/spektrafilm/blob/3bb2c2d2801ff68b92019cf1dbcbb133d60832bc/src/spektrafilm/data/profiles/fujifilm_velvia_100.json) is a direct positive scan. The creative target expands differences from display luma by a factor of 1.32 and applies a stronger S curve. A 95% target weight gives deeper shadows and stronger reds and blues while keeping middle grey level with Portrait. This is a design choice. The final JPEG does not have a uniform 32% saturation boost.
- The [Velvia fit](../colour/velvia.json) is modified from Andrea Volpato's spektrafilm profile under [CC BY-SA 4.0](../colour/SPEKTRAFILM_LICENSE.txt). It uses synthetic colours, neutral anchors, two native Q13 matrices and a 2,048-step tone curve.
- **Classic, Portrait and Tungsten** retain the exact tables at their listed settings. The build keeps the Performance Edition startup, SD writer, JPEG quality, Quick RAW and AWB code. All new looks use the existing JPEG pipeline. There is no runtime 3D LUT, added grain or spatial halation.

## Comparing travel looks

The offline viewer opens with Portrait 160 against Velvia 100. Under **Compare A**, the additional studies include the old Chrome 64, Ektar 100 on Endura Premier, 50D on 2393 and the previous Tri-X. Only the six top buttons are on the camera.

| Simulated grey, 8-bit sRGB | 5% linear input | 18% | 50% |
|---|---:|---:|---:|
| Portrait 160 | 51 | 147 | 226 |
| Chrome 64 | 56 | 147 | 226 |
| Velvia 100 | 34 | 147 | 239 |
| Tungsten 800 | 39 | 147 | 231 |

In the five daylight DNGs numbered 04, 05, 07, 09 and 11 from [Kevin Carter's M8.2 review](https://www.photographyblog.com/reviews/leica_m82_review), the typical colour difference from Portrait was 2.44 for Chrome and 4.97 for Velvia. These are medians of the five frame medians, using CIEDE2000 on every fourth pixel along both axes of each binned preview. They measure visible differences between presets. They do not score film fidelity or image quality.

## Reproduce the build

Follow [the build instructions](BUILD.md) through the Performance Edition 2 build. Run the following commands in the project virtual environment. The capture test uses the synthetic fixtures described in that guide. Full processor verification requires the Blackfin simulator.

```sh
python scripts/collection.py
python scripts/verify_collection.py
python scripts/check_capture.py --collection
python scripts/collection_preview.py samples/one.dng samples/two.dng
```

The preview command creates an offline viewer at `build/Collection-3/Collection.html`. Supply any M8 DNGs and choose a fresh destination with `--out` for subsequent runs. These previews use binned pixels and the recorded white balance. They omit sharpening, lens corrections, JPEG encoding and noise reduction. The examples have unknown UV/IR filter status. Check coloured fabrics, foliage and skin under artificial light on the intended camera before judging fidelity.

The firmware file is `build/M8-Atelier-2_014-collection-3.upd` with SHA-256 `e8774caa8ed64c39e1d57c44bb19b07372567b86932cc87bfb29a18ad0bdf90e`. The builder verifies both Performance Edition hashes and checks the entire binary against the allowed menu, selector and JPEG table changes. It refuses to overwrite a different build.

The Velvia fit and two desktop reference fits are included. To regenerate them into `build/stock-fits`, use the clean spektrafilm checkout at the revision linked above in `.local/spektrafilm` and a separate Python 3.13 environment with `requirements-spektrafilm.txt`.

```sh
.local/spkenv/bin/python scripts/fit_collection.py sample .local/collection-3.npz
.venv/bin/python scripts/fit_collection.py fit .local/collection-3.npz
```

## Validation

All 19 Collection checks passed alongside 52 existing tests. The LCD emulator exercised 142 states, including selected and highlighted entries, Custom, RAW next, unavailable modes and the other pages. The BF561 emulator checked matrix and tone pointers at two processing stages for six entries and five JPEG-capable modes. The settings emulator retained all six selections with all three WB preferences after simulated restart. A synthetic capture saved 21,049,052 bytes in 166 blocks with the sensor strip unchanged.

A physical M8 test should check the saved JPEG and matching RAW, tone separation under daylight and tungsten, and retention after a normal shutdown. The emulator cannot establish actual write speed, start time, or sensor response on a particular unfiltered body.
