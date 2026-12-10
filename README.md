# Solar system model

A browser-based, interactive 3D model of the solar system. It shows the planets, dwarf planets and well-known comets at their positions for a chosen date. You can rotate, flip and zoom the view.

## Run it

Open `index.html` in any modern browser, or visit https://jlauko.github.io/solar-system-model/. No build step is needed; Three.js is loaded from a CDN.

## Data

- Planets: JPL approximate Keplerian elements (Standish, valid 1800 to 2050).
- Dwarf planets and comets: osculating elements from the JPL Small-Body Database, propagated as two-body orbits.
- Spacecraft and space telescopes: daily state vectors from JPL Horizons, saved in `data/probes.json` and interpolated in the browser. `scripts/fetch_probes.py` builds that file (Python standard library only); the "Update spacecraft positions" GitHub Action runs it on the 1st of each month and commits any change. To add a spacecraft, add a line to `CRAFT` in the script with its Horizons ID.

The page loads `data/probes.json` with `fetch`, so open it through a web server (for example `python3 -m http.server`) rather than as a local file if you want the spacecraft to appear.
