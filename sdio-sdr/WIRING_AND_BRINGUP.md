# Wiring and bring-up

**Optional external hardware required.** None of these steps has been tried on hardware yet: check every wire yourself. The pin numbers come from the data sheets of the ESP32-C6, the XIAO board and the Raspberry Pi 5.

While this firmware is on the board, the observatory cannot use it. The undo is flashing the other firmware again.

## 1. Wires (everything unpowered)
XIAO seen from above, USB socket up, pins counted from the top.

| Signal | XIAO pin | Position | C6 | Pi 5 GPIO | Pi header pin | 10 kOhm to 3.3 V | 33 Ohm in series, close to |
|---|---|---|---|---|---|---|---|
| CLK | D8 | right, 6th | GPIO19 | GPIO22 | 15 | **no** | Pi |
| CMD | D10 | right, 4th | GPIO18 | GPIO23 | 16 | yes | Pi |
| DAT0 | D9 | right, 5th | GPIO20 | GPIO24 | 18 | yes | XIAO |
| DAT1 | D3 | left, 4th | GPIO21 | GPIO25 | 22 | yes | XIAO |
| DAT2 | D4 | left, 5th | GPIO22 | GPIO26 | 37 | yes | XIAO |
| DAT3 | D5 | left, 6th | GPIO23 | GPIO27 | 13 | yes | XIAO |
| GND | GND | right, 2nd | | GND | 14 and 20 | | |

- [ ] All wires equally long and under 10 cm. No breadboard.
- [ ] The five pull-ups end at **Pi header pin 17 (3.3 V)**.
- [ ] **Do not connect the XIAO's 3V3 or 5V pin to anything.** It gets its power from its own USB cable.
- [ ] With a meter: no short between neighbours, none from any signal to GND or 3.3 V.

Make sure that nothing else uses GPIO 22 to 27 of the Pi.

## 2. Build and flash the C6
ESP-IDF 5.5.6, target esp32c6:
```bash
. ~/esp/esp-idf/export.sh
cd sdio-sdr/c6_sdio_sdr
idf.py build
python3 ../../scripts/firmware_tx_audit.py build/c6_sdio_sdr.elf --allow-wifi-lib     # must end with PASS
idf.py -p /dev/ttyACM0 flash
```
Open a terminal on the board. The two zeros keep it from being reset:
```bash
python3 -m serial.tools.miniterm --dtr 0 --rts 0 /dev/ttyACM0 115200
```
Type `ID`, then `TXAUDIT`.

| Answer | Continue if |
|---|---|
| `ID {...}` | `frame_buffers` is 3 or more |
| `TXAUDIT ...` | `rx_only=1 wifi_mode=NULL` |

The USB cable may go to the Pi or to another computer.

## 3. Pi 5
Copy this repository to the Pi, build, and switch the SD controller on. The C6 must already have power.
```bash
cd sdio-sdr/pi5_sdio_driver
make                                       # module and reader, about 10 s
sudo dtoverlay sdio-pi5                    # until the next reboot
sudo dmesg | tail                          # "new ... SDIO card at address 0001"
sudo insmod c6_sdio_sdr.ko
cat /sys/class/misc/c6_sdr0/link/bus_clock_hz /sys/class/misc/c6_sdr0/link/bus_width
```
**Start slowly.** Find the bus number and set 10 MHz for the first run:
```bash
readlink -f /sys/bus/sdio/drivers/c6_sdio_sdr/mmc*      # shows mmcN
echo 10000000 | sudo tee /sys/kernel/debug/mmcN/clock   # put the number in place of N
```
The Pi's own Wi-Fi is also an SDIO device (`mmc1` today). Leave that one alone.

## 4. Part S: the link test
Start the reader on the Pi **first**, then the stream in the C6 terminal within a minute.

| | Pi | C6 terminal |
|---|---|---|
| Short, 10 MHz | `./c6_sdio_read -s 20 -r 3` | `MODE COUNTER`, `RUN` |
| Then 25 and 50 MHz | `./c6_sdio_read -s 20` | (still running) |
| **Part S** | `./c6_sdio_read -s 600 \| tee partS.json` | (still running) |

**Pass:** the last line says `"verdict":"PASS"` and the exit code is 0. That means: 10 minutes, at least 4.0 MB/s of payload, no hole in the 32-bit frame number, every counter value right, every CRC right. Anything else is a fail, also no data at all.

Any key in the C6 terminal ends the run. The chip then prints its own totals.

## 5. Live I/Q
```text
C6:  MODE IQ2M 4      or  MODE IQ2M 8
     FREQ 2437        1950 to 2850 MHz
     GAIN 70
     RUN
Pi:  ./c6_sdio_read -s 60 -o iq.c6s | tee run.json          (started before RUN)
     python3 -B c6_sdio_verify.py check iq.c6s --run run.json --min-seconds 60
     python3 -B c6_sdio_verify.py export iq.c6s mysignal    (SigMF, complex float; --type ci8 for the raw codes)
```
**Pass for Path A:** `-s 600` ends with `PASS` in both I/Q modes, in particular `"ring_break":0` and `"dropped_on_chip":0`. The export refuses a file with a fault.

A recording grows by 120 MB (4+4 bit) or 241 MB (8+8 bit) per minute.

## 6. If something fails
| What you see | Likely cause | Next step |
|---|---|---|
| No new SDIO card in `dmesg`, or error -110 | CMD, CLK or a pull-up; C6 without power | Check those wires. The Pi tries again by itself every second |
| Card found, `bus_width` 1 | DAT1 to DAT3 | Check those wires |
| `io_errors` or `bad_crc` rise | Signal quality | Lower the clock, shorten the wires, check the ground |
| Below 4 MB/s, no errors | Clock too low | `bus_clock_hz` must be 25 MHz or more |
| `"end":"no_data"` | No `RUN`, or the reader was too late | `cat /sys/class/misc/c6_sdr0/link/*` |
| `dropped_on_chip` | The Pi came too late | Stop other load; `echo 100 \| sudo tee /sys/module/c6_sdio_sdr/parameters/poll_us` |
| `ring_break` | The C6's CPU is too slow for the stream | Note the numbers of the `END` line. See "What could still go wrong" in `README.md` |
| `gain_changed` | The receiver did not keep the manual gain | Set `GAIN` again and restart |

## 7. Undo
**Pi, at once:**
```bash
sudo rmmod c6_sdio_sdr
sudo dtoverlay -r sdio-pi5
```
Nothing was installed. A reboot has the same effect. (If you put `dtoverlay=sdio-pi5` into `/boot/firmware/config.txt` to keep it, delete that line.)

**C6:** flash the observatory firmware again (`firmware/README.md`). The wires may stay on, but only while both boards have power.
