"""settings.py: one place for all settings. Order: built-in defaults, config.json, .env, environment. Pure standard library.
Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only"""
import json, os, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULTS = dict(
    LAT=0.0, LON=0.0, ALT_KM=0.0,            # where the antenna is. Stays on this computer
    SERIAL_PORT="/dev/ttyACM0", ANTENNA=1,   # ANTENNA: 1 external connector, 0 ceramic antenna on the board; only for boards with an antenna switch
    CLOCK_PPM="", MAX_DIE_C="",              # CLOCK_PPM: crystal error of the board; empty = measure it on an LTE tower. MAX_DIE_C: pause at this chip temperature; empty = 53 for the C6, 68 for the S3
    HTTP_HOST="127.0.0.1", HTTP_PORT=8080, DATA_DIR="data",
    ADDONS="",                               # optional external hardware, for example "rtlsdr,flipper" (docs/OPTIONAL_HARDWARE.md)
    AGGREGATOR_URL="", AGGREGATOR_TOKEN="",  # empty = this station reports to nobody
    SHARE_LOCATION_PRECISION="grid",         # grid: centre of a 0.5 degree cell, coarse: 5 degrees, none: no location at all
    STATION_NAME="", NETWORK_VIEW_URL="")    # NETWORK_VIEW_URL: show the stations of a collector without reporting to it

NAMES = dict(OBSERVATORY_HOST="HTTP_HOST", OBSERVATORY_PORT="HTTP_PORT")      # the same settings under names that cannot be mistaken for those of another web server


def load(environ=os.environ, root=ROOT):
    s = dict(DEFAULTS); f = root / "config.json"; given = {}
    if f.exists(): given.update({NAMES.get(k, k): v for k, v in json.loads(f.read_text()).items() if not k.startswith("_")})
    if (root / ".env").exists():
        for line in (root / ".env").read_text().splitlines():
            line = line.strip()
            if line and line[0] != "#" and "=" in line: k, v = line.split("=", 1); given[NAMES.get(k.strip(), k.strip())] = v.split(" #")[0].strip().strip("\"'")
    unknown = set(given) - set(DEFAULTS)
    if unknown: raise SystemExit("unknown setting: " + ", ".join(sorted(unknown)))
    given.update({k: environ[k] for k in DEFAULTS if k in environ}); given.update({k: environ[n] for n, k in NAMES.items() if n in environ})
    for k, v in given.items():
        d = DEFAULTS[k]
        try: s[k] = type(d)(v) if not isinstance(d, str) else str(v)
        except ValueError: raise SystemExit("%s: %r is not a number" % (k, v)) from None
    if not (-90 <= s["LAT"] <= 90 and -180 <= s["LON"] <= 180): raise SystemExit("LAT is -90 to 90, LON is -180 to 180")
    if s["SHARE_LOCATION_PRECISION"] not in ("grid", "coarse", "none"): raise SystemExit("SHARE_LOCATION_PRECISION is grid, coarse or none")
    s["DATA_DIR"] = str((root / s["DATA_DIR"]).resolve()); return s
