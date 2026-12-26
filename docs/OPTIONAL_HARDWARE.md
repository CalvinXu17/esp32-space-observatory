# Optional external hardware

The observatory needs one ESP32-C6 (or, with less, an ESP32-S3). Everything on this page is an extra. **Each section is optional and each needs external hardware**; nothing here is required, and nothing here makes the C6 itself hear more than its tuning range, 1.78 to 2.93 GHz.

How add-ons plug in: any program that prints JSON lines can feed the page.
```bash
your_program | python3 observatory/addon_pipe.py NAME       # one JSON object per line
ADDONS=NAME python3 observatory/server.py                   # or ADDONS in .env, several with commas
```

| Add-on | Unlocks | Why the C6 cannot | Status here |
|---|---|---|---|
| **RTL-SDR** (24 to 1766 MHz) | ADS-B aircraft 1090 MHz, Meteor-M weather pictures 137 MHz, FM 88 to 108 MHz, sensors 433 / 915 MHz | outside its synthesiser range | interface ready, use the usual programs |
| **Flipper Zero** or a CC1101 | bursts and levels around 315, 433, 868, 915 MHz | outside its range | interface ready, bring your own receive script |
| **Raspberry Pi 5 over SDIO** | 2 MS/s without gaps instead of 1 ms every 36 ms | USB of the C6 is too slow | written and simulated, **not yet run on hardware** |
| **Android or Linux tablet** | FM radio, GNSS, Wi-Fi survey with its own chips | different receivers | interface ready |
| **LNA with filter** | weaker cells and satellites | the noise figure and the missing input filter of the C6 | not measured here |
| **Mesh reflector** | +1.7 to +2.8 dB on 2.33 GHz GEO, -1.2 to -1.8 dB room floor, +9 to +14% Starlink per-dwell (uncontrolled time of day) | sticker antenna radiates both ways | printed & measured ([results](window-reflector.md)) |
| **External SDR and dish** | broadcast and satellite TV, Ku band, deep space | range, bandwidth, link budget | not part of this project |

## RTL-SDR
Optional external hardware required: RTL-SDR (about $30) and an antenna for the band.
- **Sensors:** `rtl_433 -F json | python3 observatory/addon_pipe.py rtlsdr`
- **Aircraft:** `readsb` or `dump1090` decode 1090 MHz. Send a line per aircraft from their JSON output, for example with `jq -c '.aircraft[] | {title: .flight, detail: "alt \(.alt_baro) ft", freq_mhz: 1090}'`.
- **Weather satellites:** Meteor-M sends pictures on 137 MHz (LRPT). `SatDump` decodes them. A V-dipole outdoors is enough. The NOAA APT satellites have been switched off, do not plan for them.
- **FM and AM:** any RTL-SDR program. AM and shortwave need a V4 or an upconverter.

An RTL-SDR cannot receive the 1992.5 MHz satellites: its range ends at 1766 MHz. The two complement each other.

## Flipper Zero, sub-GHz
Optional external hardware required. Use receive functions only and feed what they see through `addon_pipe.py flipper`. No Flipper firmware is part of this repository. Its CC1101 receives 300 to 348, 387 to 464 and 779 to 928 MHz.

## Raspberry Pi 5 over SDIO
Optional external hardware required: Pi 5, six wires under 10 cm, five 10 kOhm and six 33 Ohm resistors. See [`sdio-sdr/`](../sdio-sdr/README.md). It uses its own firmware, so this board is then not available to the observatory page. The recordings export to SigMF.

## Tablet or phone
Optional external hardware required. Many tablets have an FM receiver, a GNSS chip and passive Wi-Fi scanning. A script on the tablet that writes JSON lines over SSH into `addon_pipe.py tablet` is all it takes. Leave out network names and addresses.

## LNA and filter
Optional external hardware required: an LNA for 1.8 to 2.7 GHz, a U.FL adapter, and **a band filter in front of it**. The C6 has no filter before its mixer: a strong Wi-Fi access point raises the noise 40 MHz away by up to 18 dB, and an LNA without a filter makes that worse. Power the LNA from its own supply. Many LNA boards for this band are front ends with a transmit path: use a pure receive amplifier.

## Reflector
Optional external hardware required: a 3D printer and stainless-steel mesh. See [`hardware/reflector/`](../hardware/reflector/README.md).

## Out of reach for the C6, with any antenna
- **Below 1.78 GHz and between 2.93 and 5.33 GHz:** GPS, Iridium, ADS-B, weather satellites at 1.7 GHz, C-band. An external mixer could shift them in; none is part of this project.
- **Starlink's internet downlink at 10.7 to 12.7 GHz.** What the C6 receives is the Direct to Cell service on 1992.5 MHz, an LTE signal made for ordinary phones. That is why it works at all.
- **VLF and AM** would need the ADC pins of an ESP32, not its radio. Not included.
