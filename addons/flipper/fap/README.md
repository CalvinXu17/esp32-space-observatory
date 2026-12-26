# ListenToSpace RX: a receive-only level scanner for the Flipper Zero

Optional. The [bridge](../README.md) works without it. The app measures better than the stock command line, because it uses frequency-keying mode and a 58 kHz filter instead of on/off keying and 650 kHz: about 10 dB less noise for a narrow signal, and levels that do not depend on the mode.

| Band | Range | Step |
|---|---|---|
| Balloons | 400 to 406 MHz | 50 kHz |
| Satellites | 435 to 438 MHz | 25 kHz, with 437.800 MHz |
| ISM | 314 to 316, 432.92 to 434.92, 867.35 to 869.35, 913 to 917 MHz | 25 or 50 kHz |

**Keys:** left and right choose a band, OK switches between one band and all in turn, back ends the app. **Screen:** one bar per channel, 1 pixel per dB, and the strongest channel with its height above the median.

## State
**Compiles, not yet run on a Flipper.** Built on 26 December 2026 with uFBT 0.2.6 and the SDK of the official firmware 1.5.1 (API 88.2, target 7), without errors or warnings. The picture on the screen, speed, levels and the change of the USB port are therefore untested. No ready-made file is in this repository.

## Build and install
```bash
pip install ufbt
cd addons/flipper/fap && ufbt            # makes dist/listentospace_rx.fap
ufbt launch                              # copies it to the Flipper on the USB cable and starts it
```
Other firmware (Unleashed, Momentum) needs a build with its own SDK; see the documentation of that firmware.

While the app runs, the USB port carries its sweeps instead of the command line, one JSON line each. The bridge notices that by itself. Leaving the app brings the command line back.

## Why it cannot transmit
- The radio is used through eight functions of the firmware: reset, idle, load settings, choose the antenna path, tune, receive, read the level, sleep. The compiled app imports no other radio function; `arm-none-eabi-nm -u dist/listentospace_rx.fap` lists them.
- The power table it loads is all zero.
- `tests/test_flipper.py` fails if the name of a sending function appears in this folder.

It has no critical section and executes no sleep instruction itself: on this chip a wait for an interrupt inside a critical section of the firmware never ends.

GPL-3.0-only, Copyright (C) 2026 Keven Crick.
