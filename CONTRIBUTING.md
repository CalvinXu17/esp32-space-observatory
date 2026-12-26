# Contributing

Reports from other places, boards and antennas help most. Useful to know: which chip and board, which antenna, indoors or outdoors, what was decoded, and the band levels with the antenna and with the switch released. **Leave out coordinates, cell numbers, area codes and raw recordings** ([why](docs/POSITIONING.md)).

Before a pull request:
```bash
scripts/test_repo.sh         # a few minutes, no hardware needed
```
- **Receive only.** See [SECURITY.md](SECURITY.md).
- **A claim needs a control.** A decoder that finds something must also find nothing with the wrong sequence, a wrong cell ID, or the antenna switched off. Say what was measured, what was calculated and what is a guess.
- **No real recordings.** Extend `samples/make_samples.py` instead.
- Keep it small: C11 and Python, no new dependencies without a reason.
- Contributions are under the licence of the file they change ([NOTICE.md](NOTICE.md)). By contributing you confirm that you may license them so.

Wanted: first runs of `sdio-sdr/` on real wires, first runs of `addons/flipper/` on a real Flipper Zero, a flashed build of `decoders/onchip/`, a measured reflector, antenna switch support for other C6 boards.
