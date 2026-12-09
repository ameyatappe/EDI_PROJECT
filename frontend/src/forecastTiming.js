export function forecastWindowStatus(record, now = Date.now()) {
  const start = Date.parse(record.accumulation_start_utc);
  const end = Date.parse(record.accumulation_end_utc || record.forecast_valid_utc);
  if (record.forecast_window_status === "elapsed" || now >= end) return "elapsed";
  if (Number.isFinite(start) && now < start) {
    return record.forecast_window_status === "in_progress" ? "in_progress" : "upcoming";
  }
  if (Number.isFinite(end)) return "in_progress";
  return record.forecast_window_status;
}
