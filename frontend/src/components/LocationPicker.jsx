import React from "react";
import IndiaMap from "./IndiaMap";

/* ============================================================
   LocationPicker — full-page immersive India map matching the
   dashboard map, reusing IndiaMap with real TopoJSON boundaries,
   smooth zoom controls, state labels, and interactive pins.
   ============================================================ */
export default function LocationPicker({ show, onPick }) {
  return (
    <div className={`fd-location-stage${show ? " show" : ""}`}>
      {/* Background ambient coordinate grid */}
      <div className="fd-location-bg-grid" aria-hidden="true" />

      <div className="fd-location-head">
        <div className="eyebrow">ForSURE · Meteorological Intelligence</div>
        <h2>Select Region to Launch Dashboard</h2>
        <p>Explore medium-range forecast reliability, ensemble spread, and bust risk across India.</p>
      </div>

      <div className="fd-location-map-wrap">
        <IndiaMap onSelect={onPick} isPicker />
      </div>
    </div>
  );
}
