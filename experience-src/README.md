# Riverside portfolio

A procedural Three.js town with freely controlled scooter driving, steering, braking, drag camera, building and river collision boundaries, three bridges, a minimap and six discoverable project markers. Press E or the interaction button near a marker to open its case study. No Blender, Unreal or external 3D assets are used.

Build: `npm ci` then `npm run build` in this directory. Serve `public-portfolio` over HTTP. Opening source HTML from disk redirects to the local preview on port 8765.

Run `npm run smoke` with that preview running. The test drives and steers, opens and closes a project, and resets at desktop and mobile widths. Set `EXPERIENCE_URL` for another server and `CHROME_PATH` for another Chrome installation.

This is a bounded, stylized exploration environment. It is not a photorealistic city, an unlimited game world or a full character animation system. Generated static assets are committed for the existing Oracle release workflow.
