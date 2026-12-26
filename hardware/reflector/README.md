# Mesh reflector, fixed 45 mm

**Optional external hardware required:** 3D printer, stainless-steel mesh. **Status: printed, assembled, and measured live** (`+1.69` to `+2.83 dB` on 2.33 GHz GEO satellite radio, `-1.2` to `-1.8 dB` room floor, `+9%` to `+14%` Starlink per-dwell metrics across different hours of the day; full 13 h 45 min before/after table in [`docs/window-reflector.md`](../../docs/window-reflector.md)).

One piece of stainless-steel wire mesh (openings of 3 mm or less, 1/50 of the wavelength), 280 x 400 mm open area, held 45 mm behind an antenna sticker on a window. Behind means on the room side: it should reflect the sky back into the sticker and shield it from the room. Only two feet touch the glass.

| Folder | Content |
|---|---|
| `3mf/` | two plates for a 256 x 256 mm bed. Shapes only: choose your own printer and filament profile |
| `stl/` | 8 parts, turned for printing, **print two of each** |
| `cad/build_window_mesh_frame.py` | parametric source (build123d); `geometry_report.json`: results of the CAD checks |

**Print:** PETG, 0.2 mm layers, 3 walls, 4 top and bottom layers, 20 % infill, no supports. About 150 g and 5.5 hours. PLA creeps in a sunny window.

**Also needed:** 20 M2 heat-set inserts (at most 5 mm long), 20 M2 x 6 mm screws with washers, mesh 298 x 418 mm, two strips of 25 mm wide, 1 mm thick double-sided tape.

**Safety:** cut mesh is razor sharp and the clippings fly. Gloves and eye protection for every step with bare mesh; the edge guard covers the wire ends afterwards. Keep clippings away from powered boards. A falling frame can hurt somebody: check the rating of your tape.

## Build
1. Press one S1 and one S2 together until the dovetails click. Make two; they are the left and the right side.
2. Join B1 and B2. Make two and drop them into the notches at the corners.
3. Set the 20 inserts flush with a soldering iron at about 240 °C. Try one first; open the hole to 3.4 mm if it does not start straight.
4. Lay the mesh on the ledge inside the ring of screws. Lay the edge guard on top: corners T1 and T2 first, then T3 and T4.
5. Tighten all screws lightly, the middle of each side first. Run a gloved finger around: no wire end may be reachable.
6. **Before you tape it,** hold it in place and compare a steady signal with and without it, for example the satellite radio carriers. If it does not help there, tape will not change that.

## Why 45 mm
A flat reflector works best at a quarter wave divided by the cosine of the arrival angle. This leaves out the window glass.

| Angle from straight on | 1992.5 MHz | 2332 MHz |
|---|---|---|
| 0° | 37.6 mm | 32.1 mm |
| 35° | 45.9 mm | 39.2 mm |
| 45° | 53.2 mm | 45.5 mm |

Change `stand` in the source for another distance.
