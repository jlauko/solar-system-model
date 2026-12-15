# Solar system model

A browser-based, interactive 3D model of the solar system. It shows the planets, dwarf planets, well-known comets, notable asteroids and the asteroid belt, major moons, the Kuiper belt and spacecraft at their positions for a chosen date. You can rotate, flip and zoom the view. A scale switch zooms out to the star systems within 25 light-years and the Oort cloud ("Nearest stars"), and to the Milky Way and the Local Group ("Galaxy").

A search box at the top of the side panel finds any object in the model by name or catalogue number (for example Io, Voyager 1, Sirius, M42 or NGC 3372), switches to the right view, flies to it and rings it. Press `/` to jump to it.

"Your sky" draws a cone from Earth over the part of the sky you can see from a latitude and longitude you enter (or your browser's location), at the model's date and your local time, and lists what is in it. The location is stored only in the browser's local storage.

## Run it

Open `index.html` in any modern browser, or visit https://jlauko.github.io/solar-system-model/. No build step is needed; Three.js is loaded from a CDN.

## Data

- Planets: JPL approximate Keplerian elements (Standish, valid 1800 to 2050).
- Dwarf planets and comets: osculating elements from the JPL Small-Body Database, propagated as two-body orbits.
- Nearest stars: positions and distances from Wikipedia's List of nearest stars (Gaia and RECONS data), stored in `STARS` in `index.html`.
- Galaxy view: real directions and distances for the galactic centre, well-known nebulae and clusters inside and outside Messier's catalogue (such as the Carina Nebula, NGC 3372), and the nearest galaxies (`GAL` in `index.html`), plus all 110 Messier objects (`MESSIER`); the Milky Way's disc and arms are an illustration.
- Notable asteroids (`ASTEROIDS` in `index.html`): osculating elements from the JPL Small-Body Database (Bennu's from JPL Horizons), two-body orbits; an asteroid's orbit is drawn only when it is selected.
- Selecting a body draws its orbit (or a probe's path) brighter and wider, using the three.js fat-line add-on; the selected orbit shows even with Orbits switched off. Diameters (`SIZE` in `index.html`) come from NASA/JPL fact sheets; planets are equatorial, comet values are nucleus estimates.
- Asteroid belt, Jupiter Trojans and Kuiper belt: representative points with the belt's real layout, not real objects.
- Spacecraft and space telescopes: daily state vectors from JPL Horizons, saved in `data/probes.json` and interpolated in the browser. `scripts/fetch_probes.py` builds that file (Python standard library only); the "Update spacecraft positions" GitHub Action runs it on the 1st of each month and commits any change. To add a spacecraft, add a line to `CRAFT` in the script with its Horizons ID.

The page loads `data/probes.json` with `fetch`, so open it through a web server (for example `python3 -m http.server`) rather than as a local file if you want the spacecraft to appear.
