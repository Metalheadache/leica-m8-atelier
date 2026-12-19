# Leica M8 Atelier

**Open-source firmware patches for the Leica M8 · 2.014**

## Refined Edition

Press **INFO** to choose from six JPEG looks, from the original Leica CCD colour to the deep shadows of Double-X 5222. After a reference shot, press **INFO twice**, then **Right** to lock its white balance. Double-tap **Up** to save a 14-bit RAW alongside your next JPG Fine exposure.

**[v2.014-atelier.3](https://github.com/Metalheadache/leica-m8-atelier/releases/tag/v2.014-atelier.3) passed a physical Leica M8 test, including AWB Hold.**

[Download the firmware](https://github.com/Metalheadache/leica-m8-atelier/releases/tag/v2.014-atelier.3) · [Flash the M8](#how-to-flash-your-leica-m8) · [Compare the presets](#film-presets) · [Camera controls](#camera-controls) · [AWB Hold](#awb-hold) · [Performance and JPEG quality](#performance-and-jpeg-quality) · [Build and test](docs/BUILD.md) · [Credits](#credits-and-licences)

| Film presets | Auto white balance | Quick RAW |
|:---:|:---:|:---:|
| ![Six presets with Portrait 160 active, Velvia 100 highlighted and RAW next armed](docs/images/film.png) | ![Atelier Natural selected on the Auto WB page](docs/images/awb.png) | ![One-shot JPG Fine plus RAW confirmation and MENU cancellation hint](docs/images/quick-raw.png) |
| **Exposure compensation** | **ISO** | **Camera stats** |
| ![Exposure scale set to minus two thirds of a stop](docs/images/exposure.png) | ![ISO selector with 640 highlighted](docs/images/iso.png) | ![Camera statistics with sample values and a four-segment battery gauge](docs/images/stats.png) |

The light bar follows the dial. The square marks the current selection. In the first screen, Portrait 160 is active and Velvia 100 is highlighted. **RAW next** means the next shot will also save a RAW file.

*LCD captures from the Refined Edition emulator. Camera statistics use sample values.*

> [!WARNING]
> This is unofficial firmware. A failed boot can prevent recovery from an SD card and require service. [Read the flashing instructions](#how-to-flash-your-leica-m8) before installing.

## Film presets

Each row shows the same two photographs, edge to edge. Look down the left column to see how the presets handle sunlit brick, skin tones and deep shade. On the right, follow the blue paint from the bright reflection on the bonnet into the darker wheel arch. Exposure and recorded white balance stay fixed. Select any image for a larger view.

| Preset | 04 · Warm brick and shade | 11 · Blue paint and chrome |
|:--|:--:|:--:|
| **Leica Classic** | ![Leica Classic on visitors watching a giraffe in the sun](docs/images/04-classic.png) | ![Leica Classic on a blue car with a white stripe](docs/images/11-classic.png) |
| **Portrait 160** | ![Portrait 160 on the sunlit wall and giraffe](docs/images/04-portrait.png) | ![Portrait 160 on the blue car](docs/images/11-portrait.png) |
| **Velvia 100** | ![Velvia 100 on warm brick and deep shade](docs/images/04-velvia.png) | ![Velvia 100 on the blue bonnet and chrome](docs/images/11-velvia.png) |
| **Tungsten 800** | ![Tungsten 800 on the sunlit wall and giraffe](docs/images/04-tungsten.png) | ![Tungsten 800 on the blue car](docs/images/11-tungsten.png) |
| **Tri-X 400** | ![Tri-X monochrome rendering of the wall and giraffe](docs/images/04-trix.png) | ![Tri-X monochrome rendering of the headlamp](docs/images/11-trix.png) |
| **Double-X 5222** | ![Double-X 5222 on dark clothing and shaded brick](docs/images/04-doublex.png) | ![Double-X 5222 on the car and headlamp](docs/images/11-doublex.png) |

These are **simulated JPEG colour and tone** from the final firmware tables. The camera’s own demosaicing, sharpening, noise reduction and encoder can change the result. These 980 × 659 previews show the full compositions of `leica_m82_04.dng` and `leica_m82_11.dng` from [Kevin Carter’s Leica M8.2 review for Photography Blog](https://www.photographyblog.com/reviews/leica_m82_review). The source photographs belong to their respective rights holders and are outside the code licence. [Reproduce the comparison](docs/BUILD.md#render-the-comparisons).

- **Leica Classic** keeps the stock sRGB Standard matrices and tone curve. Use it as the reference for colour and contrast.
- **Portrait 160** draws on Portra 160 printed on Portra Endura. In these frames it warms the brick and shifts the blue paint slightly toward cyan.
- **Velvia 100** brings a slide-film look to daylight scenes. Look for richer greens, saturated blues and strong contrast across the sunlit brick.
- **Tungsten 800** draws on Vision3 500T printed on Endura Premier. It deepens the blue paint and increases the separation between warm highlights and cool shadows.
- **Tri-X 400** is the everyday monochrome preset. A yellow-filter interpretation and a softer transition into white help separate bright tones in the stripe and chrome.
- **Double-X 5222** draws on Kodak 5222 negative and 2302 print film. It gives a darker, more dramatic print while keeping texture in the visitors’ clothes and the shaded brickwork.

The numbers in the names describe the inspiration. Picking a film leaves ISO and RAW sensor samples alone. Portrait and Double-X use ECI RGB. Tungsten uses Adobe RGB. Classic, Velvia and Tri-X use sRGB. Keep the embedded profiles when viewing or converting those JPEGs. [See the exact settings and shared curves](docs/BUILD.md#how-the-looks-work).

## Camera controls

| Action in shooting mode | Result |
|:--|:--|
| **INFO** | Open Film presets. Browse with the dial or arrows. **SET** applies the selection and **MENU** cancels it. |
| **INFO × 2** | Open Auto WB. Choose Leica Original, Atelier Natural or Atelier Ambient. After a reference shot, **Right** toggles [AWB Hold](#awb-hold). |
| **INFO × 3** | Show shutter count, battery level, temperature, lens code and firmware version. |
| **Up × 2** from JPG Fine, shutter released | Arm **Quick RAW** for one capture. Press **MENU** during the prompt to cancel. The saved compression setting stays on JPG Fine. |
| **Rear dial** | Open exposure compensation and adjust in thirds of a stop. Up or Down switches between EV and ISO. **SET** closes the display. |

**Auto WB** applies only when white balance is set to Auto. Natural gives more weight to the camera’s colour groups when the evidence is strong. Ambient retains more of the warmth of artificial light. Leica Original uses the stock gain calculation. The preference is global. **Remembered** means the next normal settings save can store it. **Until restart** means it stays in memory for that session.

**14-bit capture** pairs a review JPEG with a DNG stored under the camera’s `.RAW` suffix. Choose JPG Fine + RAW for every frame or use Quick RAW for one capture. Each RAW adds **21,049,052 bytes** before the JPEG. The one-shot request clears on capture or restart. Long exposures can also produce a dark frame.

### AWB Hold

Keep a consistent white balance across a series in the same light, even when you reframe or change films.

1. Set the camera’s **White Balance** to **Auto**. Press **INFO twice**, choose an Auto WB mode and press **SET**.
2. **Take a reference photo after selecting the mode.** Wait for the camera to finish writing, then return to shooting mode.
3. Press **INFO twice**. When “Right holds last Auto WB” appears, press **Right**. Check for “WB held” and press **MENU** to exit.
4. To release, open Auto WB again and press **Right**. Restarting also clears the lock.

| Ready after a reference shot | Locked for the series |
|:--:|:--:|
| ![Right holds last Auto WB](docs/images/hold-ready.png) | ![WB held, Right to release](docs/images/hold-active.png) |

**Still seeing “Applies only with WB set to Auto”?** This hint also appears when there is no eligible reading. Pressing **SET** on the Auto WB page clears the reading, even if you select the same mode. Take a fresh JPG Fine shot and reopen the page without pressing SET again. The lock is temporary. The camera remembers your Auto WB preference separately.

## Performance and JPEG quality

### Startup and card writes

The ARM emulator ran the original and revised routines with the same inputs. The startup change halves the loop branches in one memory clear. The writer can issue its first request 12 blocks earlier when serviced after every block.

| Measurement | Baseline | Atelier | Change |
|:--|--:|--:|--:|
| Loop branches to clear 597,044 bytes | 149,261 | 74,630 | 50.0% fewer |
| First RAW write request | Block 17 | Block 5 | 12 blocks earlier |
| First bulk transfer | 2,146,304 B | 536,576 B | 75% smaller |
| Total writes for the RAW stream | 11 | 12 | 1 extra write |

All three stream sizes matched the input byte for byte at four service intervals. The CPU and SD clocks are unchanged. These emulator results describe the work done by each routine. Actual startup and write times depend on the camera and card.

### Fine JPEG compression

JPG Fine raises the encoder quality setting from **97 to 98**. Basic stays at **94**. The emulator verified both quantization tables. The separate offline comparison below used the same 3920 × 2624 input at both settings with Pillow 4:2:2 encoding. Higher luma PSNR means less brightness error relative to the uncompressed render.

| Sample | Q97 → Q98 size | Size change | Luma PSNR | Gain |
|:--|--:|--:|--:|--:|
| 04 · Giraffe | 5.53 → 6.61 MB | +19.4% | 48.50 → 50.70 dB | +2.20 dB |
| 11 · Blue car | 3.48 → 4.38 MB | +26.0% | 49.83 → 51.38 dB | +1.55 dB |
| M8 · ISO 160 at night | 3.92 → 4.96 MB | +26.5% | 48.94 → 50.71 dB | +1.77 dB |
| M8.2 · ISO 2500 at dusk | 9.96 → 11.41 MB | +14.6% | 46.63 → 49.55 dB | +2.92 dB |

The higher setting preserved more luminance detail in all four simulations and produced larger files. Extra bytes can offset the earlier write request. These figures describe the test encoder. [Measurement method, samples and checks](docs/BUILD.md#verify-the-results).

## How to flash your Leica M8

> [!CAUTION]
> **Leica M8 · 2.014 only.** This unofficial build changes startup, settings and image processing. A failed boot can disable SD recovery and require service. If you cannot accept that risk, keep the stock firmware.

### Prepare the update

These downloads and checksums are for **v2.014-atelier.3**. Keep different versions in separate folders because they use the same filenames.

1. **Back up your photographs and record your settings.** Formatting erases the card. The update can reset user profiles, settings and file numbering. Fully charge the battery.
2. **Prepare a recovery card first.** Format a spare SD card in the camera. With the camera off, use a card reader to put the unmodified Leica 2.014 update at the top level of the card as `M8-2_014.UPD`. Label this card **Stock** and set it aside.
3. **[Download M8-2_014.UPD](https://github.com/Metalheadache/leica-m8-atelier/releases/download/v2.014-atelier.3/M8-2_014.UPD)** from the [Refined Edition release](https://github.com/Metalheadache/leica-m8-atelier/releases/tag/v2.014-atelier.3). Save it in a separate empty folder. This is the complete flashable file. It needs no extraction, patching or compilation. Keep your stock update separate.
4. **Prepare a second SD card for Atelier.** Format it in the camera, switch off, and use a card reader to copy only the finished `M8-2_014.UPD` to the root of the card, outside DCIM. Do not copy the HTML file or a source archive to the card.
5. **Check the card copy.** Compare its SHA-256 with the Atelier value below. Alternatively, download and open the [offline verifier and patcher](https://github.com/Metalheadache/leica-m8-atelier/releases/download/v2.014-atelier.3/M8-Atelier-2.014.html) in a browser and select the file on the card. It must report **Verified Atelier Refined Edition** and confirm the filename. Stop if verification fails. The file is 5,017,486 bytes. Both the stock and modified files use the same name and size, so check the SHA-256 to tell them apart.

| File | SHA-256 |
|:--|:--|
| Original Leica 2.014 | `99f5254847a92c68086f37b1a4140c359379801b479df12052136abb73f09ed0` |
| M8 Atelier v2.014-atelier.3 | `0a3f750a6de42ec5996d6410c5d5f55b0b51d98bccc83db74dfe09e0b9faf61a` |

**Optional alternatives.** The offline patcher can also create the same update from an original Leica 2.014 file without uploading it. Save the result separately from your stock copy. You can also [build from source](docs/BUILD.md). The [release checksums](https://github.com/Metalheadache/leica-m8-atelier/releases/download/v2.014-atelier.3/SHA256SUMS.txt) cover the flashable file and the offline tool.

### Install and check

1. Safely eject the Atelier card. Insert it with the camera off, secure the bottom cover, then switch on. Wait at least three seconds for the update prompt. The version can still read **2.014**. If the prompt is missing or a battery warning appears, stop before starting the update and recheck the card and battery.
2. Confirm the firmware update on the camera. **Leave the power switch, battery and SD card alone until the camera asks you to restart.** Leica quotes about three minutes for a stock update. The progress bar may pause. Follow the display, even if it takes longer.
3. When prompted, switch off and back on. In shooting mode, press **INFO** for Film presets or **INFO three times** for Camera stats. Confirm that Film lists six entries, including Velvia 100 and Double-X 5222. Camera stats still reads **2.014 Atelier**. Take one JPG Fine photo, check playback and try [AWB Hold](#awb-hold) before using Quick RAW. Wait for card activity to finish before switching off or changing cards.

**Returning to stock.** If the camera can still start its updater, repeat the installation with the separate, verified Stock card. If it cannot start the updater, SD rollback may be unavailable. Contact a camera service specialist.

The SD procedure follows [Leica’s M8 firmware instructions](https://leica-camera.com/sites/default/files/Instruction%20Firmware%20Update%20M8_M9_MM_ME_en.pdf). The filename and rollback details come from the [M8 community’s installation and recovery notes](https://github.com/gasdevmco/leica-m8-firmware/tree/8e936322b887aa4c4e8eff505f54ee43b5feb1ad#flash-it). Leica’s instructions cover its own firmware.

## Build from source

See [Build and test](docs/BUILD.md) for the required tools, verified input and output hashes, and instructions to reproduce the firmware and previews. The [Refined Edition notes](docs/REFINED.md) explain the colour changes and AWB Hold.

## Credits and licences

| Project | Contribution |
|:--|:--|
| [gasdevmco/leica-m8-firmware](https://github.com/gasdevmco/leica-m8-firmware/tree/8e936322b887aa4c4e8eff505f54ee43b5feb1ad) | M8 2.014 patch builder, 14-bit DNG capture and metadata, dark-frame playback fix, INFO statistics, EV/ISO dial, firmware analysis and emulators. |
| [lukebaze/LeicaM8-mod](https://github.com/lukebaze/LeicaM8-mod/tree/19ab4633d9fe35d6a62c55cc4a3adf7fc4a84351) | JPEG table layout, colour-space transforms, Portra and Tri-X fits, and the idea of repurposing existing colour slots. |
| [LiJianle/leica-m9](https://github.com/LiJianle/leica-m9/tree/4274f669073edb98d98b84fd0258bdc3cdcef837) | INFO shortcut design and the two-pass near-grey white-balance reference model. Atelier’s in-camera gain routine targets the M8’s BF561. |
| [Andrea Volpato · spektrafilm](https://github.com/andreavolpato/spektrafilm) | Slide, negative and print models sampled and adapted by M8 Atelier for the colour presets. [Source revision](https://github.com/andreavolpato/spektrafilm/tree/3bb2c2d2801ff68b92019cf1dbcbb133d60832bc). |
| [Jan Lohse · spectral_film_lut](https://github.com/JanLohse/spectral_film_lut/tree/e6e94c40baa3ad905c236e84e0a2ec1917c03af3) | Digitized film and paper curves, including Tri-X, Polymax, 5222 and 2302, and spectral data behind the reference fits. |

The capture work also draws on the M8 community’s earlier research by **romanvail**, **Arvid Kuehl** (m8raw2dng), [botrx555/m8raw2dng2](https://github.com/botrx555/m8raw2dng2) and **Alex Hude** (Leica update format).

Atelier’s original code and documentation use the [MIT licence](LICENSE). See the [upstream notices](notices/). The spektrafilm-derived cubes and colour fits remain under [CC BY-SA 4.0](colour/SPEKTRAFILM_LICENSE.txt), with [modifications recorded here](colour/CHANGELOG.txt). The prebuilt update includes Leica firmware. Leica firmware, camera UI assets and third-party photos remain outside the MIT licence.

Leica and M8 are trademarks of Leica Camera AG. This independent project has no affiliation with Leica Camera AG.
