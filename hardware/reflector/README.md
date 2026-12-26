# Mesh reflector, fixed 45 mm: v2, the pipe-socket frame

**Optional external hardware required:** 3D printer, stainless-steel mesh. **Status: v2 is checked in CAD and in the slicer, but not printed yet.** The first version was printed, assembled and measured live (`+1.69` to `+2.83 dB` on 2.33 GHz GEO satellite radio, `-1.2` to `-1.8 dB` room floor; full table in [`docs/window-reflector.md`](../../docs/window-reflector.md)). v2 keeps the mesh size, the opening and the 45 mm distance.

One piece of stainless-steel wire mesh (openings of 3 mm or less, 1/50 of the wavelength), 280 x 400 mm open area, held 45 mm behind an antenna sticker on a window. Behind means on the room side: it should reflect the sky back into the sticker and shield it from the room. Only two feet touch the glass. Top and bottom stay open (265 x 38.7 mm) for the board, the coax and the USB cable.

![Room side: screws in the upper half, zip ties in the lower half](renders/01_assembled_room_side.png)

## What v2 changes
| Trouble when v1 was printed and built | v2 |
|---|---|
| Dovetails were very hard to push together | Straight spigots slide into sockets like a pipe, with 0.30 mm of air on every side and a 1.5 mm x 45° nose |
| Blind M2 insert holes: inserts and screws did not fit, longer screws hit the bottom | Open 3.4 mm holes all the way through, with M3 nut pockets behind them. No inserts, no soldering iron |
| It ended up held by zip ties | Every fastening point also has two zip-tie slots, so the whole frame can be built with ties alone |
| Many thin struts: flimsy and slow to print well | Solid beams, no lattice |
| Sun through the glass overheated the board | A clip-on sun shade |

## Print
| Folder | Content |
|---|---|
| `3mf/` | two plates for a 256 x 256 mm bed. Shapes only: choose your own printer and filament profile |
| `stl/` | 9 parts, turned for printing. **Print two of each, and one `sun_shade`** |
| `cad/` | `build_window_mesh_frame.py`: parametric source (build123d). `verify_geometry.py` writes `geometry_report.json`. `render_views.py` makes the pictures |
| `renders/` | pictures of the frame, the joints and the plates |

PETG, 0.2 mm layers, 3 walls, 15 % infill, **supports off**. Leave the parts turned as they are.

| Plate | Bambu Studio, P1S, 0.4 mm nozzle, PETG | |
|---|---|---|
| 1: sides and two bars | 255 g | 6 h 50 min |
| 2: edge guard, two bars, sun shade | 93 g | 3 h 11 min |

White or another light colour stays cooler in the sun. PLA creeps in a sunny window, and PETG softens at about 70 to 80 °C.

**Short of time?** Print one `B1_bar_right` and one `B2_bar_left` first and slide them together. If your printer makes that joint too tight, raise `fit` in the source.

## Also needed
- Mesh 298 x 418 mm, one piece from a 30 cm roll (for example 12-mesh with 0.3 mm wire).
- Two strips of double-sided mounting tape, 25 mm wide and 1 mm thick.
- **Either** 26 M3 screws of any length from 8 to 25 mm, plus two of 20 or 25 mm for the side joints, and 28 M3 nuts (5.5 mm across flats). **Or** 28 zip ties up to 3.6 mm wide. Mixing is fine.

**Safety:** cut mesh is razor sharp and the clippings fly. Gloves and eye protection for every step with bare mesh; the edge guard covers the wire ends afterwards. Keep clippings away from powered boards. A falling frame can hurt somebody: the printed parts weigh about 350 g, more than twice as much as v1. Check the rating of your tape.

## Build
Two parts with the same name are the same part: one goes in as drawn, the other turned half a turn.

1. **Sides.** Slide the spigot of an `S2_side_lower` into an `S1_side_upper`. Lock it with a 20 or 25 mm screw from the outside and a nut in the pocket inside, or with a zip tie through the two slots. Make two.
2. **Bars.** Slide a `B1_bar_right` into a `B2_bar_left`. Make two.
3. **Frame.** Lay both sides with the feet down and push the ends of the bars into the corner sockets.
4. **Mesh.** Press the nuts into the pockets from behind; a strip of tape holds a loose one. Lay the mesh on the frame with the same margin on all four sides, 9 mm past the opening. A few bits of thin tape keep it there.
5. **Edge guard.** Lay the strips on top, grooved side towards the mesh: `T1` and `T2` at the top and the bottom, `T3` and `T4` at the sides. Put in every screw or tie loosely, then tighten, the middle of each side first. These fasteners also lock the bar joints and the corners. Run a gloved finger around: no wire end may be reachable.
6. **Before you tape it,** hold it in place and compare a steady signal with and without it, for example the satellite radio carriers. If it does not help there, tape will not change that.
7. Tape the two feet to clean glass.

![The bar joint, seen from the glass side](renders/03_bar_joint_open.png)

## Sun shade
The sun comes through the glass, so the shade goes **between the glass and the board**. The flat side faces the window. The board (a 21 x 17.8 mm XIAO fits) sits behind it on two rails, held by a zip tie that runs through the rails. Air can rise through the open top and bottom.

Tape it to the glass with two narrow strips along its long edges, or tie it to the outside of a side: the slots in its wall line up with the pair in the frame. Keep it off the antenna sticker. Print it in white. How many degrees it saves has not been measured, so keep the thermal pause of the board switched on.

![Sun shade tied to the side](renders/08_sun_shade.png)

## Why 45 mm
A flat reflector works best at a quarter wave divided by the cosine of the arrival angle. This leaves out the window glass.

| Angle from straight on | 1992.5 MHz | 2332 MHz |
|---|---|---|
| 0° | 37.6 mm | 32.1 mm |
| 35° | 45.9 mm | 39.2 mm |
| 45° | 53.2 mm | 45.5 mm |

The frame is 44.5 mm deep. With 1.0 mm of tape and a 0.5 mm sticker, the mesh sits 45.0 mm from the sticker. Change `stand` in the source for another distance.

Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only
