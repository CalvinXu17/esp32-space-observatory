# 45 mm flat window-mesh reflector (measured)

A flat sheet of stainless-steel 12-mesh (`280 x 400 mm` open area, `1.8 mm` aperture, `0.3 mm` wire — less than 1/50 wavelength at 2.3 GHz) mounted `45 mm` behind a window-taped 2.4 GHz FPC sticker antenna on the room side. It reflects skyward RF back onto the sticker in phase while shielding the antenna from indoor room noise.

The printable two-plate frame (`0 g` supports, ~150 g PETG, ~5.3 h) and parametric `build123d` source are in [`hardware/reflector/`](../hardware/reflector/README.md). Only the left and right vertical feet (`25.4 mm` wide) tape to the glass; top and bottom remain completely open (`259 x 38 mm` clear tunnel) so the board, coax, and USB cable pass through without pinching.

## Why 45 mm
For an incoming wave at off-normal angle $\theta$, a flat reflector adds in phase when the two-way path equals half a wavelength:

$$d = \frac{\lambda}{4 \cos \theta}$$

| Off-normal angle $\theta$ | 1992.5 MHz (Starlink D2C) | 2335 MHz (GEO satellite radio) |
|---|---|---|
| 0° | 37.6 mm | 32.1 mm |
| 35° | 45.9 mm | 39.2 mm |
| 45° | 53.2 mm | 45.4 mm |

The frame prints at `44.5 mm` foot-to-mesh ledge; adding `1.0 mm` double-sided mounting tape minus ~`0.5 mm` sticker thickness puts the mesh right at **`45.0 mm`**, placing the constructive peak near `44°` off-normal at `2.33 GHz` and `~34°` at `1.99 GHz`.

## Live before-vs-after measurements (2.6 h soak)
Measured over the air on a single XIAO ESP32-C6 + 3M FPC sticker behind a standard glass window (receive only, no LNA). Baseline: 70 minutes immediately before installation (`52` sweeps per band, `104` Starlink dwells). Post-install: 2.6 hours hands-off after installation (`113` sweeps per band, `224` Starlink dwells).

### 1. Stationary GEO satellite radio (`2320–2345 MHz` — zero orbital motion)
Stationary geostationary carriers paired with the board's RF-switch-released hardware control (`ANT 2`) give a clean A/B check without pass-geometry drift:

| Carrier / Control | Before (median, `n = 52`) | After (median, `n = 113`) | Change | Power factor |
|---|---:|---:|---:|---:|
| GEO TDM carrier, `2335.3 MHz` | `+3.74 dB` | **`+7.24 dB`** | **`+3.51 dB`** | `2.24x` |
| GEO TDM carrier, `2342.2 MHz` | `+2.03 dB` | **`+5.06 dB`** | **`+3.03 dB`** | `2.01x` |
| GEO TDM carrier, `2330.2 MHz` | `+6.72 dB` | **`+8.67 dB`** | **`+1.95 dB`** | `1.57x` |
| Quiet band floor (`ANT 1`) | `71.13 dB` | `71.00 dB` | `-0.13 dB` | — |
| **Switch-released control (`ANT 2`)** | `68.10 dB` | `68.06 dB` | **`-0.05 dB`** | flat control |

The internal `ANT 2` hardware control stayed flat within `0.05 dB` across the entire 2.6-hour soak (for reference, an ideal short dipole over an infinite flat reflector reaches up to ~`+4.8 dB` at `45 mm`, `2335 MHz`, `45°` off-normal, and `+3 dB` is only the hemisphere average).

### 2. Room-side noise floor shielding (`1.9–2.7 GHz`)
Because the mesh sits between the sticker and the room, indoor wideband noise and spurs dropped while `ANT 2` hardware controls stayed within `±0.10 dB`:

| Band | Ambient floor change (`ANT 1`) | External excess change | `ANT 2` control change |
|---|---:|---:|---:|
| `1930–1990 MHz` (PCS) | `-0.80 dB` | `+0.10 dB` | `-0.10 dB` |
| `2110–2180 MHz` (AWS) | **`-1.30 dB`** | **`+3.40 dB`** | `+0.00 dB` |
| `2200–2290 MHz` (S-band) | **`-2.80 dB`** | `+3.75 dB` | `-0.10 dB` |
| `2496–2690 MHz` (Band 41) | **`-1.30 dB`** | `+0.25 dB` | `+0.00 dB` |

### 3. Starlink Direct to Cell (`1992.5 MHz` LEO)
| Metric | Before (`104` dwells) | After (`224` dwells) | Change |
|---|---:|---:|---:|
| Median carrier excess | `+1.45 dB` | **`+1.76 dB`** | `+0.31 dB` |
| Cell detections / dwell | `2.59` | **`3.25`** | **`+25.5%`** |
| `SIB1` decodes / dwell | `1.99` | **`2.54`** | **`+27.6%`** |
| Median `MIB` σ | `18.3` | **`20.1`** | `+9.8%` |

## Limits and safety
- **One window, one 2.6-hour soak.** LEO Starlink pass statistics include constellation geometry variation; the stationary GEO carriers (`+1.95` to `+3.51 dB`) and flat `ANT 2` control (`-0.05 dB`) are the primary proof of reflector gain.
- **No solar focus risk:** a flat mesh sheet does not focus sunlight (unlike a parabolic dish).
- **Cut wire safety:** cut stainless-steel wire mesh is razor sharp — wear gloves and eye protection when cutting and clamping it into the edge-guard trim strips, and keep wire clippings away from powered electronics.
- **Interior mounting only:** mount strictly on the inside of the glass, well clear of any exterior overhead power lines.
