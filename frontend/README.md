# ForSURE — Forecast Bust Intelligence

The React client serves the five-city EDI demonstration. In offline mode the UI explicitly requests the genuine **1 November 2025, 00:00 UTC** demonstration cycle. The replay date selector also accepts other cached historical initializations. Map geometry is bundled locally.

The cinematic intro uses a locally bundled NASA Blue Marble texture. Credit: Reto Stöckli and NASA Goddard Space Flight Center, with imagery processing by Robert Simmon and the NASA science teams. [Texture source and credits](https://commons.wikimedia.org/wiki/File:Land_shallow_topo_2048.jpg).

Weather backgrounds describe the selected **24-hour forecast period**. At least 0.2, 10, and 35 mm of precipitation select progressively rainier themes. Drier forecasts use 25% and 75% mean cloud-cover boundaries. These are visual conventions. The daily feed has no verified hourly weather codes or day/night flag, so the application leaves thunderstorm, fog, and clear-night themes inactive.

Atmospheric photos are locally bundled CC0 illustrations. [Cirrus clouds on a sunny day, Shocksingularity](https://commons.wikimedia.org/wiki/File:Cirrus_clouds_on_a_sunny_day.jpg) · [BlueSkyWhiteClouds22, Raysonho](https://commons.wikimedia.org/wiki/File:BlueSkyWhiteClouds22.jpg) · [Dark Clouds in the Sky, Mitchfeatherston](https://commons.wikimedia.org/wiki/File:Dark_Clouds_in_the_Sky.jpg).

When FastAPI runs with `FORECAST_MODE=live`, the Forecast source control switches between current retrieval and historical replay. Provider fallback and cache freshness appear beside the UTC initialization.

From the project root, start the backend:

```powershell
python -B -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open the Vite URL, normally `http://localhost:5173`. For the production build and a local preview, run `npm.cmd run build` and `npm.cmd run preview`. Both local Vite modes proxy `/api` to the backend on port 8000. For a separated deployment, set `VITE_API_BASE_URL` during the build or configure a same-origin reverse proxy.

To enable current forecasts, set `$env:FORECAST_MODE = "live"` in the backend terminal before startup. The UI displays returned cycle timestamps, source and cache status. Offline replay and historical analysis use the local Phase 2B assets described in the [backend API guide](../backend/README.md).

## Demo sequence

1. Open the overview and select a lead. The flags reflect the backend's frozen threshold.
2. Select a city on the regional map and open its seven-day forecast. Select a lead in either chart or the table to view its LinearSHAP explanation.
3. On Historical Analysis, choose **Guwahati**, **1 November 2025**, and **Day 1** to inspect a held-out bust example.
4. Open Model Performance to show the chronological split, baselines, test confusion matrix, and limitations.

ERA5 is gridded reanalysis. The interface supports research demonstration results for five cities and leads 1–7.
