# ForSURE — Forecast Bust Intelligence

The React client serves the five-city EDI demonstration. The default backend configuration uses the genuine **15 October 2025, 00:00 UTC** replay. Map geometry is bundled locally.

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
