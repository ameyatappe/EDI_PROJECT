import React, { useMemo } from "react";
import { getHourly, weatherIconFor } from "../data";

/* ============================================================
   Today's hour-by-hour forecast, presented as a continuously,
   smoothly auto-scrolling timeline (pauses on hover/focus so it
   can still be read). The slot list is duplicated once so the
   CSS marquee loops seamlessly.
   ============================================================ */
export default function TodayTimeline({ regionId }) {
  const hourly = useMemo(() => getHourly(regionId), [regionId]);
  const loop = [...hourly, ...hourly];

  return (
    <div className="panel timeline-panel">
      <div className="panel-head">
        <span className="panel-title">TODAY'S FORECAST TIMELINE</span>
        <span className="sub">hover to pause</span>
      </div>
      <div className="timeline-viewport">
        <div className="timeline-track" style={{ "--slot-count": hourly.length }}>
          {loop.map((h, i) => (
            <div className="timeline-slot" key={i}>
              <div className="ts-hour">{h.label}</div>
              <div className="ts-icon">{weatherIconFor(h.condition)}</div>
              <div className="ts-temp">{h.temp}°</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
