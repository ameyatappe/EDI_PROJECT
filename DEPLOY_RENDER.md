# Render deployment preparation

The `deploy/render-v1.0.1` branch starts at the published v1.0.1 tag. The [Blueprint](render.yaml) defines one Free Python 3.14.0 service and one static Node 24.15.0 frontend. Both have automatic deploys disabled. The API runs a single Uvicorn worker on `0.0.0.0:$PORT`, caps concurrent connections at 32, and uses `/api/health` for readiness. Live forecasts use the existing provider and best-effort cache. Readiness checks the model, approved Parquet and default replay without contacting Open-Meteo.

## After deployment approval

1. Push this branch to GitHub and publish only `artifacts/releases/forsure-historical-v1.zip` as a downloadable HTTPS asset, for example on a GitHub release. Keep the software backup ZIP local. The historical asset includes 706 archived forecast/reference responses, the approved Parquet and manifest, and attribution. Use the exact ZIP whose SHA-256 is pinned in `render.yaml`.
2. Connect the repository in Render and select the deployment branch and `render.yaml`. Confirm the API shows **Free**, the frontend is a **Static Site**, and no paid resource is in the plan. Enter these three values during Blueprint setup. The hostnames below are expected examples. Use the actual assigned public URLs if Render adds suffixes.
   - API `FORSURE_DATA_URL` = direct HTTPS download URL of the historical asset.
   - API `CORS_ORIGINS` = `https://forsure-edi.onrender.com`, with no trailing slash.
   - Static site `VITE_API_BASE_URL` = `https://forsure-edi-api.onrender.com`, without `/api`. Rebuild the static site if the API URL changes.
3. When approved to start services, check `/api/health` for HTTP 200, `models_loaded: true`, `cache_status: available`, `historical_dataset_ready: true` and `forecast_mode: live`. Confirm current IFS data and freshness, both replay demos, browser CORS and the Render memory graph under concurrent use. Recheck after a cold start.

The API build installs runtime wheels and restores the data from the pinned ZIP. The restore tool verifies the ZIP and independently matches the Parquet checksum to the frozen model before exposing the files. For a local restore, run the command below from a clean checkout and point `--archive` to the asset.

```powershell
python -B scripts/restore_render_data.py --archive /path/to/forsure-historical-v1.zip --sha256 44e9568d20a0d4b0501bb68c2c199b4ecb9c73c21a44b27ad783bbd80f92d209
```

Open-Meteo permits API-data redistribution under [CC BY 4.0](https://open-meteo.com/en/license) with credit and disclosure of changes. The asset names Open-Meteo and ECMWF, carries the [Copernicus attribution and responsibility statement](https://object-store.os-api.cci2.ecmwf.int/cci2-prod-catalogue/licences/licence-to-use-copernicus-products/licence-to-use-copernicus-products_b4b9451f54cffa16ecef5c912c9cebd6979925a956e3fa677976e0cf198c2c18.pdf), and describes the derived Parquet. The live app uses the free API for a non-commercial demonstration, subject to [provider terms](https://open-meteo.com/en/terms).

## Resource budget and limitations

The hosted API skips the experimental regressor, which is kept in the bundle and remains available locally. The runtime requirements exclude XGBoost, training and test tools, and optional legacy dependencies. The approved logistic classifier, calibration, explanations and historical benchmarks are unchanged. Local startup continues to use the Vite proxy and existing default offline mode.

The lean process peaked at 236 MiB on Windows with concurrent history, replay, SHAP and map requests. Budget approximately 250-350 MiB for comparable Linux demo traffic under the 512 MB Render limit. That range is an estimate. The Render instance still needs a measured cold-start and load test. Linux x86-64 CPython 3.14 wheel resolution was checked. A native Linux runtime was unavailable on the preparation host.

Render Free spins down after about 15 minutes idle. The hosted frontend retries readiness for up to 90 seconds. Restarting the instance clears its writable live cache. The verified archive is restored during each build and remains part of the deployment. If the provider is unavailable after a cold start, switch to historical replay. Free bandwidth and build-minute limits still apply. See [Render Free limits](https://render.com/docs/free).
