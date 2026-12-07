import React, { useState } from "react";
import { ComposableMap, Geographies, Geography, Marker, ZoomableGroup } from "react-simple-maps";
import { geoCentroid } from "d3-geo";
import indiaTopo from "../india-topo.json";
import { REGIONS, getDay, riskTier } from "../data";

/* ============================================================
   Real India Map — rendered from authentic India States TopoJSON
   using react-simple-maps and d3-geo.
   - Accurately-shaped Indian state boundaries
   - On-map state / region labels (pointer-events: none)
   - Proper grab/grabbing/pointer cursors without jitter
   - Visible location names on all pins (Dashboard & Picker)
   - Smooth animated zoom in / zoom out controls & wheel zoom
   - Nagpur placed in Maharashtra
   ============================================================ */

const STATE_LABELS = {
  "Andaman & Nicobar Island": "A & N",
  "Andhra Pradesh": "Andhra",
  "Arunanchal Pradesh": "Arunachal",
  "Assam": "Assam",
  "Bihar": "Bihar",
  "Chhattisgarh": "Chhattisgarh",
  "Puducherry": "Puducherry",
  "Punjab": "Punjab",
  "Rajasthan": "Rajasthan",
  "Sikkim": "Sikkim",
  "Tamil Nadu": "Tamil Nadu",
  "Chandigarh": "",
  "Telangana": "Telangana",
  "Tripura": "Tripura",
  "Uttar Pradesh": "Uttar Pradesh",
  "Uttarakhand": "Uttarakhand",
  "West Bengal": "West Bengal",
  "Odisha": "Odisha",
  "Dadara & Nagar Havelli": "DNH",
  "Daman & Diu": "Daman",
  "Goa": "Goa",
  "Gujarat": "Gujarat",
  "Haryana": "Haryana",
  "Himachal Pradesh": "Himachal",
  "Jammu & Kashmir": "J&K",
  "Jharkhand": "Jharkhand",
  "Karnataka": "Karnataka",
  "Kerala": "Kerala",
  "Lakshadweep": "Lakshadweep",
  "Madhya Pradesh": "Madhya Pradesh",
  "Maharashtra": "Maharashtra",
  "Manipur": "Manipur",
  "Meghalaya": "Meghalaya",
  "Mizoram": "Mizoram",
  "Nagaland": "Nagaland",
  "NCT of Delhi": "Delhi",
};

export default function IndiaMap({ selectedId, onSelect, day = 1, isPicker = false }) {
  const initialPosition = isPicker
    ? { coordinates: [82.5, 22], zoom: 1.2 }
    : { coordinates: [82.5, 22], zoom: 1 };

  const [position, setPosition] = useState(initialPosition);
  const [isZooming, setIsZooming] = useState(false);

  const handleZoomIn = () => {
    setIsZooming(true);
    setPosition((pos) => ({
      ...pos,
      zoom: Math.min(pos.zoom * 1.5, 5),
    }));
    setTimeout(() => setIsZooming(false), 420);
  };

  const handleZoomOut = () => {
    setIsZooming(true);
    setPosition((pos) => ({
      ...pos,
      zoom: Math.max(pos.zoom / 1.5, 1),
    }));
    setTimeout(() => setIsZooming(false), 420);
  };

  const handleReset = () => {
    setIsZooming(true);
    setPosition(initialPosition);
    setTimeout(() => setIsZooming(false), 420);
  };

  const handleMoveEnd = (pos) => {
    setPosition(pos);
  };

  return (
    <div className={`map-wrap india-map${isPicker ? " picker-mode" : ""}`}>
      {/* Zoom In/Out Controls with smooth animated transitions */}
      <div className="map-zoom-controls" aria-label="Map Zoom Controls">
        <button type="button" onClick={handleZoomIn} title="Zoom in" aria-label="Zoom in">
          +
        </button>
        <button type="button" onClick={handleZoomOut} title="Zoom out" aria-label="Zoom out">
          −
        </button>
        <button type="button" onClick={handleReset} title="Reset zoom" aria-label="Reset zoom">
          ⟲
        </button>
      </div>

      <ComposableMap
        projection="geoMercator"
        projectionConfig={{
          scale: 1020,
          center: [82.5, 22],
        }}
        width={800}
        height={600}
        className="india-svg"
      >
        <ZoomableGroup
          zoom={position.zoom}
          center={position.coordinates}
          onMoveEnd={handleMoveEnd}
          className={`rsm-zoomable-group ${isZooming ? "smooth-zoom" : ""}`}
          minZoom={1}
          maxZoom={6}
        >
          {/* Authentic India State Polygons */}
          <Geographies geography={indiaTopo}>
            {({ geographies }) => (
              <>
                {geographies.map((geo) => (
                  <Geography
                    key={geo.rsmKey}
                    geography={geo}
                    className="india-state-poly"
                    fill="#0a1727"
                    stroke="rgba(80, 140, 205, 0.45)"
                    strokeWidth={0.7}
                    style={{
                      default: { outline: "none", cursor: "grab" },
                      hover: {
                        fill: "#142d4a",
                        stroke: "#5ec8ff",
                        strokeWidth: 1.1,
                        outline: "none",
                        cursor: "grab",
                      },
                      pressed: { outline: "none", cursor: "grabbing" },
                    }}
                  />
                ))}

                {/* State/Region Names shown directly on the map (pointer-events none) */}
                {geographies.map((geo) => {
                  const name = geo.properties?.name;
                  if (!name) return null;
                  const centroid = geoCentroid(geo);
                  if (!centroid || isNaN(centroid[0]) || isNaN(centroid[1])) return null;
                  const label = STATE_LABELS[name] ?? name;
                  if (!label) return null;

                  return (
                    <Marker
                      key={`label-${geo.rsmKey}`}
                      coordinates={centroid}
                      style={{ pointerEvents: "none", userSelect: "none" }}
                    >
                      <text
                        textAnchor="middle"
                        alignmentBaseline="central"
                        className="state-map-label"
                        style={{ pointerEvents: "none", userSelect: "none" }}
                      >
                        {label}
                      </text>
                    </Marker>
                  );
                })}
              </>
            )}
          </Geographies>

          {/* Region Pins for LocationPicker mode */}
          {isPicker &&
            REGIONS.map((r) => (
              <Marker
                key={r.id}
                coordinates={[r.lon, r.lat]}
                className="fd-location-pin"
                onClick={() => onSelect(r.id)}
                style={{ cursor: "pointer" }}
              >
                <circle r={12} className="fd-location-halo" />
                <circle r={4.5} className="fd-location-dot" />
                <g className="fd-location-card" style={{ pointerEvents: "none" }}>
                  <rect x={8} y={-15} width={84} height={30} rx={5} className="fd-location-card-bg" />
                  <text x={16} y={-2} className="fd-loc-name">
                    {r.name}
                  </text>
                  <text x={16} y={9} className="fd-loc-state">
                    {r.state}
                  </text>
                </g>
              </Marker>
            ))}

          {/* Region Pins for Dashboard mode */}
          {!isPicker && (
            <>
              {REGIONS.map((r) => {
                if (r.id === selectedId) return null;
                const d = getDay(r.id, day);
                const t = riskTier(d.bustProbability);
                const badgeWidth = r.name.length * 7 + 12;

                return (
                  <Marker
                    key={r.id}
                    coordinates={[r.lon, r.lat]}
                    className="india-marker"
                    onClick={() => onSelect(r.id)}
                    style={{ cursor: "pointer" }}
                  >
                    <circle r={4.5} className={`marker-dot marker-${t}`} />
                    <g className="pin-badge" style={{ pointerEvents: "none" }}>
                      <rect
                        x={-(badgeWidth / 2)}
                        y={-22}
                        width={badgeWidth}
                        height={15}
                        rx={3.5}
                        className="pin-badge-bg"
                      />
                      <text textAnchor="middle" y={-11} className="pin-city-label">
                        {r.name}
                      </text>
                    </g>
                    <title>{`${r.name}, ${r.state} · Day ${day}: ${d.bustProbability}% bust risk`}</title>
                  </Marker>
                );
              })}

              {(() => {
                const r = REGIONS.find((x) => x.id === selectedId) || REGIONS[0];
                const d = getDay(r.id, day);
                const t = riskTier(d.bustProbability);
                const badgeWidth = r.name.length * 7.5 + 16;

                return (
                  <Marker
                    key={r.id}
                    coordinates={[r.lon, r.lat]}
                    className="india-marker selected"
                    style={{ cursor: "pointer" }}
                  >
                    <circle r={14} className={`marker-pulse marker-${t}`} />
                    <circle r={6.5} className={`marker-dot marker-${t} marker-dot-selected`} />
                    <g className="pin-badge" style={{ pointerEvents: "none" }}>
                      <rect
                        x={-(badgeWidth / 2)}
                        y={-25}
                        width={badgeWidth}
                        height={17}
                        rx={4}
                        className="pin-badge-bg-selected"
                      />
                      <text textAnchor="middle" y={-13} className="pin-city-label pin-city-selected">
                        {r.name}
                      </text>
                    </g>
                    <title>{`${r.name}, ${r.state} · Day ${day} selected`}</title>
                  </Marker>
                );
              })()}
            </>
          )}
        </ZoomableGroup>
      </ComposableMap>

      {!isPicker && (
        <div className="india-callout">
          {(() => {
            const r = REGIONS.find((x) => x.id === selectedId) || REGIONS[0];
            return (
              <>
                <span className="callout-name">{r.name}</span>
                <span className="callout-sub">{r.state}</span>
              </>
            );
          })()}
        </div>
      )}
    </div>
  );
}
