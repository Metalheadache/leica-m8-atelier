# M8 Atelier · Refined Edition

**Refined Edition with AWB Hold · v2.014-atelier.3** passed a physical Leica M8 test, including locking white balance from a reference shot. It builds on [Collection III](COLLECTION.md). The intermediate Refined image and the final update share their colour tables and AWB calculation. The final update adds the Hold control.

[Camera controls](../README.md#camera-controls) · [Film comparisons](../README.md#film-presets) · [Build and verification](BUILD.md)

## Comparing the film looks

The preview command below creates `build/Refined/Compare.html` for comparing Collection III and Refined Edition. Select a film and frame, then use A and B to compare one frame at a time. Every pair uses identical exposure and recorded white balance. The viewer renders the verified tables with binned DNG pixels. The samples have unknown filter status. They cannot demonstrate a change in the camera's AWB decisions, lens corrections, sharpening, noise reduction or JPEG encoding.

- **Velvia 100** retains the Collection III curve and green row. In both camera matrices the blue row moves 50% and the red row 10% toward Leica Classic. Each row still maps neutral input to neutral output. On M8.2 frame 12, the share of pixels at or beyond the linear blue ceiling fell from 23.70% to 20.79%. This count includes white objects. It cannot measure detail lost at the sensor. The difference in daylight is smaller. The modified Velvia fit retains the [spektrafilm attribution and terms](../colour/SPEKTRAFILM_LICENSE.txt).
- **Double-X 5222** keeps the existing 5222 and 2302 print simulation. The monochrome mix of the Leica colour rows changes from 23/59/18 to 26/60/14. This is an artistic choice. A smooth adjustment below middle grey is strongest three stops beneath 18% grey. On a neutral ramp, the simulated green display value at 2.25% input changes from 21 to 26. Middle grey remains 145 and black stays 0. On-camera monochrome coefficients are identical across all three channels.
- **Other recipes** retain their tables. The M8 shares the sRGB High and ECI RGB Low saturation matrices and the ECI RGB High contrast curve with manual combinations. Auto WB changes are global.

## Auto white balance

Keep normal WB on Auto. Use INFO twice and SET to select the preference. Leica Original retains the stock calculation. Atelier Natural uses the original estimate for fewer than 36 supporting samples or nonpositive weight. It now moves one eighth toward the weighted estimate at counts 36–71 and one quarter at 72 or higher. Ambient keeps its warm direction. Both adjustments are limited to about 2.34% of each eligible pre-normalisation ratio, previously 3.125%. Fixed and measured settings bypass these adjustments.

This is a more conservative adjustment. Testing accuracy on an unfiltered body needs matched captures under daylight, lamps and mixed light. Include skin, a neutral card, dark synthetic fabric and cotton. Compare the saved JPEG and RAW gains at fixed exposure, including repeated frames with a different amount of sky or greenery.

## AWB Hold · Refined Edition with Hold

The update containing Hold is `build/M8-Atelier-2_014-refined-hold.upd`. Its SHA-256 is `0a3f750a6de42ec5996d6410c5d5f55b0b51d98bccc83db74dfe09e0b9faf61a`. The [builder](../scripts/awb_hold.py) checks the Refined base hash, seven instruction sites and three unused regions. It verifies that the rest of the firmware is byte-identical to the Refined base.

| A reading is available | Lock engaged |
|---|---|
| ![Ready](images/hold-ready.png) | ![Active](images/hold-active.png) |

Set the camera’s White Balance to Auto. Select your preferred mode on the Atelier Auto WB page with SET, then take a reference photo. Allow processing to finish. Press INFO twice. When the hint appears, press Right to hold the latest eligible gains, then MENU to exit. Press Right again to release. SET applies a mode and clears Hold. Up, Down and the dial still browse the list. Without an eligible reading Right retains its normal navigation role. No extra page or profile entry is added.

The [ARM code](../src/awb_hold.s) keeps a last sample and a held sample in volatile memory. Each uses a packed red/blue pair. Only a unity green gain of 16384 and red and blue gains at least unity qualify. A different normalisation is ineligible. During Hold, Auto requests use the same three-gain format as the native kind 4 path. A non-Auto request, settings restore or reset clears the samples. Changing the camera's WB control without making a capture may leave a previous lock in memory. A queued frame uses the state at review time. Use single shots for initial evaluation. The remembered preference in the header describes the selected Auto WB mode. The hold itself never goes into a saved profile.

The [bench test](../scripts/hold_lab.py) injects successful replies at the native ARM unpacker, tests the controls and passes held request bytes to the BF561 mode and gain unpacker at review and JPEG stages. All six recipes passed. The camera owner confirmed that Hold worked on their M8. The emulator uses simulated replies. Separate measurements of saved file metadata, queued bursts and wake behaviour were outside the reported camera test.

### Checking a series on your camera

Use a fixed exposure, a neutral patch and a constant light source. Take a reference Auto shot, engage Hold and reframe so a strongly coloured subject fills most of the image while the neutral patch stays in view. Repeat with Hold released. Check the saved JPEG white balance gains or matching RAW neutral metadata against the reference. Reopen Auto WB after restarting and verify the lock has cleared. A successful camera test needs matching gains under Hold and evidence that ordinary Auto can respond again after release.

## Reproduction

Follow [the build guide](BUILD.md) through Collection III and prepare the synthetic fixtures before running the checks. Use the project Python environment and GNU BF561 tools in `.local/bfkit/bin`. The builder assembles the gain window from the pinned Collection source and verifies the entire resulting image. Supply local M8 or M8.2 DNGs for the viewer.

```sh
.venv/bin/python scripts/refined.py
.venv/bin/python scripts/verify_refined.py
.venv/bin/python scripts/check_capture.py --refined
.venv/bin/python scripts/awb_hold.py
.venv/bin/python scripts/verify_hold.py
.venv/bin/python scripts/hold_lab.py
.venv/bin/python scripts/check_capture.py --hold
.venv/bin/python scripts/refined_preview.py samples/one.dng samples/two.dng
```

The intermediate image without Hold is `build/M8-Atelier-2_014-refined.upd` with SHA-256 `00f16dca84b289feba540bc9bd28fc337c8196169e0d6c95d22693e8da32d5f8`. Tests covered 142 LCD states, 3,840 synthetic gain cases and a synthetic RAW save with unchanged sensor bytes. The separate desktop WB check in the capture script concerns the desktop utility only.
