# Five-minute demonstration

Before presenting, follow the [startup instructions](README.md#release-startup-and-demonstration). Check the frontend and API health. Start the backend in live mode when the provider is reachable, and keep the extracted historical assets available.

| Time | Action and talking point |
| --- | --- |
| 0:00-0:50 | Open the globe and select a city. In **Live Forecast**, show the initialization, freshness and 24-hour IFS weather summaries. Change the lead on the seven-day forecast and show the same cycle on the regional map. If the provider fails, explain the displayed cache status or switch to replay. |
| 0:50-2:00 | Switch to **Historical Replay**, select **1 November 2025**, **Guwahati**, lead **1**. Show the heavy-rain background and **52.8%** calibrated bust probability. In **Historical analysis**, show **72.8 mm** forecast, **39.2 mm** ERA5, and **-33.6 mm** signed error. The absolute error exceeds 20 mm. |
| 2:00-2:45 | Replay **15 October 2025**, **Mumbai**, lead **1**. IFS and ERA5 each give **0.2 mm**. History confirms zero error and no verified bust. |
| 2:45-3:35 | Return to the Guwahati case and open **AI forecast analysis**. Point out positive and negative SHAP contributions. The contributions explain the raw model log-odds before probability calibration. |
| 3:35-5:00 | Open **Model performance**. Highlight 49 verified busts across 3,220 held-out rows, 17 detected busts, 20 false positives and 32 missed busts. Mention the 45.9% precision and 34.7% recall before discussing limitations. |

For an entirely offline demonstration, start the backend with `FORECAST_MODE=offline` and begin with Guwahati. Explain that the archive contains genuine issued forecasts and that ERA5 supplies a gridded verification reference. Present the outputs as research estimates.
