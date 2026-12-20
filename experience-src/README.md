# Riverside portfolio

A procedural Three.js town with freely controlled scooter driving, steering, braking, drag camera, building and river collision boundaries, three bridges, a minimap and six discoverable project markers. Press E or the interaction button near a marker to open its case study. No Blender, Unreal or external 3D assets are used.

Build: `npm ci` then `npm run build` in this directory. Serve `public-portfolio` over HTTP. Opening HTML from disk redirects to the public site. The Projects menu opens the portfolio directory. Project selection opens details without moving the rider. Drive with WASD or arrows and brake with Space. On phones, choose tilt steering over HTTPS, hold the device steady for calibration and hold ↑ or ↓ to move. Touch arrows work without motion access.

Run `npm run smoke` with that preview running. The test checks manual movement, directory selection, simulated tilt and reset at desktop and mobile widths using keyboard and emulated touch input. Set `EXPERIENCE_URL` for another server and `CHROME_PATH` for another Chrome installation.

This is a bounded, stylized exploration environment. It is not a photorealistic city, an unlimited game world or a full character animation system. Generated static assets are committed for the existing Oracle release workflow.

Choose **Show directions on map** to pin a project. The arrow points relative to the scooter and the map redraws the route as you move. Clear it with × or approach the destination. Directions never apply throttle or steering. The touch Stop button brakes while held.
