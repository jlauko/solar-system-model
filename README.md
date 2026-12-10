# Solar system model

A browser-based, interactive 3D model of the solar system. It shows the planets, dwarf planets and well-known comets at their positions for a chosen date. You can rotate, flip and zoom the view.

## Run it

Open `index.html` in any modern browser. No build step is needed; Three.js is loaded from a CDN.

## Data

- Planets: JPL approximate Keplerian elements (Standish, valid 1800 to 2050).
- Dwarf planets and comets: osculating elements from the JPL Small-Body Database, propagated as two-body orbits.

## Planned

- Human probes and space telescopes, with positions pulled monthly from JPL Horizons into static JSON by a build script.
