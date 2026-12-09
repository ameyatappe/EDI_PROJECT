# Phase 9G staging and rollback runbook

The deployed configuration is on `deploy/render-v1.0.1` at `eeabd5f769fbd7bc9550c1811ae2b7b0edab1295`. Since that commit, the hardening branch adds provider validation, per-cycle refresh and timeout controls, forecast validity labels, dependency and request-limit patches, artifact integrity verification, CI, research, and mobile fixes. The approved classifier, thresholds, evaluation, and historical asset remain unchanged.

## After explicit staging approval

1. With the approved checkpoint checked out, publish it with `git push origin HEAD:refs/heads/staging/hardening-9g`. In Render create a separate Blueprint using that branch and the custom path `render.staging.yaml`. Check that the only resources are the new **Free** web service `forsure-edi-staging-api` and **Static Site** `forsure-edi-staging`, with automatic deploys off. Confirm the account has enough included build, bandwidth, and free-hour quota for both deployments before applying. Keep the existing production Blueprint and URLs as they are.
2. API variable `FORSURE_DATA_URL` is `https://github.com/ameyatappe/EDI_PROJECT/releases/download/forsure-historical-v1/forsure-historical-v1.zip`. The Blueprint pins SHA-256 `44e9568d20a0d4b0501bb68c2c199b4ecb9c73c21a44b27ad783bbd80f92d209`.
3. Set API `CORS_ORIGINS` to `https://forsure-edi-staging.onrender.com` and frontend `VITE_API_BASE_URL` to `https://forsure-edi-staging-api.onrender.com`. Use the actual staging URLs if Render adds suffixes. Use an origin without a trailing slash and an API base without `/api`. Rebuild the static site if its API URL changes.
4. Confirm HTTP 200 from staging `/api/health`, including model and historical readiness. Verify live and replay, the ERA5 demos, 413/429 JSON and `Retry-After`, and success from the staging CORS origin. Exercise rate-limit exhaustion only on staging, using a temporarily smaller budget if needed, then restore 240 requests/minute. Test ordinary browser navigation before and after that check.

The API runs one Uvicorn worker with concurrency capped at 32. Proxy headers are disabled at Uvicorn, and the application rate limit is a shared process budget independent of source IP and forwarding headers. Health and CORS preflight are exempt. The build runs from the repository and starts from an allowlisted runtime directory. Research code and reports stay in the checkout and outside the runtime working tree. Research, training, legacy and test packages are absent from `requirements-render.txt`. The static service publishes `frontend/dist` only.

## Hosted acceptance measurements

- **Memory:** In staging **Metrics ? Application Metrics**, record idle and peak RAM in the same observation interval as the traffic test. Exercise the history route (500 rows), forecast, map and SHAP requests together. Check logs for restarts or OOM, and require headroom below the 512 MB cap. The local Windows working set is a comparison point. [Render metrics](https://render.com/docs/service-metrics)
- **Cold start:** Leave staging idle for at least 16 minutes with no probes or tabs. Open the staging frontend once. Record UTC start, time to healthy JSON and time until the first forecast renders, plus any retry or error. Repeat twice if the quota allows it. Confirm replay and explicit unavailability when the ephemeral live cache has been lost. [Render Free limits](https://render.com/docs/free)
- **Latency:** From the intended demo network, issue five warm samples each for health, seven-day forecast, map, SHAP and history. Then run a bounded wave of up to eight concurrent requests with a typical browser session active. Record p50/p95, status counts, `Retry-After`, CORS, provider attempt logs, and whether forecasts came from upstream, recent cache, or fallback. Stay below the 240/minute shared limit for normal traffic. Separate cold, warm, and upstream-refresh measurements.

Phase 9G local baseline: a fresh Windows environment with the production lock took 65.23 seconds to become ready. The second launch took 8.73 seconds. A local reverse proxy carried 16 mixed warmed requests at concurrency eight with 83.6 ms p50 and 151.3 ms p95. Peak API working set was 225.8 MiB. The local 413/429 test used a separate four-request budget and checked CORS and forwarding-header independence. Verify these behaviors on the actual Render staging edge before approving production.

## Rollback and restore

Production remains on the known-good commit above. If staging fails, remove or suspend the staging resources after review. For a future production rollback, use Render's Deploys tab to roll back both API and frontend to their matching known-good deploys, verify the URLs and environment values, and run health and both replay cases. If retained deploys are unavailable, manually deploy the known-good Git commit using its original Blueprint and the same pinned historical asset. Check that automatic deploys remain off. [Render rollback behavior](https://render.com/docs/rollbacks)

For local disaster recovery, verify the release ZIP against its SHA-256 sidecar, extract into a new directory, and verify the manifest's per-file digests. The updated backup includes the approved historical snapshot and source for the hardening checkpoint. Install dependencies and follow the root README for offline startup. The matching production rollback package is `artifacts/releases/forsure-render-rollback-eeabd5f769fb.zip`. It contains the exact currently deployed source and verified historical snapshot. Keep both new backups local and retain the published checksummed historical data ZIP separately.

On Windows, verify a software ZIP before extraction:

```powershell
$zip = Get-Item ./artifacts/releases/forsure-render-rollback-eeabd5f769fb.zip
$expected = ((Get-Content -LiteralPath ($zip.FullName + ".sha256") -Raw).Trim() -split "\s+", 2)[0]
if ((Get-FileHash -LiteralPath $zip.FullName).Hash -ne $expected) { throw "Release checksum mismatch" }
Expand-Archive -LiteralPath $zip.FullName -DestinationPath ./forsure-rollback-restored
```
