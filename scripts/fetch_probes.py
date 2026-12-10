#!/usr/bin/env python3
"""Fetch spacecraft positions from JPL Horizons and write data/probes.json.

The page (index.html) loads that file and interpolates between samples, so
visitors never call Horizons themselves. Run monthly by
.github/workflows/update-probes.yml; can also be run by hand:

    python3 scripts/fetch_probes.py

Only the Python standard library is used.

Method: for each spacecraft, find the span Horizons covers (inside the window
below), download daily heliocentric ecliptic J2000 state vectors in AU and
AU/day, then keep only the samples needed so that cubic Hermite interpolation
(position + velocity) reproduces every daily point to within a small tolerance.
If a spacecraft fails, its entry from the previous file is kept.
"""
import datetime as dt
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request

API = "https://ssd.jpl.nasa.gov/api/horizons.api"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "probes.json")

# Latest date to fetch. Several trajectories (Voyager, Pioneer, Gaia) are
# predicted far ahead; this keeps the file small.
WINDOW_START = dt.date(1972, 1, 1)
WINDOW_STOP = dt.date(2060, 1, 1)
CHUNK_YEARS = 8          # days per request stays well under Horizons' output cap
MAX_GAP = 90             # never drop more than this many days between samples
TOL = 2e-5               # AU of interpolation error allowed, scaled by max(1, r)

# kind: "probe" or "telescope". note: short "why it matters" line for the panel.
CRAFT = [
    ("-31", "Voyager 1", "probe", "Farthest human-made object, in interstellar space"),
    ("-32", "Voyager 2", "probe", "In interstellar space; the only visitor to Uranus and Neptune"),
    ("-98", "New Horizons", "probe", "Flew past Pluto in 2015 and Arrokoth in 2019; now in the Kuiper Belt"),
    ("-96", "Parker Solar Probe", "probe", "Closest approach to the Sun of any spacecraft"),
    ("-61", "Juno", "probe", "Jupiter orbiter since 2016"),
    ("-159", "Europa Clipper", "probe", "On its way to Jupiter's moon Europa"),
    ("-28", "JUICE", "probe", "On its way to Jupiter's icy moons, arriving July 2031"),
    ("-49", "Lucy", "probe", "Touring the Trojan asteroids that share Jupiter's orbit"),
    ("-255", "Psyche", "probe", "On its way to the metal-rich asteroid Psyche"),
    ("-121", "BepiColombo", "probe", "European-Japanese mission to Mercury"),
    ("-144", "Solar Orbiter", "probe", "Studies the Sun from a tilted orbit"),
    ("-64", "OSIRIS-APEX", "probe", "Returned Bennu samples in 2023; heading to asteroid Apophis"),
    ("-91", "Hera", "probe", "Surveying the Didymos asteroid pair after NASA's DART impact"),
    ("-23", "Pioneer 10", "probe", "First probe to Jupiter; silent since 2003, path is predicted"),
    ("-24", "Pioneer 11", "probe", "First probe to Saturn; silent since 1995, path is predicted"),
    ("-82", "Cassini", "probe", "Orbited Saturn from 2004 until its final plunge in 2017"),
    ("-77", "Galileo", "probe", "Orbited Jupiter from 1995 to 2003"),
    ("-226", "Rosetta", "probe", "Orbited comet 67P from 2014 to 2016"),
    ("-203", "Dawn", "probe", "Orbited Vesta, then dwarf planet Ceres"),
    ("-170", "James Webb Space Telescope", "telescope", "Infrared observatory near the Sun-Earth L2 point"),
    ("-211", "Nancy Grace Roman Space Telescope", "telescope", "Wide-field observatory bound for the Sun-Earth L2 point"),
    ("-680", "Euclid", "telescope", "Maps dark matter and dark energy from the Sun-Earth L2 point"),
    ("-139479", "Gaia", "telescope", "Mapped two billion stars from L2; retired 2025"),
    ("-21", "SOHO", "telescope", "Watches the Sun from the Sun-Earth L1 point"),
    ("-79", "Spitzer", "telescope", "Infrared telescope trailing Earth around the Sun; retired 2020"),
    ("-227", "Kepler", "telescope", "Planet-hunting telescope trailing Earth; retired 2018"),
]

MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
NO_EPH = re.compile(r"No ephemeris for target.*?(prior to|after)\s+A\.D\.\s+(\d{4})-([A-Z]{3})-(\d{2})", re.S)


def query(cid, start, stop, step):
    params = {
        "format": "json", "COMMAND": f"'{cid}'", "OBJ_DATA": "NO", "MAKE_EPHEM": "YES",
        "EPHEM_TYPE": "VECTORS", "CENTER": "'500@10'", "REF_PLANE": "ECLIPTIC", "REF_SYSTEM": "ICRF",
        "VEC_TABLE": "2", "OUT_UNITS": "AU-D", "CSV_FORMAT": "YES", "VEC_LABELS": "NO",
        "START_TIME": f"'{start.isoformat()}'", "STOP_TIME": f"'{stop.isoformat()}'", "STEP_SIZE": f"'{step}'",
    }
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                body = json.load(r)
            break
        except Exception as e:  # network hiccup or 503 when busy
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))
    if "error" in body:
        return body["error"]
    return body.get("result", "")


def parse(text):
    """Rows of [jd, x, y, z, vx, vy, vz] from a CSV vector table, or None."""
    if "$$SOE" not in text:
        return None
    rows = []
    for line in text.split("$$SOE", 1)[1].split("$$EOE", 1)[0].strip().splitlines():
        f = [s.strip() for s in line.split(",")]
        if len(f) < 8:
            continue
        rows.append([float(f[0])] + [float(x) for x in f[2:8]])
    return rows


def coverage(cid):
    """Find [start, stop] dates Horizons covers for this craft, within the window."""
    start, stop = WINDOW_START, WINDOW_STOP
    steps = ["3650d", "365d", "30d", "1d"]
    for _ in range(10):
        text = query(cid, start, stop, steps[0])
        if parse(text) is not None:
            return start, stop
        if "STEP_SIZE too big" in text and len(steps) > 1:
            steps.pop(0)  # short missions: span is under one step
            continue
        m = NO_EPH.search(text)
        if not m:
            raise RuntimeError(text.strip()[:400])
        d = dt.date(int(m.group(2)), MONTHS[m.group(3)], int(m.group(4)))
        if m.group(1) == "prior to":
            start = d + dt.timedelta(days=1)
        else:
            stop = d - dt.timedelta(days=1)
        if stop <= start:
            raise RuntimeError("no coverage inside the window")
    raise RuntimeError("could not settle coverage span")


def hermite(a, b, t):
    """Cubic Hermite position at JD t between samples a and b."""
    h = b[0] - a[0]
    s = (t - a[0]) / h
    h00, h10, h01, h11 = 2*s**3 - 3*s**2 + 1, s**3 - 2*s**2 + s, -2*s**3 + 3*s**2, s**3 - s**2
    return [h00*a[1+k] + h10*h*a[4+k] + h01*b[1+k] + h11*h*b[4+k] for k in range(3)]


def thin(rows):
    keep = [0]
    i = 0
    n = len(rows)
    while i < n - 1:
        best = i + 1
        for j in range(i + 2, min(n, i + MAX_GAP + 1)):
            ok = True
            for m in range(i + 1, j):
                p = hermite(rows[i], rows[j], rows[m][0])
                r = math.hypot(*rows[m][1:4])
                if math.dist(p, rows[m][1:4]) > TOL * max(1.0, r):
                    ok = False
                    break
            if not ok:
                break
            best = j
        keep.append(best)
        i = best
    return [rows[k] for k in keep]


def fetch(cid):
    start, stop = coverage(cid)
    # whole days only, so sample times are exact JD x.5 values
    rows = []
    a = start
    while a <= stop:
        b = min(stop, dt.date(a.year + CHUNK_YEARS, a.month, 1))
        part = parse(query(cid, a, b, "1d"))
        if part is None:
            raise RuntimeError(f"no data for {a}..{b}")
        if rows and part and part[0][0] <= rows[-1][0]:
            part = [p for p in part if p[0] > rows[-1][0]]
        rows += part
        a = b + dt.timedelta(days=1)
        time.sleep(1)
    return thin(rows)


def pack(cid, name, kind, note, rows):
    t0 = rows[0][0]
    return {
        "id": cid, "name": name, "kind": kind, "note": note, "t0": t0,
        "d": [round(r[0] - t0) for r in rows],
        "p": [round(x, 7) for r in rows for x in r[1:4]],
        "v": [round(x, 9) for r in rows for x in r[4:7]],
    }


def main():
    try:
        with open(OUT) as f:
            old = {c["id"]: c for c in json.load(f).get("craft", [])}
    except (OSError, ValueError):
        old = {}
    out, failed = [], []
    for cid, name, kind, note in CRAFT:
        try:
            rows = fetch(cid)
            out.append(pack(cid, name, kind, note, rows))
            print(f"{name:36s} {len(rows):6d} samples  "
                  f"JD {rows[0][0]:.1f}..{rows[-1][0]:.1f}", flush=True)
        except Exception as e:
            failed.append(name)
            msg = " ".join(str(e).split())[:300]
            print(f"{name:36s} FAILED: {msg}", file=sys.stderr, flush=True)
            if os.environ.get("GITHUB_ACTIONS"):
                print(f"::warning title={name} failed::{msg}", flush=True)
            if cid in old:
                out.append(old[cid])
    if not out:
        sys.exit("nothing fetched")
    data = {
        "source": "JPL Horizons (ssd.jpl.nasa.gov), heliocentric ecliptic J2000, AU and AU/day, TDB",
        "fetched": dt.date.today().isoformat(),
        "format": "per craft: t0 = JD of first sample, d = day offsets, p = x,y,z triples, v = vx,vy,vz triples",
        "craft": out,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"wrote {OUT}: {len(out)} craft, {os.path.getsize(OUT)//1024} KB"
          + (f"; failed: {', '.join(failed)}" if failed else ""))
    # fail the run only if most craft failed (e.g. Horizons is down)
    if len(failed) > len(CRAFT) // 2:
        sys.exit(1)


if __name__ == "__main__":
    main()
