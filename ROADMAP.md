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
- [ ] A5 X = match velocity with the nearest body (keep a separate brake), gamepad support.
- [ ] A6 Terrain exaggeration slider (starts at 1x): scale heights in the worker, rebuild chunks on change.
- [ ] A7 Geomorphing between detail levels (blend vertex heights by distance) so detail never pops.
- [ ] A8 Bloom on the Sun and bright surfaces (cheap: one downsampled blur pass).
- [ ] A9 Dunes (dark sand fields in low ground) and layered cliffs (strata bands on steep slopes) in the terrain shader.
- [ ] A10 One-minute automated test: random fly, land, walk; report frame times; check no NaN/console errors.
      (Partial, 8 Dec: 500 random flight frames + landing + 600 walking frames, no NaN, no console errors,
      simulation 1.0-1.4 ms per frame. Real Chrome on an AMD Radeon 740M (integrated), live site, on foot:
      before 57 ms/frame (17 fps, 610 chunks); after the adaptive terrain detail ("lod" on the HUD) 24 ms median,
      31 ms p90 (~42 fps, 333 chunks, lod 1.3, 0.5x resolution). Still to do: the scripted one-minute run.)
      Next performance ideas: merge the skirt draw into the chunk, cheaper rock shadows, a "low" preset.
      Test tip: the in-app preview throttles hidden tabs; drive frames with `__mx.run(1/60)` from the console.

## Next (phase B: the whole solar system is flyable)
- [ ] B1 One engine for both views: the explorer's Float64 floating-origin renderer draws the solar system too
      (planets as lit impostor sprites when small, spheres when large), so you can leave Mars in the ship.
- [ ] B2 Fast-travel drive: speed scales with distance to the nearest body, drops in gravity wells and air.
- [ ] B3 Target list (planets, moons, Voyager 1, probes): distance and time-to-target on the HUD, autopilot.
- [ ] B4 Generic planet module: any body with a heightmap gets the same quadtree (Mars code becomes "Body").

## Later (phase C: Earth and the Moon)
- [ ] C1 Moon: LOLA elevation tiles (NASA), no atmosphere, 1.62 m/s² gravity, black sky in daylight.
- [ ] C2 Earth: elevation (e.g. GEBCO/SRTM tiles), blue Rayleigh sky, orange sunsets, oceans, clouds, city lights at night.
- [ ] C3 Landing sites list per body; astronaut gravity per body (Moon 0.16 g, Earth 1 g).

## Known gaps
- Rocks are not placed on cells that straddle a cube-face edge.
- Phobos/Deimos orbital phases are approximate.
- Not tested on a phone.
