// Themes summarize a forecast window. They are independent of ML bust risk.
export function weatherCondition(row, hourly = null) {
  const rain = row?.forecast_rainfall_mm;
  const cloud = row?.weather?.cloud_mean_pct;
  if (hourly?.verified === true) {
    if ([95, 96, 99].includes(hourly.weatherCode)) return ["storm", "Thunderstorm"];
    if ([45, 48].includes(hourly.weatherCode)) return ["fog", "Fog"];
    if (hourly.weatherCode === 0 && hourly.isDay === false) return ["night", "Clear night"];
  }
  if (!Number.isFinite(rain) || rain < 0) return ["neutral", "Weather unavailable"];
  if (rain >= 35) return ["heavy", "Heavy precipitation"];
  if (rain >= 10) return ["rain", "Moderate precipitation"];
  if (rain >= 0.2) return ["drizzle", "Light precipitation"];
  if (!Number.isFinite(cloud) || cloud < 0 || cloud > 100) return ["neutral", "Sky conditions unavailable"];
  if (cloud >= 75) return ["overcast", "Overcast"];
  if (cloud >= 25) return ["partly", "Partly cloudy"];
  return ["clear", "Mostly clear"];
}
