# Roadmap: Voyager 1 + explorable 1:1 solar system

This file is the plan. If work stops (usage runs out, new session), start here: pick the first unchecked item,
do it, test it, tick it, push to GitHub. The project is live at https://tris1337.github.io/voyager-mars/
(repo https://github.com/TRIS1337/voyager-mars). The local copy is this folder.

How to update the live site: open the repo on github.com, "Add file → Upload files" into the right folder
(`/upload/main/<folder>`), wait for the upload bar to finish, then Commit. Pages rebuilds in about a minute.
Local testing: `node tools/serve.js . 8765`, then open http://127.0.0.1:8765/ (the explorer is /explorer/).

Main files: `index.html` (solar system), `explorer/index.html` (Mars, whole planet 1:1),
`explorer/terrain.worker.js` (terrain chunks + rocks), `mars/data/` (NASA MOLA heights).

## Done
- [x] Solar system: real positions for the current time, Voyager 1 and four other probes, time controls.
- [x] Step 1 precision: Float64 positions, floating origin, log depth buffer, cube-sphere quadtree with skirts,
      horizon and frustum culling, far horizon with aerial perspective, mipmaps.
- [x] 1:1 Mars from MOLA lidar (16 px/deg everywhere, 128 px/deg at 6 sites). Olympus Mons and Valles Marineris true size.
- [x] Step 2 ship (basic): original racer, Newtonian 6-DOF, flight assist, chase + cockpit view, speed/altitude/vertical speed.
- [x] Step 3 descent: orbit to ground with no loading, entry heating number, landing on legs, crash, take-off.
- [x] Step 4 astronaut: E out/in, walk/run/jump in Mars gravity, helmet lamp, footprints, suit readout.
- [x] Step 5 seeded detail: craters, rocks, pebbles, ripples (workers, instanced), rare artifacts and ruins.
- [x] Step 6 look: PBR, filmic tone mapping, eye adaptation, Mars sky (butterscotch day, blue sunset),
      2 shadow cascades, dust, real starfield + Milky Way, Phobos and Deimos.
- [x] Step 7 performance: dynamic resolution, workers, per-frame upload budget, pause when hidden (~80 fps on the ground).
- [x] Step 8 hosting: live on GitHub Pages, README with steps.

## Now (phase A: polish what exists)
- [x] A1 New ship design v2 "Kestrel" (lofted chined hull, twin engines, framed canopy + dash, real landing legs,
      nav lights + strobe, worn paint with panel lines, race number, heat-tiled belly). Done 8 Dec 2026.
- [x] A2 New astronaut v2 (hard torso, life-support backpack with tanks + antenna, chest unit with lights, helmet with
      gold visor and side lamps that light up with L, bearing rings, gloves, chunky boots). Done 8 Dec 2026.
- [x] A3 Entry effects: hot glow on the ship's front, plasma trail, camera buffeting (also near touchdown). Done.
- [x] A4 Landing score (sink rate, sideways speed, level, ground slope), fuel gauge, refuel when landed. Done.
      Tuning idea: the plasma trail could use a soft shader instead of a cone; the score could be stored as a best per site.
- [x] A11 Online play (8 Dec 2026): "Play online" panel, host a room (5-letter code + link `?room=CODE`) or join one.
      Peer-to-peer WebRTC via the free public PeerJS broker (peerjs@1.5.4 from jsDelivr, loaded only when used); the host
      relays states, 10 per second, dead-reckoned and smoothed. Friends fly a blue-tinted ship and wear blue suit bands,
      with a name tag and distance. J (in the ship) flies you to the nearest friend. Tested with two tabs.
      Limits / ideas: if the host leaves, the room ends; some strict networks block WebRTC (would need a TURN server);
      no chat yet; everyone has their own sun clock (T shifts only yours); ship collisions between players are not modelled.
- [x] A12 Ship v3 and cockpit (8 Dec 2026). Detail parts built in Blender (`tools/blender/build_kestrel.py` →
      `explorer/models/kestrel.glb`), mounted and animated in three.js: nozzle petals (instanced, 18 per engine) flare
      with thrust, hinged rudders follow the yaw rate, igniter glow follows the burn, the canopy swings up when you step
      out; friends' copies animate from their state (`w` = yaw rate added to the network message). Also fixed: inside-out
      lathes, mirrored left wing, backwards hull texture and race number, plume pointing forward. Cockpit: an opening cut
      in the hull with a tub, seat, consoles, pedals and dash, so the pilot sits in the ship instead of on top of it.
      Built-in parts stand in if the GLB fails to load (tested).
- [x] A13 Surface check (8 Dec 2026): heights at the four rover landing sites, Olympus summit and the Hellas low point
      match published MOLA values within a few metres (numbers in README). Idea: 32 px/deg global data (needs ~4x the
      worker memory) for finer real relief between the six high-res sites.
- [x] A5 (8 Dec 2026) X = match velocity with the nearest body (Mars, Phobos or Deimos, which now carry orbital velocities;
      with flight assist it then holds station by that moon), Z = plain brake. Gamepad (standard mapping) in the ship and
      on foot, mapped in README. Not tested with a physical pad (none here); the code path is exercised with no errors.
- [x] A14 F glides between chase and cockpit (and third person and helmet) in 0.6 s: both poses are computed, position
      lerped, rotation slerped, FOV eased 62°→72°; the pilot and the canopy hoop hide only near the end.
- [x] A6 Terrain height slider (1×-4×, starts at 1× "true"). Each quadtree is built for one exaggeration (sent with every
      chunk request, so there are no races); the old planet stays on screen until the new six faces arrive (~1.4 s), then
      the ship and astronaut are lifted by the same factor and the rocks are rebuilt.
- [x] A7 Geomorphing: the worker also computes each chunk's parent and grandparent surface at its vertices (along the
      shared index's diagonal); the vertex shader slides toward them with distance, timed so a chunk is exactly its
      parent's shape when the quadtree swaps (split threshold minus the bounding radius). ~30% more worker time per chunk.
- [x] A8 Bloom: copy the finished frame, bright pass at 1/4 size, blur, second level at 1/8, add back (strength 0.35).
      B toggles. Side effect: the canvas is opaque, so page screenshots (toDataURL) now show the sky too.
- [x] A9 Dune fields (dark basaltic sand, transverse dunes ~190 m apart, 6-20 m high, 30° slip faces, zero mean so the
      MOLA mean stays true; fewer rocks on them) and layered cliffs (120 m and 8 m beds by true elevation on slopes > ~20°).
      Idea: place dunes by local depressions (crater floors) instead of absolute elevation; barchans at field edges.
- [x] A10 One-minute automated test (8 Dec 2026, live site, real Chrome, AMD Radeon 740M integrated, after all of A5-A9):
      20 s random flying (with view switches and X), landing at Jezero, 30 s walking/running/jumping (helmet view on and
      off). 2,797 frames in ~62 s (~45 fps): median 20.8 ms, p90 34.7 ms, p99 54.8 ms, one 292 ms hitch (the scripted
      teleport to the ground). Flying median 14 ms; walking median 20.9 ms (was 24 ms before). No NaN, no console errors.
      Dynamic resolution settled at 0.5x on this GPU.
      (Earlier, 8 Dec: 500 random flight frames + landing + 600 walking frames, no NaN, no console errors,
      simulation 1.0-1.4 ms per frame. Real Chrome on an AMD Radeon 740M (integrated), live site, on foot:
      before 57 ms/frame (17 fps, 610 chunks); after the adaptive terrain detail ("lod" on the HUD) 24 ms median,
      31 ms p90 (~42 fps, 333 chunks, lod 1.3, 0.5x resolution).)
      Next performance ideas: merge the skirt draw into the chunk, cheaper rock shadows, a "low" preset.
      Test tip: the in-app preview throttles hidden tabs; drive frames with `__mx.run(1/60)` from the console.
- [x] A15 Fixes from playtesting (8 Dec 2026): dark "leopard spots" on Mars from orbit (the dune sand colour and fine strata
      aliased at distance: both now fade with distance, dune fields are larger and rarer); shadows floated and had stepped
      edges (now a normal offset instead of a big slope bias, and bilinear 3x3 filtering).
- [x] A16 Landing gear redesigned from scratch in Blender (8 Dec 2026): tricycle gear on wheels that retracts into bays
      cut into the belly. Nose leg: trunnion, oleo with chrome piston, fork, torque link, taxi light, twin side braces,
      swings aft between two clamshell doors. Main legs: fold inboard into the wing roots, wheels stowed flat in wells
      under doors that close again once the gear is down; one folding brace each. Braces are solved per frame (two links
      and a knee, straight and locked when down). Oleos compress 8 cm when standing. Friends' ships run the same sequence.
      Tested: gear cycle 1.25 s, physics landing at Jezero (rests 1.86 m above the ground on the wheels, score 68),
      step out and back in, no console errors.

- [x] A17 Playtest fixes (8 Dec 2026):
      - F works on foot, and the site buttons/1-6 work on foot (they take you back aboard first).
      - New astronaut built in Blender (~54k triangles, rigid parts on bones).
      - New gait animation (walk/run curves, foot IK), a jump with crouch, tuck and landing. Fixed the arms crossing in
        jumps (the shoulder abduction sign was inverted).
      - The helmet lamp follows the head, with a hand-to-helmet gesture, strike flicker and a visible beam.
      - Landing assist K: finds flat strips, you pick one, and it flies a plane-style approach to a wheels-on touchdown
        and rollout. Plane-style touchdowns also work by hand, with taxiing and a rolling take-off.
      - No more invented craters or noise-placed dune fields (owner's rule: improve, but add nothing that isn't there).
      - Mars from orbit fixed: the colour map's built-in dust dimming is no longer applied twice, and the haze is halved.
- [x] A18 Scanned assets, approved by the owner (8 Dec 2026): Poly Haven CC0 rock and boulder scans (instanced within
      150 m, Mars dust on top, shadows) and Poly Haven CC0 ground textures (tri-planar brightness + normal detail within
      170 m). Tested on foot: ~1,850 rocks + 150 boulders, 7.9 ms median / 12.5 ms p90 per frame.
- [x] A19 Less gloom: higher night/dusk exposure target, more sky fill on the ground and the ship. Night is still dark,
      but not black.
- [x] A20 Kestrel lights: nav/strobe halos, landing light (soft beam on the terrain + a spot light for rocks and the
      ship) with the gear at dusk/night below 3 km, blue-white engine glow in warp. Tested at night over Gale, 114 fps.
- [x] A21 Real Mars data upgrade (8 Dec 2026): USGS MOLA-HRSC blended DEM (200 m) → 64 px/deg global tiles (residuals
      over t16, 238 MB) + 256 px/deg site crops; USGS Viking MDIM 2.1 colour (232 m) → 8k global map, 64 px/deg tiles
      and 256 px/deg site crops, graded to the old map. Worker picks the grid by vertex spacing (deterministic, morphs in),
      loads tiles on demand (LRU of 48). Colour: a 45° window of tiles follows the camera, plus the site crop.
      Removed the invented 1.8 km dark noise patches. Tested: rover-site heights match the data, no console errors,
      7-9 ms per frame (8.3 median / 10.3 p90 at 300 m over Gale, 1600×900).
      Viking's baked-in shading is now softened below ~8 km (local brightness pulled 60% toward its blurred mean,
      fading out by 60 km) so it doesn't double the real-time terrain lighting. 10.2 ms median / 13.4 p90 at
      4 km over Valles Marineris, 1280×720.
      Ideas: lossless WebP for t64 (~30% smaller); 256 px/deg everywhere
      HRSC has real data (would need ~2 GB, too big for Pages).

## Next (phase B: the whole solar system is flyable)
- [ ] B1 One engine for both views: the explorer's Float64 floating-origin renderer draws the solar system too
      (planets as lit impostor sprites when small, spheres when large), so you can leave Mars in the ship.
  - [x] B1a (8 Dec 2026) The planets in the explorer's sky at their true directions from Mars for the explorer's clock
        (JPL approximate elements, the same as the solar-system view; Earth split from the Earth-Moon barycentre, the Moon
        drawn beside it). Magnitude from distance and phase sets each dot's size and brightness; names + distance in AU,
        N toggles; hidden behind Mars and near the horizon. Check: the Sun direction from these elements matches the
        Mars24 sun model within 0.16°. On 8 Dec 2026 Earth is 1.11 AU away, an evening star ~36° from the Sun.
  - [x] B1b (8 Dec 2026) Leave Mars: per-body frames (Mars-fixed on Mars, inertial ICRF elsewhere), the Sun as the
        light at its true distance, every planet and the Moon a lit globe (texture, IAU pole/spin, Earth clouds + glint,
        Saturn's rings with the planet's shadow). Returning to Mars restores the terrain, sky and rocks.
- [x] B2 (8 Dec 2026) Warp drive: climb out of the air, align 1.8 s, charge 1.5 s, jump 5-9 s (log of distance), drop
      out on the sunlit side. Light streaks, FOV kick, flash. Mars → Earth tested (7.3 s jump), Mars → Moon 15.5 s
      door to door including the climb.
- [x] B3 (8 Dec 2026) Solar System map (M): 3D orbits, drag/zoom, click or 1-9 to pick, info panel (radius, a short note), Enter to warp; minimap bottom left; HUD shows the target and distance while away.
      Still to do: real sub-light cruising between warps.
- [x] B5 Atmosphere rims (shell shader) on the bodies that have air; far bodies stay dots sized by magnitude.
- [x] B6 Merge the two pages: the Voyager 1 view becomes a mode of the explorer (its probes, light-day sphere and
      time controls on the big map), so there is one app. For now the explorer links back to the Voyager page.
  - [x] B6a (8 Dec 2026) Voyager 1, Voyager 2, New Horizons, Pioneer 10 and 11 are on the explorer's map as warp
        targets (same asymptote model as the Voyager page; Voyager 1 anchored at one light-day from Earth on
        18 Nov 2026), with heading lines and the one-light-day sphere. Within 300 km the probe's model is drawn, dish
        toward Earth; the HUD and banner give the distance from the Sun and the radio light time. Tested: Mars →
        Voyager 1 warp, distances match the Voyager page (172.58 AU from the Sun, 173.39 AU / 24.0 h from Earth).
  - [x] B6b (9 Dec 2026) Time controls on the big map (date, −1 year/s … +1 year/s, pause, Now; [ and ] keys), kept to
        1980-2100; each probe shows only after its last planetary flyby (when the straight coast holds), so New
        Horizons appears in 2016. The front page now opens the explorer; the classic view lives on at voyager.html.
  - [x] Polish (9 Dec 2026): rocks only within 400 m of the ground in flight (the 0.25 s rebuild up to 1.5 km gave a
        regular 40 ms stutter: p95 38.8 → 21.9 ms flying at 1.3 km over Gale); no per-rock allocations; a soft lens
        vignette and a 1/255 dither in the last pass (no banding in the sky); the 38 m ground mottle toned down
        (it read as blotches from the air).
- [x] B4 (9 Dec 2026) Generic terrain: the worker and shader take a body (radius, data folder, air or none, palette);
      grids switch in by metres per pixel, so the same thresholds hold on any world. setBody swaps the loaded terrain
      (roots, workers, colour window, sites list, frame) during the warp; the sky, light, landing assist, HUD and
      multiplayer (players are drawn only on the same world) follow the body.

## Now (9 Dec 2026 requests)
- [x] Tail fins a matched pair (the right one was short); the fin strobe a smooth double blink, no blinding flash.
- [x] C: look back (hold); H: cruise drive (distance-scaled, up to 30 × light, hands over between worlds).
- [x] Ship banks in turns; boost camera; auto gear and auto level below 140 m; wider touchdown limits (9 m/s, 18 m/s crash).
- [x] Losing the ship: ground impact, mid-air breakup piece by piece, entry pressure, the Sun (melts), gas giants (storm).
- [x] A clean HUD: place + instrument cluster; Tab destinations, I details, F1 controls, one warning at a time.
- [x] Map: click any world or any point in space and warp there; arrive in orbit; O circularises anywhere; Saturn's rings are solid.
- [ ] Every planet and the Sun as close to 1:1 and real data as the site can hold. Rocky worlds done (Mercury, Venus, Earth
      in the voyager-data repository). Jupiter on Cassini's map; giants limb-darkened, Saturn's ring shadow; the Sun
      a photosphere globe up close; Earth's night lights (Black Marble 2016). Still possible: a finer Saturn map,
      Blue Marble 500 m.
- [ ] Optimise.

## Later (phase C: Earth and the Moon)
- [x] C1 (9 Dec 2026) Moon: LOLA 118 m heights (t16 / t64 / six 256 px/deg sites) and LROC WAC brightness, no air,
      black sky, sunlight for 1 AU, lunar photometry, earthshine with Earth's real phase, 1.62 m/s², grey rocks, the
      Moon-fixed frame (IAU pole/spin) so the sun, Earth and stars stand right; lunar local time and ground temperature.
      Better colour later: the Hapke-normalised WAC albedo mosaic has no baked-in shading (asked before using).
- [x] C2 (9 Dec 2026) Earth: ETOPO 2022 heights (oceans at sea level), Blue Marble colour, blue Rayleigh sky, ocean glint,
      a cloud layer, real air, city lights at night (Black Marble 2016).
- [x] C4 (9 Dec 2026) Mercury (MESSENGER DEM + MDIS mosaic) and Venus (Magellan heights + radar, the cloud deck, 92 bar),
      tiled by tools/worlds/tile_body.py into the second repository voyager-data.
- [ ] C3 Landing sites list per body; astronaut gravity per body (Moon 0.16 g, Earth 1 g). Done for Mars and the Moon.

## Known gaps
- Rocks are not placed on cells that straddle a cube-face edge.
- Phobos/Deimos orbital phases are approximate.
- Not tested on a phone.
