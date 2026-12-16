# Leica M8 Atelier

**Open-source firmware patches for the Leica M8 · 2.014**

Atelier puts four JPEG looks on the INFO button. The colour presets add a subtle film character while keeping the M8’s distinctive CCD colour. Leica Classic preserves the original sRGB rendering, and Tri-X 400 gives you a dedicated black-and-white option.

[Download the UI prerelease](https://github.com/Metalheadache/leica-m8-atelier/releases/tag/v2.014-atelier.2) · [Flash the M8](#how-to-flash-your-leica-m8) · [Compare the presets](#film-presets) · [Camera controls](#camera-controls) · [Performance and JPEG quality](#performance-and-jpeg-quality) · [Build and test](docs/BUILD.md) · [Credits](#credits-and-licences)

## Performance Edition · Redesigned LCD

**[v2.014-atelier.2](https://github.com/Metalheadache/leica-m8-atelier/releases/tag/v2.014-atelier.2) is a prerelease.** All 98 display states matched the design at 320 × 240 in the ARM emulator. This revision has not been tested on a physical camera.

The light bar follows the dial. A small square marks the active choice, so you can browse without losing sight of the film or white balance in use. In the first screen, Leica Classic is active, Portrait 160 is highlighted and the next shot will also save a RAW file.

| Film presets | Auto white balance | Quick RAW |
|:---:|:---:|:---:|
| ![Film menu with Classic active, Portrait 160 highlighted and RAW next armed](docs/images/film.png) | ![Auto WB with Leica Original active and Atelier Natural highlighted](docs/images/awb.png) | ![One-shot JPG Fine plus RAW confirmation and MENU cancellation hint](docs/images/quick-raw.png) |
| **Exposure compensation** | **ISO** | **Camera stats** |
| ![Exposure scale set to minus two thirds of a stop](docs/images/exposure.png) | ![ISO selector with 640 highlighted](docs/images/iso.png) | ![Camera statistics with sample values and a four-segment battery gauge](docs/images/stats.png) |

*Emulator captures from v2.014-atelier.2. The camera statistics use example values.*

> [!NOTE]
> **[v2.014-atelier.1](https://github.com/Metalheadache/leica-m8-atelier/releases/tag/v2.014-atelier.1) is the hardware-tested release.** The maintainer installed it on one Leica M8 running stock 2.014 and confirmed normal startup, SD card operation and camera functions. The redesigned release keeps the same controls, capture settings and image processing.

> [!WARNING]
> This is unofficial firmware. A failed boot can prevent recovery from an SD card and require service. [Read the flashing instructions](#how-to-flash-your-leica-m8) before installing.

## Film presets

Each row shows the same two photographs, edge to edge. Look down the left column to see how the presets handle sunlit brick, skin tones and deep shade. On the right, follow the blue paint from the bright reflection on the bonnet into the darker wheel arch. Exposure and recorded white balance stay fixed. Select any image for a larger view.

| Preset | 04 · Warm brick and shade | 11 · Blue paint and chrome |
|:--|:--:|:--:|
| **Leica Classic** | ![Leica Classic on visitors watching a giraffe in the sun](docs/images/04-classic.png) | ![Leica Classic on a blue car with a white stripe](docs/images/11-classic.png) |
| **Portrait 160** | ![Portrait 160 on the sunlit wall and giraffe](docs/images/04-portrait.png) | ![Portrait 160 on the blue car](docs/images/11-portrait.png) |
| **Tungsten 800** | ![Tungsten 800 on the sunlit wall and giraffe](docs/images/04-tungsten.png) | ![Tungsten 800 on the blue car](docs/images/11-tungsten.png) |
| **Tri-X 400** | ![Tri-X monochrome rendering of the wall and giraffe](docs/images/04-trix.png) | ![Tri-X monochrome rendering of the headlamp](docs/images/11-trix.png) |

These are **simulated JPEG colour and tone** from the final firmware tables. The camera’s own demosaicing, sharpening, noise reduction and encoder can change the result. These 980 × 659 previews show the full compositions of `leica_m82_04.dng` and `leica_m82_11.dng` from [Kevin Carter’s Leica M8.2 review for Photography Blog](https://www.photographyblog.com/reviews/leica_m82_review). The source photographs belong to their respective rights holders and are outside the code licence. [Reproduce the comparison](docs/BUILD.md#render-the-comparisons).

- **Leica Classic** keeps the stock sRGB Standard matrices and tone curve. Use it as the reference for colour and contrast.
- **Portrait 160** draws on Portra 160 printed on Portra Endura. In these frames it warms the brick and shifts the blue paint slightly toward cyan.
- **Tungsten 800** draws on Vision3 500T printed on Endura Premier. It deepens the blue paint and increases the separation between warm highlights and cool shadows.
- **Tri-X 400** combines a yellow-filter interpretation of Tri-X with a Polymax grade 2 print curve. The white stripe and chrome stand out against the darker bodywork.

The numbers in the names describe the inspiration. Picking a film leaves ISO and RAW sensor samples alone. Portrait uses the ECI RGB slot and Tungsten uses Adobe RGB. Keep the embedded profiles when viewing or converting those JPEGs. [See the exact settings and shared curves](docs/BUILD.md#how-the-looks-work).

## Camera controls

| Action in shooting mode | Result |
|:--|:--|
| **INFO** | Open Film presets. Browse with the dial or arrows. **SET** applies the selection and **MENU** cancels it. |
| **INFO × 2** | Open Auto WB. Choose Leica Original, Atelier Natural or Atelier Ambient. |
| **INFO × 3** | Show shutter count, battery level, temperature, lens code and firmware version. |
| **Up × 2** from JPG Fine, shutter released | Arm **Quick RAW** for one capture. Press **MENU** during the prompt to cancel. The saved compression setting stays on JPG Fine. |
| **Rear dial** | Open exposure compensation and adjust in thirds of a stop. Up or Down switches between EV and ISO. **SET** closes the display. |

**Auto WB** applies only when white balance is set to Auto. Natural gives more weight to the camera’s colour groups when the evidence is strong. Ambient retains more of the warmth of artificial light. Leica Original uses the stock gain calculation. The preference is global. **Remembered** means the next normal settings save can store it. **Until restart** means it stays in memory for that session.

**14-bit capture** pairs a review JPEG with a DNG stored under the camera’s `.RAW` suffix. Choose JPG Fine + RAW for every frame or use Quick RAW for one capture. Each RAW adds **21,049,052 bytes** before the JPEG. The one-shot request clears on capture or restart. Long exposures can also produce a dark frame.

## Performance and JPEG quality

### Startup and card writes

The ARM emulator ran the original and revised routines with the same inputs. The startup change halves the loop branches in one memory clear. The writer can issue its first request 12 blocks earlier when serviced after every block.

| Measurement | Baseline | Atelier | Change |
|:--|--:|--:|--:|
| Loop branches to clear 597,044 bytes | 149,261 | 74,630 | 50.0% fewer |
| First RAW write request | Block 17 | Block 5 | 12 blocks earlier |
| First bulk transfer | 2,146,304 B | 536,576 B | 75% smaller |
| Total writes for the RAW stream | 11 | 12 | 1 extra write |

All three stream sizes matched the input byte for byte at four service intervals. The CPU and SD clocks are unchanged. The v2.014-atelier.1 camera test confirmed normal startup and SD card operation. The figures above come from emulation. No on-camera boot or write times were reported.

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

These downloads and checksums are for the redesigned **v2.014-atelier.2 prerelease**. For the earlier hardware-tested build, use the [v2.014-atelier.1 files and checksums](https://github.com/Metalheadache/leica-m8-atelier/releases/tag/v2.014-atelier.1). Both versions use the same filename.

1. **Back up your photographs and record your settings.** Formatting erases the card. The update can reset user profiles, settings and file numbering. Fully charge the battery.
2. **Prepare a recovery card first.** Format a spare SD card in the camera. With the camera off, use a card reader to put the unmodified Leica 2.014 update at the top level of the card as `M8-2_014.UPD`. Label this card **Stock** and set it aside.
3. **[Download M8-2_014.UPD](https://github.com/Metalheadache/leica-m8-atelier/releases/download/v2.014-atelier.2/M8-2_014.UPD)** from the [Performance Edition release](https://github.com/Metalheadache/leica-m8-atelier/releases/tag/v2.014-atelier.2). Save it in a separate empty folder. This is the complete flashable file. It needs no extraction, patching or compilation. Keep your stock update separate.
4. **Prepare a second SD card for Atelier.** Format it in the camera, switch off, and use a card reader to copy only the finished `M8-2_014.UPD` to the root of the card, outside DCIM. Do not copy the HTML file or a source archive to the card.
5. **Check the card copy.** Compare its SHA-256 with the Atelier value below. Alternatively, download and open the [offline verifier and patcher](https://github.com/Metalheadache/leica-m8-atelier/releases/download/v2.014-atelier.2/M8-Atelier-2.014.html) in a browser and select the file on the card. It must report **Verified Atelier Performance Edition** and confirm the filename. Stop if verification fails. The file is 5,017,486 bytes. Both the stock and modified files use the same name and size, so check the SHA-256 to tell them apart.

| File | SHA-256 |
|:--|:--|
| Original Leica 2.014 | `99f5254847a92c68086f37b1a4140c359379801b479df12052136abb73f09ed0` |
| M8 Atelier v2.014-atelier.2 | `4395f65e9f9e822c957471533c17d26d54d4c9ab4561201711a11e469267346c` |

**Optional alternatives.** The offline patcher can also create the same update from an original Leica 2.014 file without uploading it. Save the result separately from your stock copy. You can also [build from source](docs/BUILD.md). The [release checksums](https://github.com/Metalheadache/leica-m8-atelier/releases/download/v2.014-atelier.2/SHA256SUMS.txt) cover the flashable file and the offline tool.

### Install and check

1. Safely eject the Atelier card. Insert it with the camera off, secure the bottom cover, then switch on. Wait at least three seconds for the update prompt. The version can still read **2.014**. If the prompt is missing or a battery warning appears, stop before starting the update and recheck the card and battery.
2. Confirm the firmware update on the camera. **Leave the power switch, battery and SD card alone until the camera asks you to restart.** Leica quotes about three minutes for a stock update. The progress bar may pause. Follow the display, even if it takes longer.
3. When prompted, switch off and back on. In shooting mode, press **INFO** for Film presets or **INFO three times** for Camera stats. On the redesigned Film page, look for the light selection bar and square marker. Both releases display **2.014 Atelier** in Camera stats. Check a single JPG Fine exposure and playback before using Quick RAW. Wait for card activity to finish before switching off or changing cards.

**Returning to stock.** If the camera can still start its updater, repeat the installation with the separate, verified Stock card. If it cannot start the updater, SD rollback may be unavailable. Contact a camera service specialist.

The SD procedure follows [Leica’s M8 firmware instructions](https://leica-camera.com/sites/default/files/Instruction%20Firmware%20Update%20M8_M9_MM_ME_en.pdf). The filename and rollback details come from the [M8 community’s installation and recovery notes](https://github.com/gasdevmco/leica-m8-firmware/tree/8e936322b887aa4c4e8eff505f54ee43b5feb1ad#flash-it). Leica’s instructions cover its own firmware.

## Build from source

Use Python 3.11, Git and Clang with ARMv5TE support. In a fresh Python environment, place the original update at `.local/m8-2_014.upd` and run the following commands from the repository root.

```sh
python -m pip install -r requirements.txt
python build_edition.py
```

The builder fetches three pinned source repositories, validates the stock image, builds each stage and verifies the final SHA-256. [Build instructions, expected hashes and test commands](docs/BUILD.md).

## Credits and licences

| Project | Contribution |
|:--|:--|
| [gasdevmco/leica-m8-firmware](https://github.com/gasdevmco/leica-m8-firmware/tree/8e936322b887aa4c4e8eff505f54ee43b5feb1ad) | M8 2.014 patch builder, 14-bit DNG capture and metadata, dark-frame playback fix, INFO statistics, EV/ISO dial, firmware analysis and emulators. |
| [lukebaze/LeicaM8-mod](https://github.com/lukebaze/LeicaM8-mod/tree/19ab4633d9fe35d6a62c55cc4a3adf7fc4a84351) | JPEG table layout, colour-space transforms, Portra and Tri-X fits, and the idea of repurposing existing colour slots. |
| [LiJianle/leica-m9](https://github.com/LiJianle/leica-m9/tree/4274f669073edb98d98b84fd0258bdc3cdcef837) | INFO shortcut design and the two-pass near-grey white-balance reference model. Atelier’s in-camera gain routine targets the M8’s BF561. |
| [Andrea Volpato · spektrafilm](https://github.com/andreavolpato/spektrafilm) | Negative and print models sampled and adapted by M8 Atelier for the colour presets. [Source revision](https://github.com/andreavolpato/spektrafilm/tree/3bb2c2d2801ff68b92019cf1dbcbb133d60832bc). |
| [Jan Lohse · spectral_film_lut](https://github.com/JanLohse/spectral_film_lut/tree/e6e94c40baa3ad905c236e84e0a2ec1917c03af3) | Digitized negative and paper curves, including Tri-X and Polymax, and spectral data behind the reference fits. |

The capture work also draws on the M8 community’s earlier research by **romanvail**, **Arvid Kuehl** (m8raw2dng), [botrx555/m8raw2dng2](https://github.com/botrx555/m8raw2dng2) and **Alex Hude** (Leica update format).

Atelier’s original code and documentation use the [MIT licence](LICENSE). See the [upstream notices](notices/). The spektrafilm-derived cubes and colour fits remain under [CC BY-SA 4.0](colour/SPEKTRAFILM_LICENSE.txt), with [modifications recorded here](colour/CHANGELOG.txt). The prebuilt update includes Leica firmware. Leica firmware, camera UI assets and third-party photos remain outside the MIT licence.

Leica and M8 are trademarks of Leica Camera AG. This independent project has no affiliation with Leica Camera AG.
