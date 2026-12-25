# Firmware: a receive-only extension of ESP-SDR

**The foundation is [ESP-SDR](https://github.com/ESPARGOS/esp-sdr) by Florian Euchner / ESPARGOS (GPL-3.0).** They found the undocumented debug path that hands the raw ADC samples of an ESP32 to its CPU, and wrote the receiver, tuning, gain, filter and serial code. Without it there is nothing here. This folder holds our additions as four headers and one patch against commit `3ab3b65b`.

| | from ESP-SDR `3ab3b65b` | added here |
|---|---|---|
| Raw 10-bit I/Q from the dump engine at 80, 40, 16 MS/s | yes | |
| Tuning 1842 to 2209 MHz through the 5/6 LO divider | yes | measured limits: 1777 to 2929 MHz on the C6, 1784 to 2910 on the ESP32 |
| Manual gain, analog filter, recalibration | yes | |
| Start | through the Wi-Fi driver in `WIFI_MODE_NULL` | without the Wi-Fi driver: no MAC, no network stack in the image |
| Transmit interlock | receive-only by design | tone generator refused after boot and counted, `TXAUDIT` |
| `TB`: snapshots that start on an exact CPU cycle, `FSB1` frames with CRC-32 | | yes |
| `PN`: on-chip FFT panorama with 76 us retuning (cached synthesiser registers) | | yes |
| `PL`: on-chip phase logger for up to 16 tones | | yes |
| `ANT 0/1/2`: board antenna, external antenna, **switch released** as a negative control (XIAO ESP32-C6) | | yes |

## Build and flash
ESP-IDF at the commit ESP-SDR pins for the C6 (`25fe69f946311abdaf9ad56591f25fedbc20ac98`), then:

```bash
. ~/esp/esp-idf/export.sh
firmware/build.sh              # clones ESP-SDR at 3ab3b65b, applies the patch, builds, audits the image
idf.py -C build/esp-sdr -B build/esp-sdr/build-c6 -p /dev/ttyACM0 flash
```
Tested build: `esp_sdr.bin` 258,560 bytes, 0 errors, 0 warnings. The build with this exact patch was audited but not flashed; the same code with one command more (see below) ran for days.

## What "receive only" means here
- No command transmits. There is no frame-sending code in the image: `scripts/firmware_tx_audit.py` disassembles it and fails if there is.
- `TXAUDIT` answers `rx_only=1 boot_cal_tones=N after_boot_blocked=M`. The observatory reads it before and after every recording and stops for good if `M` is not 0.
- **The limit:** Espressif's closed PHY library calibrates itself at every boot and makes a few dozen short test tones inside the chip while doing so (45 to 77 seen), as in every ESP-IDF image that uses the radio. If you need silence even then, cover the antenna port during boot.
- A command of our own test version switched the antenna port in a pattern (backscatter). That is not a transmitter, but it does put a modulated reflection on the air, so it is not in this release.

## Commands
Text lines over USB. Everything is described in the headers: `fs_ext.h` (`FSID TEMP TXAUDIT PLLD ANT TB`), `p3a_ext.h` (`PF PL PB PN SY RR RW CC P3ID`). `RW` writes only in the synthesiser and clock blocks.

The `ANT` command drives GPIO3 and GPIO14, the antenna switch of the Seeed XIAO ESP32-C6. On another C6 board, remove `fs_antenna()` or adapt the pins.
