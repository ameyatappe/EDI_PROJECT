import React, { useState } from "react";
import { ComposableMap, Geographies, Geography, Marker, ZoomableGroup } from "react-simple-maps";
import indiaTopo from "../india-topo.json";

export default function IndiaMap({ markers, city, onSelect, children }) {
  const [position, setPosition] = useState({ coordinates: [82, 23], zoom: 1 });
  function changeZoom(delta) {
    setPosition((previous) => ({ ...previous, zoom: Math.max(1, Math.min(3, previous.zoom + delta)) }));
  }
  return <div className="india-map">
    <div className="zoom-controls" aria-label="Map zoom">
      <button aria-label="Zoom in" onClick={() => changeZoom(0.5)}>+</button>
      <button aria-label="Zoom out" onClick={() => changeZoom(-0.5)}>−</button>
    </div>
    <ComposableMap width={650} height={580} projection="geoMercator" projectionConfig={{ center: [82, 23], scale: 890 }} aria-label="India map with five evaluated city markers">
      <ZoomableGroup center={position.coordinates} zoom={position.zoom} maxZoom={3} onMoveEnd={setPosition}>
        <Geographies geography={indiaTopo}>{({ geographies }) => geographies.map((geo) =>
          <Geography key={geo.rsmKey} geography={geo} fill="#dae8f1" stroke="#fcfdff" strokeWidth={0.75}
            tabIndex={-1} style={{ default: { outline: "none" }, hover: { outline: "none" }, pressed: { outline: "none" } }} />
        )}</Geographies>
        {markers.map(({ geometry, properties: row }) => {
          const selected = city === row.city;
          const tone = row.risk_level === "BUST_FLAGGED" ? "#b33344" :
            row.risk_level === "BELOW_THRESHOLD" ? "#136f69" : "#697886";
          return <Marker key={row.city} coordinates={geometry.coordinates} tabIndex={0} role="button"
            className="map-marker" aria-label={`Select ${row.city}`} aria-pressed={selected}
            onClick={() => onSelect(row.city)} onKeyDown={(event) => {
              if (event.key === "Enter" || event.key === " ") { event.preventDefault(); onSelect(row.city); }
            }}>
            {selected && <circle r={13} fill={tone} opacity={0.24} />}
            <circle r={7} fill={tone} stroke="white" strokeWidth={2} />
            <text x={row.city === "Mumbai" ? -12 : 12} y={row.city === "Pune" ? 12 : 4}
              textAnchor={row.city === "Mumbai" ? "end" : "start"} className="map-label">{row.city}</text>
          </Marker>;
        })}
      </ZoomableGroup>
    </ComposableMap>
    {children}
  </div>;
}
