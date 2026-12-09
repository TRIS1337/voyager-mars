# Voyager 1: One Light-Day Out — with a walkable Mars

A 3D solar system in the browser (three.js) built around Voyager 1 reaching one light-day from Earth.
The front page opens the **Mars Explorer**: the whole planet at 1:1 scale from NASA laser-altimeter (lidar) and USGS data,
which you can fly from orbit to the ground in a small ship and then walk as an astronaut, with no loading screens. From its
Solar System map (M) you can warp to the other planets, the Moon, and Voyager 1 and the other probes, and run the clock
from 1980 to 2100. The classic Voyager 1 view (light-day sphere, radio-signal animation) is still there at `voyager.html`.

## Mars Explorer (explorer/)

- **The whole planet, true scale.** A cube-sphere quadtree (6 faces, 32×32 chunks with skirts, down to ~1.3 m vertex spacing)
  is built by Web Workers from the MOLA grids, refined by the USGS MOLA-HRSC blended elevation model: 16 px/deg (~3.7 km)
  far away, 64 px/deg (~926 m) everywhere once you are closer, and 256 px/deg (~231 m) at the six sites, with bicubic
  sampling. Which grid a chunk uses depends only on its vertex spacing, so the finer data morphs in without popping, and
  the 64 px/deg tiles (15°×15°) and site crops are fetched only when you get near them.
- **Real colour, sharper.** The colour comes from the USGS Viking colour mosaic (MDIM 2.1): an 8k global map, a 45°
  window of 64 px/deg tiles that follows you, and the 256 px/deg crop when you are near a landing site. It was graded to
  the old map's overall colours (gain and offset per channel), so the planet keeps its look and gains detail. The old
  invented 1.8 km dark patches are gone; dark ground now comes only from the real map, and rock shows on steep slopes.
  Close up, the map's baked-in shadows (it was photographed in sunlight) are softened so they don't fight the real-time
  lighting of the 3D terrain.
  Olympus Mons is ~600 km wide and 21+ km high, and Valles Marineris is ~4,000 km long and up to 7+ km deep, both from the data.
- **Far render distance.** Rendering is camera-relative (floating origin, Float64 world positions) with a logarithmic depth buffer.
  Chunks are hidden by horizon culling and frustum culling, and a chunk's parent stays drawn until all four children are ready.
- **Detail you can walk on.** Below the data resolution, seeded procedural detail is a pure function of position, so nothing is stored.
  It covers gentle relief octaves, sand ripples, and rocks (boulders to 4 m, plus dense cobbles and pebbles within 70 m).
  No craters are invented: every crater you see is a real one in the MOLA data.
  The rocks are generated per ~40 m ground cell in the workers and drawn instanced.
  - No invented dune fields either (they were placed by noise, not data); the real dark sand regions show in the colour
    map. Steep walls show layered beds (thick ~120 m and thin ~8 m bands by true elevation).
  - Geomorphing: far from you each chunk slides into its parent's (and grandparent's) shape, so when the quadtree swaps
    detail levels the two already match and nothing pops.
  - Terrain height slider (right panel): 1× (true MOLA heights, the default) up to 4×, for looking only. The old planet
    stays on screen while the new one builds; the ship and astronaut keep their height above the ground.
  - Rare artifacts appear about once per 800 km²: a monolith, a ring of standing stones, buried ruins, or a derelict lander.
  - A "signal" readout points to the nearest one within 25 km.
- **Look.**
  - Physically based single-scattering dust atmosphere: a butterscotch sky with a blue halo round the sun, and aerial perspective on the ground.
  - Lighting: ACES filmic tone mapping with eye adaptation, measured Mars albedos, and an environment map of the sky.
  - Shadows in two sun cascades: a sharp 2048² one around you, and a wide one so cliffs and canyon walls throw shadows on the land.
    Soft (bilinear 3×3) edges, and a normal offset instead of a large depth bias, so shadows stay attached to whatever casts them.
  - Seen from orbit, the sand colour and fine strata fade out with distance, so far terrain does not break into dark spots.
  - The colour map was photographed from orbit through Mars' air, so it already holds the dust's dimming. The ground
    shader takes out the extra dimming our own sky would add again (more over low ground than over the volcano tops),
    so the planet from orbit matches the real photos: no glowing Olympus Mons, no overly dark Hellas.
  - Ground marks: footprints and dust puffs.
  - Bloom: the brightest parts of the frame (the sun, engine flames, hot metal, lamps) glow softly; B switches it off.
- **Sky and time.** Mars time comes from NASA's Mars24 algorithm: season (Ls), the sun's sub-solar point, and local solar time.
  - The stars and Milky Way turn about Mars' real celestial pole (IAU rotation elements).
  - Phobos and Deimos are drawn at true size and distance, and Phobos is eclipsed in Mars' shadow. Their orbital phase is approximate.
  - The planets are where they really are, as seen from Mars: Mercury, Venus, Earth with the Moon beside it, Jupiter, Saturn,
    Uranus and Neptune (JPL approximate orbital elements). Brightness follows distance and phase, so Earth is a blue
    evening or morning "star". Names and distances (AU) are shown next to the ones you can see; N switches the names.
    Check: the Sun's direction from these orbits agrees with the Mars24 sun model to 0.16°.
- **Ship.** "Kestrel", an original ~19 m one-seat racer (lifting-body hull, offset canopy, unequal wings, twin engines,
  worn paint and heat tiles), with Newtonian 6-DOF flight, fuel (refills when landed), entry glow, plasma trail and
  buffeting, and a landing score.
  - Flight assist holds you against gravity and turns Space/C into climb and sink rates.
  - Thin-air drag and entry heating are modelled.
  - To land, put the gear down and touch down below 7 m/s, or land like a plane: wheels down, level, sinking slower than
    4.5 m/s, at any ground speed up to 160 m/s. Then you roll out on the wheels: S brakes, A/D steer, W taxis, and
    Space (over 35 m/s) lifts off again.
  - Landing assist (K, or the button on the right): the flight computer looks ahead for flat strips of real ground
    (1.4 km long; slope, cross-slope and bumps measured from the loaded MOLA surface) and marks the best three on the
    ground. Press 1-3 (or click) to pick one. It then flies the approach by itself: down to a point 8 km out on the
    extended centreline (swinging round from the side if you come from the wrong end), along a 4.5° glide path
    through guide gates, gear down, a flare at 16 m, touchdown on the wheels, then rollout and braking to a stop. When
    it gets close it looks again with the finer terrain and nudges the strip if a better spot is next to it. Any flight
    key hands control back. Tested from 65 km up at Jezero: touchdown at 0.8 m/s sink, 2 m off the centreline,
    307 m rollout, score 93.
  - Landing gear (modelled in Blender): a tricycle on wheels. The nose leg (with a taxi light and torque link) swings aft
    into a bay between two clamshell doors; each main leg folds inboard into the wing root, its wheel lying flat in a
    well under a door. Sequence on G (1.25 s): doors open, legs swing down and the braces lock straight, then the main
    doors close behind them. The oleo struts compress 8 cm when the ship stands on them.
  - F glides between the chase and cockpit views (0.6 s; on foot, between over-the-shoulder and the helmet).
  - X matches velocity with the nearest body (Mars, or Phobos/Deimos when you are closer to them; with flight assist on it
    then holds station by that moon). Z is a plain brake to zero speed.
  - Detail parts are modelled in Blender (`tools/blender/build_kestrel.py` → `explorer/models/kestrel.glb`): blended wing
    roots, shoulder intakes, tail fins with hinged rudders, and exhausts with turbine blades and 18 nozzle petals each.
    They move: the petals flare open with thrust, the rudders follow the yaw rate, the igniter rings glow with the burn,
    and the canopy swings up on its rear hinge while the pilot is outside. Friends' ships animate from their own state.
    If the model file cannot load, simpler built-in parts are used.
  - Cockpit: the pilot sits in a tub cut into the hull (seat, side consoles, stick and throttle in gloved hands, boots on
    the pedals), with three live screens (attitude, flight, nav map), a head-up display on a combiner glass, a master
    caution light, g-load head sway, and free look with the right mouse button.
- **Astronaut.** A 1.8 m suit modelled in Blender (`tools/blender/build_astronaut.py` → `explorer/models/astronaut.glb`,
  ~54,000 triangles): hard upper torso with bearings at the shoulders, life-support pack with tanks, grille and antenna,
  chest unit with screen and lights, ridged hoses, helmet with a gold visor and two lamp pods, jointed gloves, lugged
  boots, and a woven-fabric normal map. Each part rides on its own bone (hips, torso, head, shoulders, elbows, wrists,
  hips, knees, ankles).
  - Animation: walk and run gaits from measured joint-angle curves (blended by speed), arms swinging against the legs,
    pelvis bob, sway and twist, and foot IK that plants each boot on the real ground. The jump has a crouch, push-off,
    a tuck in the air, a reach for the ground and a knee-bending landing; the arms stay out to the sides.
    The head turns toward where you look.
  - Helmet lamp (L): the right hand goes up to the helmet and clicks it; the lamp flickers as it strikes, warms from
    amber to white, and the beam (a soft visible cone at night) follows the helmet wherever you look.
- **Fly to the other planets (one continuous world).** M opens the Solar System map: a 3D map you can turn (drag) and
  zoom (wheel), with every planet and the Moon at its real position for the explorer's clock. Click a body (or press
  its number) and Enter / "Warp": the ship climbs out of the air if it is on Mars, turns toward the target, charges and
  jumps; streaks of light, a flash, and you drop out in orbit on the sunlit side, looking past the planet. The trip takes
  5-9 s whatever the distance (Mars to Earth is ~76× the speed of light, for fun, not physics). From there the
  minimap's Mars entry, or a landing site button, warps you back down to that site.
  - Every planet and the Moon is a lit globe (real size, IAU pole and spin) with its texture, Earth with moving clouds,
    sun glint on the oceans and a blue air rim, Saturn with its rings (which carry the planet's shadow), and the Sun at
    its true size and brightness for that distance. Mars and the Moon can be landed on; the others you fly around (a
    floor keeps the ship above the lowest orbit).
  - In space the lighting follows the real distance from the Sun (dim at Saturn, harsh at Mercury), and sunlight is
    cut off when you fly into a planet's shadow.
  - A small 3D minimap of the Solar System sits bottom left and shows where you are; M opens the big one.
  - Voyager 1 and 2, New Horizons and Pioneer 10 and 11 are on the map too, with their heading lines and the
    one-light-day sphere around Earth. Warp to one and you drop out alongside it (its model, dish toward Earth); the
    HUD shows how far it is from the Sun and how long its radio signal takes to reach Earth (Voyager 1: ~24 h).
- **Land on the Moon.** The same terrain engine runs the whole Moon at 1:1 from NASA's Lunar Reconnaissance Orbiter:
  LOLA laser-altimeter heights (16 px/deg ~1.9 km, 64 px/deg ~474 m everywhere, the full 256 px/deg ~118 m at six
  sites) and the LROC WAC photo mosaic for brightness. Pick a Moon site on the map (Apollo 11, 15, 17, Tycho,
  Copernicus, Chang'e 4 on the far side) or warp to the Moon and press K. No air: a black sky with the sun and stars, hard
  black shadows, sunlight 2.3× Mars', regolith shaded with the lunar photometric law (it looks flat under a high sun),
  earthshine on the night side from an Earth whose phase is the real one, 1.62 m/s² gravity, grey rocks, the real lunar
  local time and the ground temperature (+117 °C at noon, −173 °C at night) on the HUD. Only one world's terrain is in
  memory at a time; the warp hides the reload.
- **Land on Mercury, Venus and Earth.** Their tiles live in a second repository,
  [voyager-data](https://github.com/TRIS1337/voyager-data), served from the same site, so each world gets full-resolution
  maps without passing GitHub Pages' 1 GB limit.
  - Mercury: MESSENGER heights at 64 px/deg (~665 m) and the MDIS 250 m mosaic (six 256 px/deg colour sites: Caloris,
    Rachmaninoff, Kuiper, Hokusai, Carnegie Rupes, Prokofiev). No air, a sun 6.7× brighter than at Earth (the eye
    stops down), +430 °C at noon and −180 °C at night.
  - Venus: Magellan altimetry (4.6 km) under its C3 radar mosaic. 92 bar, 464 °C day and night, air 65× denser than
    Earth's at the ground (the ship's drag follows it), the sulphuric-acid deck from 48 to 70 km: sunlit cloud tops above,
    blind fog inside, and below a shadowless orange overcast like the Venera photos.
  - Earth: NOAA ETOPO 2022 (1 arc-minute, sea level as the ground over the oceans) and NASA's Blue Marble (December):
    blue Rayleigh sky, oceans with sun glint, a cloud layer from NASA's cloud map, real air (1.225 kg/m³). At night
    the cities glow sodium-orange from NASA's Black Marble 2016 (on the ground and on the globe seen from space).
- **The giants and the Sun up close.** Jupiter wears Cassini's best global map (PIA07782, Dec 2000). Jupiter and Saturn
  darken toward the limb the way they really do (Minnaert law, k ≈ 0.8) instead of looking like painted balls, and
  Saturn's rings throw their shadow across its clouds. Inside ~0.5° the Sun becomes a globe: the photosphere with its
  measured limb darkening (redder and dimmer at the edge), granulation and faculae where they can be resolved, a glare
  that is the eye's, and the stars drowned out by it.
- **Flying.** C (held) looks back without turning the ship (as in Rocket League); Ctrl sinks. H engages the cruise drive:
  faster than the engines, slower than the warp, its speed set by the distance to the nearest surface (a third of it per
  second, up to 30 × light), so it races across empty space and eases off by itself as a world gets close; fly up to
  another world and it becomes the one you are at, with no jump. The ship banks into turns, the camera pulls back and
  widens under boost, and below 140 m (flight assist on) the gear drops by itself and the ship levels itself for touchdown.
- **Interface.** The place and an instrument cluster (altitude, speed, vertical speed, thrust, fuel, mode) and nothing
  else; Tab opens the destinations, I the flight details, F1 the controls, one panel at a time. One warning line at a time.
- **Map and orbits.** In the map (M), click any world or probe, or any empty point on the plane of the planets, and warp
  there. "Arrive in orbit" puts you in a circular orbit on arrival; O anywhere burns to a circular orbit where you are.
  Saturn's main rings are solid ice: cross the ring plane only through the Cassini Division or outside the A ring.
- **Losing the ship.** It comes apart from its own parts (panels, wings, fins, engines, doors), each with its own
  momentum and spin, under the real gravity, bouncing and sliding on the real ground. Hitting the ground: everything at
  once, a propellant flash, a dust ring. A glancing hit at speed, too much air pressure on entry (over ~60 kPa), or
  hitting Phobos: pieces tear off one by one while the rest tumbles down. Too close to the Sun: the hull glows, sags and
  melts at 1,900 K (about 0.02 AU out). Below a gas giant's cloud tops: the storm strips it into the clouds, with
  lightning on Jupiter and Saturn. No fire without air: on the Moon it is sparks and dust only.
- **Ground up close (scanned assets).** Within ~150 m, rocks and boulders are 3D scans (Poly Haven, CC0) instanced by
  the thousand, dusted on top with Mars dust, half sunk into the ground, and casting shadows. Within ~170 m, the ground
  carries scanned gravelly sand and rocky soil textures (Poly Haven, CC0), projected tri-planar so cliffs don't
  stretch them; they only change brightness and bumps, so the colour still comes from the real Mars colour map.
- **Kestrel lights.** Red/green nav lights and a white strobe now glow (halos), and a landing light under the nose comes
  on with the gear at dusk and night below 3 km, lighting a soft pool on the ground and the rocks. The engine glow turns
  blue-white during a warp.
- **Online with friends.** "Play online" (right side): one player hosts a room and sends the 5-letter code or the link;
  the others join. Each player has their own ship and astronaut (friends show in blue with a name tag). J in the ship
  flies you to your friend. Peer-to-peer (WebRTC through the free PeerJS broker), so no game server is needed.
- **Plan.** `ROADMAP.md` lists what is done and what comes next, in order.
  - E steps out of a landed ship or back in. L turns on the helmet lamp, and F switches to the helmet view.
  - The HUD shows oxygen, temperature, pressure, the ship's bearing and local time.
- **Performance.**
  - Dynamic resolution keeps the frame rate up.
  - Workers build terrain and rocks.
  - Finished chunks are uploaded a few per frame, within a 3 ms budget.
  - Rocks are instanced (pebbles do not cast shadows), and only placed on foot or with the ship within 400 m of the
    ground (higher up a 1 m rock is under 2 px). Before, they were rebuilt every 0.25 s up to 1.5 km, which gave a
    regular stutter in low flight.
  - Nothing is drawn while the tab or frame is hidden.
  - Measured at about 80 fps on the ground at Jezero (Windows, Chromium, 1.25× pixel ratio).

Keys in flight: mouse (click to capture) steers, W/S thrust, Shift boost, Space/C up/down, A/D strafe, Q/E roll,
X match velocity, Z brake, G gear, K landing assist (then 1-3 to pick a strip), V flight assist, T/Shift+T time ±1.5 h,
[ / ] run the clock slower / faster (−1 year/s … +1 year/s, also in the map panel), Y back to now, F cockpit, B bloom, N planet names, 1-6 fly to a site, wheel camera distance,
M Solar System map (then click or 1-9 to pick, Enter to warp, Esc to close).
On foot: WASD walk, Shift run, Space jump, L lamp, F helmet view (third person ↔ helmet), E back in the ship,
1-6 back aboard and fly to a site.

Gamepad (any standard pad): in the ship, left stick steers, right stick strafes and climbs, RT/LT thrust, LB/RB roll,
A boost, X match velocity, B brake, Y view, Start gear, Back flight assist, D-pad down step out. On foot, left stick walks,
right stick looks, A jumps, B runs, Y view, D-pad up lamp, D-pad down back in the ship.

Published copy (private to the owner): https://claude.ai/artifact/16ecqMBogbJxfByncCaFBT

## Folder layout

```
index.html              Front page: opens the explorer
voyager.html            Classic Voyager 1 solar-system view (all code inline, ~75 KB); its Mars card opens the explorer
textures/               Planet / Sun / Moon / ring textures (13 files, 5.9 MB)
explorer/index.html     Mars Explorer (whole planet, 1:1), the main app; also opened from voyager.html's Mars card
explorer/terrain.worker.js  Terrain chunks and rocks, built in Web Workers (any body: radius + data folder at init)
explorer/models/kestrel.glb  The ship's Blender-built detail parts (0.8 MB)
tools/blender/build_kestrel.py  Builds kestrel.glb in Blender: blender -b --factory-startup --python tools/blender/build_kestrel.py
tools/blender/kestrel.blend     The same parts as a Blender file, for editing by hand
mars/index.html         The older local-patch Mars explorer (still works on its own at /mars/)
mars/textures/2k_mars.jpg   Colour map for the Mars globe and ground tint
mars/data/sites.json    Crop bounds of the 6 high-res landing sites
mars/data/global4.png   Whole Mars, 4 px/degree (~14.8 km grid)
mars/data/<site>.png    6 landing-site crops, 128 px/degree (~463 m grid): gale, jezero, olympus, valles, noctis, gusev
mars/data/t16/t16_X_Y.png   Whole Mars, 16 px/degree (~3.7 km grid), 32 tiles of 45°×45°
mars/data/t64/t64_X_Y.png   Whole Mars, 64 px/degree (~926 m), 288 tiles of 15°×15° (+2 px apron): difference from t16 (238 MB)
mars/data/s256/<site>.png   The six site crops at 256 px/degree (~231 m), absolute heights, + sites.json (22 MB)
mars/data/c64/c64_X_Y.jpg   Colour, 64 px/degree, 288 tiles of 15°×15°, left edge 180° W (49 MB)
mars/data/c256/<site>.jpg   Colour of the six sites at 256 px/degree (6 MB)
mars/textures/8k_mars.jpg   Colour, whole planet, 8192×4096 (7.9 MB)
tools/dem/tile_dem.py       Builds t64 + s256 from the USGS DEM; tools/dem/tile_color.py builds the colour files
moon/data/t16, t64, s256, c64, c256   The Moon in the same layout as Mars (LOLA heights, LROC WAC brightness)
moon/textures/8k_moon.jpg   The Moon's brightness, whole globe, 8192×4096 (and 2k_moon_wac.jpg)
tools/moon/tile_moon.py     Builds all the Moon files from the two USGS GeoTIFFs (see Data sources)
tools/worlds/tile_body.py   Builds any world's files (heights + colour GeoTIFF/JPEG) into ../voyager-data/<world>/
tools/serve.js          Tiny local web server (no dependencies)
tools/mola_fetch.js     Downloads MOLA data: global 4 ppd map + 128 ppd site crops (HTTP range requests)
tools/mola16.js         Downloads the 16 ppd global map and splits it into the 32 tiles
tools/bin2png.js        Converts the int16 .bin heightmaps into the lossless PNGs used by the page
```

With the USGS layers the site is about 390 MB, but a visit only downloads the tiles near where you fly (~0.8 MB of
height and ~0.2 MB of colour per 15° tile, ~4 MB per site). Before them: about 42 MB (Mars data 34.8 MB, of which the 16 ppd tiles are 23.6 MB; textures 5.9 MB). The largest file is 1.9 MB.

## Putting it online (GitHub Pages, free)

Everything is static and every path is relative, so the folder works as-is on GitHub Pages: no build step and no file near
the 100 MB limit.
1. Create a public repository and upload the whole folder, with `index.html` at the top level.
2. Go to **Settings → Pages → Build and deployment → Deploy from a branch**, then pick `main` and `/ (root)`.
3. After a minute the site is live at `https://<user>.github.io/<repo>/`, and the explorer alone is at `.../explorer/`.

## Running it locally

You need any modern browser with WebGL2 and an internet connection (three.js r160 loads from cdn.jsdelivr.net).
Opening `index.html` by double-click does **not** work: browsers block `fetch()` of local files. Serve the folder instead:

```
node tools/serve.js . 8765
```

then open http://127.0.0.1:8765/ . Any static server works too (e.g. `npx serve .` or `python -m http.server 8765`).
The Mars explorer also runs on its own at http://127.0.0.1:8765/mars/ (the "Back to the Solar System" button only appears when it is inside the solar-system page).

## Heightmap format

Each PNG is 8-bit RGB, lossless: `elevation_m = R*256 + G - 32768` (B unused). Rows run north→south, columns west→east,
pixel centres at the MOLA grid positions. Elevation is metres relative to the MOLA areoid. The page decodes them with
`createImageBitmap(..., {colorSpaceConversion:'none', premultiplyAlpha:'none'})`; decoding was checked bit-exact against the source data.

To regenerate the data (needs Node 18+, ~40 MB download):
```
node tools/mola_fetch.js mars/data <preview-folder>
node tools/mola16.js mars/data/t16
node tools/bin2png.js mars/data
```
(then delete the intermediate .bin files; the artifact host would not serve .bin.)

## Data sources

- **Mars elevation:** NASA Mars Global Surveyor, MOLA (Mars Orbiter Laser Altimeter) MEGDR, PDS Geosciences Node,
  https://pds-geosciences.wustl.edu/mgs/mgs-m-mola-5-megdr-l3-v1/mgsl_300x/ — files `meg004/megt90n000cb.img`,
  `meg016/megt90n000eb.img`, and range-read crops of `meg128/megt{00n,44n}{000,090,180,270}hb.img`. Public domain (NASA).
- **Finer elevation:** USGS Astrogeology, "Mars MGS MOLA - MEX HRSC Blended DEM Global 200m v2" (Fergason, Hare &
  Laura 2018), public domain. Same datum as MOLA: at the six sites the two agree to within tens of metres on average.
  Heights the explorer reads at the rover sites with it: Curiosity −4,509 m (published −4,501), Perseverance −2,567 m
  (−2,569), Spirit −1,976 m (the blend itself says −1,978 there; MOLA's published value is −1,944).
- **Finer colour:** USGS Astrogeology, "Mars Viking Colorized Global Mosaic 232m" (MDIM 2.1), public domain. Viking
  photographs carry the sun's shading of their day, so some slopes look lit from a fixed side close up.
- Both are 11-13 GB uncompressed GeoTIFFs; the tools above read them with byte ranges / memory maps.
- **Moon elevation:** NASA LRO LOLA, "LRO LOLA LDEM 118m" global DEM (USGS Astrogeology, `Lunar_LRO_LOLA_Global_LDEM_118m_Mar2014.tif`,
  8.5 GB), public domain. Heights above the 1,737.4 km sphere.
- **Moon colour:** NASA LRO LROC WAC global morphology mosaic 100 m (USGS Astrogeology,
  `Lunar_LRO_LROC-WAC_Mosaic_global_100m_June2013.tif`, 6 GB), public domain. It is a photo mosaic, so it carries some
  of its own lighting; the explorer takes only its brightness, scaled to a mean albedo of 0.12.
- **Moon frame and light:** IAU pole and spin of the Moon; earthshine scales with the real phase of Earth seen from there.
- **Mercury, Venus, Earth:** see [voyager-data](https://github.com/TRIS1337/voyager-data) (MESSENGER, Magellan, NOAA
  ETOPO 2022, NASA Blue Marble; all public domain), cut by `tools/worlds/tile_body.py`.
- **Earth at night:** NASA Earth Observatory, Black Marble 2016 (VIIRS night lights, 3 km grey map), public domain
  (`voyager-data/earth/textures/8k_earth_night.jpg`, `textures/2k_earth_night.jpg`).
- **Jupiter:** NASA/JPL/Space Science Institute, Cassini PIA07782 "Cassini's Best Maps of Jupiter (Cylindrical Map)",
  public domain (`textures/4k_jupiter_cassini.jpg`).
- **Detail below the lidar grid** (rocks, pebbles, ripples, gentle bumps) is procedural, not measured.
  Craters and dune fields are not invented; only the measured relief is there.
- **Checked against published elevations** (Dec 2026, heights the explorer reads at each point vs NASA/MOLA values):
  Curiosity landing site −4,500 m (published −4,501 m), Perseverance −2,565 m (−2,569 m), Spirit −1,942 m (−1,944 m),
  Opportunity −1,386 m (−1,385 m), Olympus Mons summit 21,267 m (~21,229 m), lowest point in Hellas −8,173 m (~−8,200 m).
  The site crops and the global grid agree to within 6 m where they overlap. The measured shape is only as fine as the
  grid: ~3.7 km between samples globally and ~463 m at the six sites.
- **Mars time and sky:** Mars24 algorithm (NASA GISS, Allison & McEwen 2000) for Ls, local solar time, Mars Sol Date;
  IAU 2009 rotation elements for Mars' pole and spin; sun colour/haze modelled approximately.
- **Planet positions:** JPL "Approximate Positions of the Planets" (E. M. Standish), J2000 Keplerian elements and rates;
  planet poles/rotation from IAU WGCCRE elements.
- **Voyager 1:** placed on its known outbound direction (RA 258.21°, Dec 12.06°) at 3.576 AU/yr, anchored so it is exactly
  one light-day from Earth on 18 Nov 2026 (NASA milestone). Inner trajectory is drawn through its planet flybys.
  Voyager 2, New Horizons, Pioneer 10/11 use similar approximate asymptotes (about 1 AU accuracy).
- **Stars:** bright-star list embedded in index.html (positions and magnitudes).
- **Textures:** Solar System Scope 2K textures (CC BY 4.0, solarsystemscope.com), based on NASA imagery.
- **Rock scans and ground textures:** Poly Haven (CC0, polyhaven.com): rocks `moon_rock_01`…`05`, boulders
  `namaqualand_boulder_02`…`04` (decimated in Blender by `tools/blender/build_rocks.py` → `explorer/models/rocks.glb`,
  8.1 MB), ground `gravelly_sand` and `dry_ground_rocks` (2k, turned into brightness/normal detail maps by
  `tools/textures/prep_ground.py` → `explorer/textures/ground/`, 8.9 MB).

## Status

Works (tested in Chromium/Edge on Windows):
- Solar system: real-time and fast-forward time, planets/moons/dwarf planets/comet, spacecraft, light-day sphere,
  heliosphere, look-back-from-Voyager view, radio-signal animation, free flight.
- Mars: globe with landing sites, descent, walking (1.6 m/s, Shift 6 m/s, jump in 3.71 m/s² gravity), drone flight,
  helmet lamp, day/night cycle with stars and Earth in the sky, dust levels, minimap, HUD, ~60 fps.
- Round trip: Mars card → Land on Mars → Back to the Solar System.

- Mars Explorer: orbit-to-ground flight, landing, walking, rocks, artifacts, shadows, real Mars time, moons, and the round trip
  from the solar-system page (tested Dec 2026, Chromium on Windows).

Known gaps / unfinished:
- Mars Explorer:
  - Rocks are not placed on the few cells that straddle a cube-face edge.
  - Phobos' and Deimos' orbital phases are approximate.
  - Earth is not yet in the explorer's sky, and Earth is not yet landable.
- The Mars Explorer uses its own clock ("now", shiftable with T), not the date set in the solar-system time controls.
- Old explorer (mars/): landing above 80° latitude is disabled.
- On narrow phone screens the Mars site list covers about a third of the screen.
- Right after skipping the descent the HUD can show "N m up" for a moment.
- Earth's label in the Mars night sky was not verified visually.
- The published version has not been opened on claude.ai since the last change (only tested locally).

Last thing done: integrated the Mars explorer into this page (iframe overlay, paused space renderer, postMessage back
button), republished, and deleted the old standalone Mars artifact.
