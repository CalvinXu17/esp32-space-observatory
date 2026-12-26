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

## Option A: ready-made file, 2 minutes, no ESP-IDF
For the **Seeed XIAO ESP32-C6**. Download **[`esp32c6-space-observatory-v1.2.0-rx-only-merged.bin`](https://github.com/Keven-Crick/esp32-space-observatory/releases/download/v1.2.0/esp32c6-space-observatory-v1.2.0-rx-only-merged.bin)**. It is one file with everything in it, and it goes to address **`0x0`**. Flashing replaces what was on the board.

**In the browser**, with Chrome or Edge on a computer:
1. Close everything else that uses the board: `server.py`, serial monitors, other browser pages.
2. Open https://espressif.github.io/esptool-js/, press **Connect** and choose the board (`USB JTAG/serial debug unit`).
3. **Change Flash Address from `0x1000`, which the page fills in, to `0x0`.** Choose the file. Press **Program**.
4. When it is done, press **Disconnect**, unplug the board and plug it in again.

**Or on the command line:**
```bash
python3 -m pip install esptool          # in a virtual environment, for example the .venv of the main README
esptool --chip esp32c6 --port /dev/ttyACM0 write-flash 0x0 esp32c6-space-observatory-v1.2.0-rx-only-merged.bin
```
(esptool 4 and older spell it `write_flash`.) If the board does not answer, hold BOOT, tap RESET, release BOOT, and try again.

Then run the two checks of [step 5](#5-check-the-board-optional), or go straight to [With a board](../README.md#with-a-board).

**Did you flash before and get `no answer on /dev/ttyACM0`?** A build makes three files, and each has its own address. `esp_sdr.bin` at `0x0` or `0x1000`, or without the other two, usually leaves a board that does not start, although the flash tool reports no error. The merged file has only one address, `0x0`. For completeness, the parts, which are on the [release page](https://github.com/Keven-Crick/esp32-space-observatory/releases/tag/v1.2.0) as well:

| File | Address |
|---|---|
| **`esp32c6-space-observatory-v1.2.0-rx-only-merged.bin`** | **`0x0`**, nothing else needed |
| `bootloader.bin` | `0x0` |
| `partition-table.bin` | `0x8000` |
| `esp_sdr.bin` | `0x10000` |

**Check the download:** `sha256sum --ignore-missing -c FIRMWARE-SHA256SUMS.txt`, with that file from the release page. **What is in it:** ESP-SDR `3ab3b65b` by Florian Euchner / ESPARGOS with the patch in this folder, GPL-3.0, built with option B and passed by `scripts/firmware_tx_audit.py`. The source is this repository at the tag of the release.

## Option B: build from source
**You need**
- a Seeed XIAO ESP32-C6, and a 2.4 GHz antenna on its small round U.FL connector (you can change antennas later, this is just for getting started)
- a USB cable that carries data (some cables only charge)
- a computer with Linux or macOS, and several GB of free disk space for ESP-IDF, Espressif's toolkit for building ESP32 firmware

Read this full section before starting. Steps 2 to 5 share one terminal window. The first time takes a while, mostly for downloads; after that, a rebuild only needs steps 2 to 5.


### 1. Install ESP-IDF, once
On Debian, Ubuntu or Raspberry Pi OS, install what it needs first. On macOS: `brew install cmake ninja dfu-util`.
```bash
sudo apt install git wget flex bison gperf python3 python3-pip python3-venv cmake ninja-build ccache libffi-dev libssl-dev dfu-util libusb-1.0-0
```
Then download ESP-IDF, switch to the right version, and install the compiler for the C6:
```bash
mkdir -p ~/esp && cd ~/esp
git clone https://github.com/espressif/esp-idf.git && cd esp-idf
git checkout 25fe69f946311abdaf9ad56591f25fedbc20ac98
git submodule update --init --recursive
./install.sh esp32c6
```
The version matters: ESP-SDR pins this commit for the C6, because the firmware depends on undocumented registers and on the inside of Espressif's radio library. `git checkout` prints a note about a "detached HEAD", which is normal. The last two commands take the longest.

To check the version, run `git rev-parse HEAD` in that folder. It should print `25fe69f946311abdaf9ad56591f25fedbc20ac98`.

### 2. Load the tools
```bash
. ~/esp/esp-idf/export.sh
```
The dot and the space at the start are part of the command. If you installed ESP-IDF somewhere else, change the path to yours. It ends with:
```
Done! You can now compile ESP-IDF projects.
```
This only lasts for the terminal window you are in. If you close it, run this step again in the new one.

### 3. Build
Stay in the same window. If you do not have **esp32-space-observatory** (this repository) yet, download it:
```bash
git clone https://github.com/Keven-Crick/esp32-space-observatory.git ~/esp32-space-observatory
```
Go to its top folder, not the one of ESP-IDF, and build. Change the path if yours is somewhere else:
```bash
cd ~/esp32-space-observatory
firmware/build.sh
```
The script downloads ESP-SDR at `3ab3b65b` into `build/`, applies the patch, compiles, and then checks the finished image for anything that could transmit. The end looks like this, shortened:
```
esp_wifi_80211_tx                  not in the image
esp_wifi_connect                   not in the image
...
ram_start_tx_tone_step             called by __wrap_ram_start_tx_tone_step
__wrap_ram_start_tx_tone_step      called by nobody directly (through the PHY library's table)
PASS
```
**Go on only if the last line is `PASS`.** The build also prints `python -m esptool ...` commands. You can ignore them, step 4 does the same job.

### 4. Flash
Plug in the board and find its port:
```bash
ls /dev/ttyACM*            # Linux, usually /dev/ttyACM0
ls /dev/cu.usbmodem*       # macOS
```
Only one program can use the port. If `observatory/server.py` is running, stop it with Ctrl+C, or press Pause on its page and wait until it says `serial port released`. Disconnect any browser page that uses the board.

Then, still in the top folder of esp32-space-observatory, with your port in place of `/dev/ttyACM0`:
```bash
idf.py -C build/esp-sdr -B build/esp-sdr/build-c6 -p /dev/ttyACM0 erase-flash flash
```
**This erases everything that was on the board.** It should finish without an error, and the board restarts by itself. You normally do not need the BOOT button.

### 5. Check the board, optional
Two small scripts ask the new firmware whether all is well. They change nothing except the antenna switch, which they put back. Unplug the board, plug it in again, and use the same terminal window. After option A, any terminal with `pyserial` will do: `python3 -m pip install pyserial`.

**Does the firmware answer correctly?**
```bash
python3 scripts/check_board.py /dev/ttyACM0
```
```
PASS  SYNC           the board answers
PASS  INFO           C6SDR 6 burst 16380
PASS  FSID           FSID chip=esp32c6 cpu_mhz=160 gain_max=79 mhz=2412 temp=43.8 uptime_us=8932762 cyc=1467300039 reset=1
PASS  VERSION?       revision 3ab3b65b-dirty, built 2026-12-26T17:42:10Z
PASS  TXAUDIT        TXAUDIT rx_only=1 boot_cal_tones=54 after_boot_blocked=0 slots=1
PASS  TEMP           TEMP 43.8 C
PASS  P3ID           P3ID rx_only=1 cpu_mhz=160 heap=112640 temp=43.8 tones_after=0
PASS  ANT 2          OK ANT 2
PASS  ANT 1          OK ANT 1
PASS  ANT 0          OK ANT 0
PASS  TXAUDIT again  TXAUDIT rx_only=1 boot_cal_tones=54 after_boot_blocked=0 slots=1

PASS: 11 passed, 0 warnings, 0 failed
```
Temperatures, times and the number of `boot_cal_tones` will differ. `-dirty` is right: it means ESP-SDR with this patch on top. `after_boot_blocked` must be 0. If it is not, unplug the board and [report it](../SECURITY.md).

**Does the antenna work?**
```bash
python3 scripts/antenna_check.py /dev/ttyACM0
```
Leave the antenna plugged in: the firmware connects and releases it with a switch on the board. Press Enter at least four times, each press flips the switch and measures. Press `b` to measure the small antenna on the board for comparison, and `q` to finish. If the antenna receives, the level goes up with ON and down with OFF:
```
[next: OFF] >
antenna OFF, measuring...
  Wi-Fi / Bluetooth  ########################......  24.4 dB lost against the last ON
  Cellular 1.9 GHz   #######################.......  22.7 dB lost against the last ON
  Cellular 2.1 GHz   ############################..  28.3 dB lost against the last ON
[next: ON] >
antenna ON, measuring...
  Wi-Fi / Bluetooth  #############.................  12.8 dB over OFF
  Cellular 1.9 GHz   ############################..  28.5 dB over OFF
  Cellular 2.1 GHz   ##########################....  26.1 dB over OFF
```
and `q` ends with:
```
PASS: signals follow the switch, so the antenna is receiving.
Antenna switch: board antenna (ANT 0), as after power-up.
```
Your numbers depend on what is on the air near you. One clear band is enough for a PASS. The summary also names frequencies, which can hint at the networks near you, so look it over before you post it.

### 6. Start the observatory
Follow [With a board](../README.md#with-a-board) in the main README, from the table of tools on.

### If something goes wrong
| You see | Try |
|---|---|
| `activate ESP-IDF first`, or `idf.py: command not found` | step 2 again, in this window, or use [option A](#option-a-ready-made-file-2-minutes-no-esp-idf) |
| `firmware/build.sh: No such file or directory` | you are in another folder: `cd` to the top folder of esp32-space-observatory |
| `Project directory ... build/esp-sdr does not exist` | step 3 has not run, stopped early, or ran in another folder |
| No port in the list | another USB cable (it must carry data), then another USB socket |
| Permission denied on the port | Linux: `sudo usermod -aG dialout $USER`, then log out and in again |
| The port is busy | something else uses it: `server.py`, a browser page, a serial monitor |
| `no answer on /dev/ttyACM0` from `server.py`, although flashing went well | the file went to the wrong address, or only one of three was flashed: use the merged file at `0x0`, [option A](#option-a-ready-made-file-2-minutes-no-esp-idf). Then unplug the board and plug it in again |
| The board does not answer while flashing | hold BOOT, tap RESET, release BOOT, then flash again |
| `module 'schema' has no attribute 'to_grid'` | fixed in v1.2.0: update this repository |

### Tested
- The build of the release: `esp_sdr.bin` 258,560 bytes, 0 errors, 0 warnings; audited, not flashed at that time. The same code with one command more (see below) ran for days.
- 26 December 2026: this patch, built on Linux as above, audited, and flashed twice on one XIAO ESP32-C6 without the BOOT button. All replies were right after the flash and after a cold start, with 54 and 55 calibration tones at boot and 0 blocked after it.
- The ready-made file of v1.2.0 (option A): built the same way at the pinned ESP-IDF commit, `esp_sdr.bin` again 258,560 bytes, transmit audit passed, and byte for byte the three files at their addresses. This very file has not been on a board yet, so reports are welcome.
- The antenna on the U.FL connector, on that board: at the frequency where it stood out most, the level was 13 dB (2.4 GHz), 25 dB (1.9 GHz) and 27 dB (2.1 GHz) higher than with the switch released.
- `observatory/server.py` on that board, first 8 minutes: Bluetooth LE packets, the MIB of an LTE tower, and Direct to Cell signals in 6 of 10 looks, one of them with SIB1.

## What "receive only" means here
- No command transmits. There is no frame-sending code in the image: `scripts/firmware_tx_audit.py` disassembles it and fails if there is.
- `TXAUDIT` answers `rx_only=1 boot_cal_tones=N after_boot_blocked=M`. The observatory reads it before and after every recording and stops for good if `M` is not 0.
- **The limit:** Espressif's closed PHY library calibrates itself at every boot and makes a few dozen short test tones inside the chip while doing so (45 to 77 seen), as in every ESP-IDF image that uses the radio. If you need silence even then, cover the antenna port during boot.
- A command of our own test version switched the antenna port in a pattern (backscatter). That is not a transmitter, but it does put a modulated reflection on the air, so it is not in this release.

## Commands
Text lines over USB. Everything is described in the headers: `fs_ext.h` (`FSID TEMP TXAUDIT PLLD ANT TB`), `p3a_ext.h` (`PF PL PB PN SY RR RW CC P3ID`; `P3ID` wants a number after it, as in `P3ID 0`). `RW` writes only in the synthesiser and clock blocks.

The `ANT` command drives GPIO3 and GPIO14, the antenna switch of the Seeed XIAO ESP32-C6. On another C6 board, remove `fs_antenna()` or adapt the pins.
