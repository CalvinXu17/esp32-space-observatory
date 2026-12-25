# Synthetic recordings

**Nothing here was received from the air.** `make_samples.py` computes every file from the public standards, with test identities: network 001-01, invented cells, dates in 2030, a board with a clock error of 2.5 ppm.

| File | Content |
|---|---|
| `d2c_1997.bin` | three LTE cells of two satellites on 1992.5 MHz with Doppler, 10.9 s |
| `lte_2140.bin` | one LTE tower, 10 MHz wide |
| `nr_2140.bin` | one 5G cell with MIB and SIB1 |
| `ble_2404.bin` | 24 test packets, maker number FFFF |
| `sdars_2333.bin` | two QPSK carriers in the format of satellite radio, random symbols |
| `demo_feed.jsonl` | what the real receiver program made of such signals in six rounds; `server.py --demo` replays it |

Why no real ones: a recording gives away where it was made. Area codes and cell numbers do so directly, Doppler and time do so through `positioning/blind_geo.py`. **Do not publish recordings from your home.**

Format: per snapshot the letter `F`, a 32-bit length, the host time as a double, then the `FSB1` frame of the firmware: 52-byte header, 16,380 bytes (low half I, high half Q, 4-bit signed, spectrum mirrored), CRC-32.

Rebuild: `python3 make_samples.py` (NumPy, a few seconds), and `python3 ../tests/test_live_path.py 6 --save demo_feed.jsonl`.
