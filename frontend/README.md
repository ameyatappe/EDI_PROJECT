# ForSURE — Forecast-Bust Intelligence UI (React)

A dark, cinematic weather-app-style UI for PS 26079 ("AI-Based Forecast Bust
Detection for Medium-Range Weather Forecasts"), built as a component-per-file
React + Vite app.

## Run it

```
npm install
npm run dev
```

Then open the local URL Vite prints (usually `http://localhost:5173`).

To build a production bundle:

```
npm run build
npm run preview
```

## Opening flow

1. **Video intro** (`components/IntroAnimation.jsx`) — a real rotating-Earth
   video (streamed live from Pexels' CDN, free license, no local video file
   needed) plays behind the "ForSURE" wordmark for a few seconds, or until
   you hit Skip.
2. **Location picker** (`components/LocationPicker.jsx`) — a full-screen
   India outline (the same simplified Natural-Earth path used on the
   dashboard's map) with a pin for every supported region. Click one to
   proceed.
3. **Plane tear transition** (`components/PlaneTearTransition.jsx`) — a
   supersonic aeroplane takes off from the lower-left, slicing across the
   location screen diagonally with an incision laser and afterburner contrail.
   The page splits along a jagged paper deckle seam and curls back in 3D,
   smoothly revealing the live region dashboard underneath.
4. **Dashboard** — normal app from here on; `App.jsx` just swaps pages via
   state, same as before.

This whole sequence is orchestrated by the `stage` state machine in
`App.jsx`: `video → location → plane-tear → app`.

## Structure — one feature per file

```
index.html               Vite entry HTML
vite.config.js            Vite + React plugin config
package.json

src/
  main.jsx                 React root — mounts <App />
  App.jsx                  App shell: opening-flow stage machine, sidebar,
                            top nav, weather background, page router
  data.js                  Single source of truth. Mock data shaped like the
                            real pipeline's output. Swap computeDay() for a
                            fetch() to your served model and every page
                            keeps working unchanged
  india-path.js             Real India outline (simplified Natural Earth
                             data, public domain) + lat/lon projection, used
                             by both the dashboard map and the location picker
  styles.css / weather-bg.css   Design system + weather-reactive animated
                                 background (persists behind every page)
  intro.css                 Opening-flow-only styles (video intro, location
                             picker, plane tear transition)
  weather-audio.js          Procedural weather ambience via Web Audio — no
                             audio files. Thunderstorms fire a multi-flash
                             lightning burst (2-3 quick flickers + one bright
                             sustained flash) every ~2-5s, each with a louder,
                             sharper thunder crack synced to the flash

  components/
    IntroAnimation.jsx       Fast Earth video intro (ForSURE wordmark)
    LocationPicker.jsx        Full-page immersive India map with state borders
    PlaneTearTransition.jsx    Realistic jet diagonal page-tear reveal (consistent speed)
    Gauge.jsx                   Animated semicircle sweep gauge
    WeatherBackground.jsx        Persistent animated sky + lightning bursts
    TodayTimeline.jsx             Auto-scrolling hourly forecast strip
    IndiaMap.jsx                   Dashboard's own India map panel
    Sidebar.jsx                     Locations Slidebar (permanently show or smoothly hide all locations)
    TopNav.jsx                       Page tabs + Locations toggle + sound switch

  pages/
    Dashboard.jsx, BustDetection.jsx, Regime.jsx, Ensemble.jsx, History.jsx
```

## What changed in this pass (test 2)

- **Intro**: scroll-driven globe removed entirely; replaced with a real
  Earth video (Pexels, streamed via direct CDN link — no download/bundling
  needed, their license permits this use) that plays on a timer with a
  Skip option, same pattern as the original CSS-globe intro.
- **Brand**: "Final Destination" → **ForSURE** everywhere it appeared.
- **Location selection**: added an India map picker between the intro and
  the dashboard (didn't exist before — the old intro went straight to the
  dashboard). Only the app's supported regions are pinned.
- **Reveal**: added the cloud-cover → cloud-disperse transition when a
  location is picked, using real fractal-noise cloud texture.
- **Dashboard**: removed the "Demo pipeline · July 2019 slice" pill from
  the top nav; added a left-edge slide-out rail for quickly switching to
  another location; the sound control is now a compact toggle switch
  labeled "Sound" instead of a bigger on/off button.
- **Storms**: lightning now strikes every ~1.8–5s (was ~4.5–13s) as a
  multi-flash burst instead of a single flash, and the thunder crack is
  louder with a sharper initial snap.

## Wiring in real data

Everything reads through the functions at the bottom of `data.js`
(`computeDay`, `getForecast`, `getHistory`, `getHourly`). Replace
`computeDay()`'s body with a `fetch()` to your FastAPI `/predict` endpoint,
keep the same return shape, and every page keeps working unchanged.
