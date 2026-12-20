# Systems City

A code-only interactive portfolio scene inspired by the supplied reference video's scroll journey. All city, road, foliage, signs and vehicle geometry are generated in Three.js at runtime. No Blender, Unreal, downloaded 3D models or paid assets are used.

The scene contains six stations for the core platform services. Each stop has a measured claim, a case-study link and a source-code link. Arrow keys, controls, wheel and swipe move between stops. The project cards remain available if WebGL fails; reduced-motion preference removes camera travel. The standard HTML portfolio remains at the parent URL.

## Build

```sh
cd experience-src
npm ci
npm run build
```

Vite writes a self-contained static bundle to `public-portfolio/experience/`, which the existing static-site release copies to the Oracle host. The checked-in bundle is deliberate so this page can deploy with the current static release without a Node build on ARM. Do not edit generated files directly.

For a browser smoke check, serve `public-portfolio/` on loopback port 8765 (for example, `python -m http.server 8765 --bind 127.0.0.1` from that directory), then run `npm run smoke` here. Set `CHROME_PATH` if Chrome is installed somewhere else. The smoke checks WebGL startup, station navigation, case-study links and horizontal overflow at 1440px and 390px.

The new scene is a portfolio interface, not a new API or product. Its numbers link to the same case studies and verification artifacts as the standard portfolio. WebGL support, performance and visual quality still require checks on actual mobile devices before replacing the standard landing page.
