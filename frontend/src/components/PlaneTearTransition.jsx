import React, { useEffect, useState } from "react";
import { REGIONS } from "../data";
import {
  INDIA_PATH_D,
  INDIA_VIEWBOX,
  INDIA_STATES,
  INDIA_STATE_BORDERS,
  projectLatLon,
} from "../india-path";
import WeatherAudio from "../weather-audio";

/* ============================================================
   PlaneTearTransition — smooth, cinematic diagonal page tear.
   A realistic twin-turbofan jet airliner takes off from lower-left,
   smoothly slicing across the webpage at a steady velocity.
   The page splits smoothly along realistic paper flaps that peel
   back in 3D to reveal the live dashboard.
   NO laser highlight or cut seam is shown after the cut.
   ============================================================ */

export default function PlaneTearTransition({ selectedId, onComplete }) {
  const [animating, setAnimating] = useState(false);

  useEffect(() => {
    const rAF = requestAnimationFrame(() => setAnimating(true));
    WeatherAudio.playJetTakeoff?.();

    // Slower, steady physical separation timing (2200ms)
    const timer = setTimeout(() => {
      onComplete?.();
    }, 2200);

    return () => {
      cancelAnimationFrame(rAF);
      clearTimeout(timer);
    };
  }, [onComplete]);

  // Exact monochromatic map content rendered on both separating flaps
  const renderLocationContent = () => (
    <div className="fd-tear-content">
      <div className="fd-location-bg-grid" aria-hidden="true" />
      <div className="fd-location-head">
        <div className="eyebrow">ForSURE · Meteorological Intelligence</div>
        <h2>Select Region to Launch Dashboard</h2>
        <p>Explore medium-range forecast reliability, ensemble spread, and bust risk across India.</p>
      </div>

      <div className="fd-location-map-wrap">
        <svg viewBox={INDIA_VIEWBOX} className="fd-location-svg" preserveAspectRatio="xMidYMid meet">
          <defs>
            <linearGradient id="tear-mono-land" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#0a182b" />
              <stop offset="50%" stopColor="#0e1f37" />
              <stop offset="100%" stopColor="#071220" />
            </linearGradient>
          </defs>

          {/* Coordinate Graticule Grid */}
          <g className="fd-location-graticule" stroke="rgba(120, 170, 220, 0.07)" strokeWidth="0.04" strokeDasharray="0.2 0.3">
            <line x1="65" y1="-10" x2="98" y2="-10" />
            <line x1="65" y1="-15" x2="98" y2="-15" />
            <line x1="65" y1="-20" x2="98" y2="-20" />
            <line x1="65" y1="-25" x2="98" y2="-25" />
            <line x1="65" y1="-30" x2="98" y2="-30" />
            <line x1="65" y1="-35" x2="98" y2="-35" />

            <line x1="70" y1="-37" x2="70" y2="-7" />
            <line x1="75" y1="-37" x2="75" y2="-7" />
            <line x1="80" y1="-37" x2="80" y2="-7" />
            <line x1="85" y1="-37" x2="85" y2="-7" />
            <line x1="90" y1="-37" x2="90" y2="-7" />
            <line x1="95" y1="-37" x2="95" y2="-7" />
          </g>

          {/* Coastal Subtle Glow */}
          <path d={INDIA_PATH_D} className="fd-location-coastal-glow" />

          {/* Base Landmass */}
          <path d={INDIA_PATH_D} className="fd-location-outline" fill="url(#tear-mono-land)" />

          {/* Monochromatic State Polygons */}
          <g className="fd-location-states-group">
            {INDIA_STATES.map((st) => (
              <path
                key={st.id}
                d={st.d}
                fill={st.fillTone}
                stroke="rgba(80, 140, 195, 0.38)"
                strokeWidth="0.065"
                strokeLinejoin="round"
              />
            ))}
          </g>

          {/* Internal State Borders */}
          <g className="fd-location-state-borders">
            {INDIA_STATE_BORDERS.map((d, i) => (
              <path key={i} d={d} className="fd-location-state-border" />
            ))}
          </g>

          {/* Region Pins */}
          {REGIONS.map((r) => {
            const p = projectLatLon(r.lat, r.lon);
            const isSelected = r.id === selectedId;
            return (
              <g
                key={r.id}
                className={`fd-location-pin ${isSelected ? "selected" : ""}`}
                transform={`translate(${p.x} ${p.y})`}
              >
                <circle r={isSelected ? "2.0" : "1.3"} className={`fd-location-halo ${isSelected ? "beacon" : ""}`} />
                <circle r={isSelected ? "0.65" : "0.48"} className="fd-location-dot" />
                <rect x="0.6" y="-1.5" width="6.2" height="1.9" rx="0.4" className="fd-location-card-bg" />
                <text x="0.9" y="-0.4" className="fd-location-label">
                  {r.name}
                </text>
                <text x="0.9" y="0.25" className="fd-location-sublabel">
                  {r.state}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );

  return (
    <div className={`fd-tear-viewport ${animating ? "active" : ""}`} aria-hidden="true">
      {/* SVG Clip Path Definitions for Clean Paper Tear Flaps */}
      <svg className="fd-tear-defs" width="0" height="0" aria-hidden="true">
        <defs>
          {/* Top Flap Cut (Upper half above diagonal) */}
          <clipPath id="tear-clip-top" clipPathUnits="objectBoundingBox">
            <path d="M 0,0 L 1,0 L 1,0.22 L 0.94,0.25 L 0.88,0.28 L 0.82,0.32 L 0.76,0.36 L 0.70,0.40 L 0.64,0.44 L 0.58,0.48 L 0.52,0.52 L 0.46,0.56 L 0.40,0.60 L 0.34,0.64 L 0.28,0.68 L 0.22,0.72 L 0.16,0.76 L 0.10,0.80 L 0.05,0.84 L 0,0.88 Z" />
          </clipPath>

          {/* Bottom Flap Cut (Lower half below diagonal) */}
          <clipPath id="tear-clip-bottom" clipPathUnits="objectBoundingBox">
            <path d="M 0,0.88 L 0.05,0.84 L 0.10,0.80 L 0.16,0.76 L 0.22,0.72 L 0.28,0.68 L 0.34,0.64 L 0.40,0.60 L 0.46,0.56 L 0.52,0.52 L 0.58,0.48 L 0.64,0.44 L 0.70,0.40 L 0.76,0.36 L 0.82,0.32 L 0.88,0.28 L 0.94,0.25 L 1,0.22 L 1,1 L 0,1 Z" />
          </clipPath>

          {/* Airliner Metallic Hull Gradient */}
          <linearGradient id="airliner-body" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#ffffff" />
            <stop offset="35%" stopColor="#e9f2fa" />
            <stop offset="70%" stopColor="#cadbe8" />
            <stop offset="100%" stopColor="#9cb5ca" />
          </linearGradient>

          {/* Wing Top Gradient */}
          <linearGradient id="airliner-wing" x1="0%" y1="50%" x2="100%" y2="50%">
            <stop offset="0%" stopColor="#b4cbdb" />
            <stop offset="50%" stopColor="#dce9f4" />
            <stop offset="100%" stopColor="#ffffff" />
          </linearGradient>

          {/* Engine Turbofan Metallic Cowling */}
          <linearGradient id="engine-grad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#3d4f5f" />
            <stop offset="40%" stopColor="#9cb5ca" />
            <stop offset="70%" stopColor="#ffffff" />
            <stop offset="100%" stopColor="#2c3a47" />
          </linearGradient>

          {/* Cockpit Windscreen Glass */}
          <linearGradient id="windscreen-glass" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#1e3a5f" />
            <stop offset="50%" stopColor="#4bb3fd" />
            <stop offset="100%" stopColor="#13273e" />
          </linearGradient>
        </defs>
      </svg>

      {/* Flap 1: Top-Left Torn Piece */}
      <div className="fd-tear-flap fd-tear-flap-top">
        <div className="fd-tear-inner">{renderLocationContent()}</div>
        <div className="fd-tear-curl-shadow top" />
        <div className="fd-tear-edge-border top" />
      </div>

      {/* Flap 2: Bottom-Right Torn Piece */}
      <div className="fd-tear-flap fd-tear-flap-bottom">
        <div className="fd-tear-inner">{renderLocationContent()}</div>
        <div className="fd-tear-curl-shadow bottom" />
        <div className="fd-tear-edge-border bottom" />
      </div>

      {/* Realistic Jet Airliner taking off diagonally across the tear (No laser line) */}
      <div className="fd-tear-aircraft-wrapper">
        {/* Aerodynamic Engine Wake Contrails */}
        <div className="fd-contrail fd-contrail-left" />
        <div className="fd-contrail fd-contrail-right" />

        {/* Realistic Twin-Turbofan Jet Airliner SVG */}
        <svg
          className="fd-jet-svg"
          viewBox="0 0 240 160"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          {/* Aerodynamic Heat Haze */}
          <ellipse cx="65" cy="55" rx="14" ry="4" fill="rgba(140, 200, 255, 0.2)" filter="blur(2px)" />
          <ellipse cx="65" cy="105" rx="14" ry="4" fill="rgba(140, 200, 255, 0.2)" filter="blur(2px)" />

          {/* Horizontal Stabilizers */}
          <path
            d="M 52,80 L 18,52 L 12,56 L 28,80 L 12,104 L 18,108 L 52,80 Z"
            fill="url(#airliner-wing)"
            stroke="#8eaec5"
            strokeWidth="0.8"
          />

          {/* Left Port Swept Main Wing */}
          <path
            d="M 138,76 L 68,14 L 60,16 L 64,26 L 86,77 Z"
            fill="url(#airliner-wing)"
            stroke="#7d9db5"
            strokeWidth="0.9"
          />
          <path d="M 68,14 L 62,8 L 60,16 Z" fill="#4bb3fd" />

          {/* Right Starboard Swept Main Wing */}
          <path
            d="M 138,84 L 68,146 L 60,144 L 64,134 L 86,83 Z"
            fill="url(#airliner-wing)"
            stroke="#7d9db5"
            strokeWidth="0.9"
          />
          <path d="M 68,146 L 62,152 L 60,144 Z" fill="#4bb3fd" />

          {/* Turbofan Engine Nacelles */}
          <g transform="translate(85, 48)">
            <rect x="0" y="0" width="28" height="12" rx="4" fill="url(#engine-grad)" stroke="#678a9f" strokeWidth="0.8" />
            <ellipse cx="28" cy="6" rx="2" ry="5.5" fill="#1b2a38" />
            <ellipse cx="0" cy="6" rx="2" ry="5.5" fill="#203345" />
            <rect x="10" y="10" width="10" height="4" fill="#678a9f" />
          </g>

          <g transform="translate(85, 100)">
            <rect x="0" y="0" width="28" height="12" rx="4" fill="url(#engine-grad)" stroke="#678a9f" strokeWidth="0.8" />
            <ellipse cx="28" cy="6" rx="2" ry="5.5" fill="#1b2a38" />
            <ellipse cx="0" cy="6" rx="2" ry="5.5" fill="#203345" />
            <rect x="10" y="-2" width="10" height="4" fill="#678a9f" />
          </g>

          {/* Aerodynamic Fuselage */}
          <path
            d="M 224,80 C 218,72 185,69 135,69 C 75,69 36,73 22,78 C 18,79 18,81 22,82 C 36,87 75,91 135,91 C 185,91 218,88 224,80 Z"
            fill="url(#airliner-body)"
            stroke="#a9c4d9"
            strokeWidth="0.9"
          />

          {/* Fuselage Spine Highlight */}
          <path
            d="M 220,80 C 214,75 185,73 135,73 C 85,73 45,76 30,79 C 45,78 85,77 135,77 C 185,77 214,78 220,80 Z"
            fill="#ffffff"
            opacity="0.9"
          />

          {/* Cockpit Windows */}
          <path d="M 206,77 L 198,75 L 196,78 L 204,79 Z" fill="url(#windscreen-glass)" stroke="#1b2e44" strokeWidth="0.5" />
          <path d="M 206,83 L 198,85 L 196,82 L 204,81 Z" fill="url(#windscreen-glass)" stroke="#1b2e44" strokeWidth="0.5" />

          {/* Passenger Window Rows */}
          {Array.from({ length: 14 }).map((_, i) => (
            <g key={i}>
              <circle cx={72 + i * 8.2} cy={76.5} r={1.05} fill="#1d3148" />
              <circle cx={72 + i * 8.2} cy={83.5} r={1.05} fill="#1d3148" />
            </g>
          ))}

          {/* Navigation Beacons */}
          <circle cx="68" cy="14" r="1.6" fill="#ff3838" />
          <circle cx="68" cy="146" r="1.6" fill="#2ed573" />
          <circle cx="223" cy="80" r="1.8" fill="#ffffff" />
        </svg>
      </div>
    </div>
  );
}
