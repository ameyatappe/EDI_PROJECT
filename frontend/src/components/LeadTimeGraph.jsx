import React, { useMemo, useRef, useState } from "react";
import { riskTier, weatherIconFor } from "../data";

/* ============================================================
   LeadTimeGraph — 10-Day Forecast Bust Probability Line Graph
   - True mathematical slope: slopes up when next day bust is higher,
     slopes down when lower
   - Smooth scale/height expansion on hover
   - Custom glowing circle cursor over the line
   - Pointer tracking to nearest day: highlights active point, dims others
   - Live updates selectedDay to drive cards & map below
   - Horizontally scrollable container with revealable dates
   ============================================================ */

export default function LeadTimeGraph({ forecast, selectedDay, onSelectDay }) {
  const containerRef = useRef(null);
  const scrollWrapRef = useRef(null);
  const svgRef = useRef(null);

  const [isHovered, setIsHovered] = useState(false);
  const [isLineHovered, setIsLineHovered] = useState(false);
  const [cursorPos, setCursorPos] = useState({ x: 0, y: 0 });
  const [hoveredIdx, setHoveredIdx] = useState(null);
  const [hasScrolled, setHasScrolled] = useState(false);

  // SVG coordinate dimensions
  const SVG_WIDTH = 1000;
  const SVG_HEIGHT = 140;
  const PAD_X = 60;
  const PAD_TOP = 25;
  const PAD_BOTTOM = 35;
  const AVAIL_H = SVG_HEIGHT - PAD_TOP - PAD_BOTTOM;

  // Calculate coordinates for all 10 days
  const points = useMemo(() => {
    if (!forecast || forecast.length === 0) return [];
    const count = forecast.length;
    const stepX = (SVG_WIDTH - PAD_X * 2) / Math.max(1, count - 1);

    return forecast.map((d, i) => {
      const x = PAD_X + i * stepX;
      // Invert Y so higher probability = higher on the graph (lower Y coordinate)
      const pct = Math.max(0, Math.min(100, d.bustProbability));
      const y = PAD_TOP + (1 - pct / 100) * AVAIL_H;
      const tier = riskTier(d.bustProbability);

      return {
        ...d,
        index: i,
        x,
        y,
        tier,
      };
    });
  }, [forecast]);

  // Construct monotonic cubic bezier curve that passes through each point exactly
  const { linePath, areaPath } = useMemo(() => {
    if (points.length === 0) return { linePath: "", areaPath: "" };

    let path = `M ${points[0].x.toFixed(2)} ${points[0].y.toFixed(2)}`;
    for (let i = 0; i < points.length - 1; i++) {
      const p0 = points[i];
      const p1 = points[i + 1];
      const dx = (p1.x - p0.x) / 2.6;
      // Strict slope adherence: tangent at p0 and p1
      const cp1x = p0.x + dx;
      const cp1y = p0.y;
      const cp2x = p1.x - dx;
      const cp2y = p1.y;
      path += ` C ${cp1x.toFixed(2)} ${cp1y.toFixed(2)}, ${cp2x.toFixed(2)} ${cp2y.toFixed(2)}, ${p1.x.toFixed(2)} ${p1.y.toFixed(2)}`;
    }

    const last = points[points.length - 1];
    const first = points[0];
    const area = `${path} L ${last.x.toFixed(2)} ${SVG_HEIGHT - 6} L ${first.x.toFixed(2)} ${SVG_HEIGHT - 6} Z`;

    return { linePath: path, areaPath: area };
  }, [points]);

  // Handle pointer movement over the graph line
  const handlePointerMove = (e) => {
    if (!svgRef.current || !containerRef.current) return;
    const containerRect = containerRef.current.getBoundingClientRect();
    const svgRect = svgRef.current.getBoundingClientRect();

    // Track cursor relative to container for styled circle cursor
    setCursorPos({
      x: e.clientX - containerRect.left,
      y: e.clientY - containerRect.top,
    });
    setIsLineHovered(true);

    // Compute SVG coordinate space X position
    const mouseSvgX = ((e.clientX - svgRect.left) / svgRect.width) * SVG_WIDTH;

    // Find nearest day point
    let nearestIdx = 0;
    let minDist = Infinity;
    points.forEach((pt, i) => {
      const dist = Math.abs(pt.x - mouseSvgX);
      if (dist < minDist) {
        minDist = dist;
        nearestIdx = i;
      }
    });

    setHoveredIdx(nearestIdx);
    if (points[nearestIdx] && onSelectDay) {
      onSelectDay(points[nearestIdx].day);
    }
  };

  const handlePointerLeave = () => {
    setIsLineHovered(false);
    setHoveredIdx(null);
  };

  const handleScroll = (e) => {
    if (e.currentTarget.scrollLeft > 15) {
      setHasScrolled(true);
    } else {
      setHasScrolled(false);
    }
  };

  // Active target point (hovered or selected)
  const activeDayIndex = hoveredIdx !== null ? hoveredIdx : points.findIndex((p) => p.day === selectedDay);
  const activePoint = points[activeDayIndex >= 0 ? activeDayIndex : 0];

  return (
    <div
      ref={containerRef}
      className={`lead-graph-panel${isHovered ? " expanded" : ""}`}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => {
        setIsHovered(false);
        handlePointerLeave();
      }}
    >
      {/* Custom circle cursor following pointer over the line */}
      {isLineHovered && (
        <div
          className="lead-custom-cursor"
          style={{
            transform: `translate3d(${cursorPos.x}px, ${cursorPos.y}px, 0) translate(-50%, -50%)`,
          }}
        />
      )}

      {/* Header with status badge */}
      <div className="lead-graph-head">
        <span className="lead-graph-title">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M3 12h4l3-8 4 16 3-8h4" />
          </svg>
          10-DAY FORECAST BUST PROBABILITY CURVE
        </span>
        <span className="lead-graph-hint">
          {isHovered ? "Scroll leftward to reveal dates · Move across line to sweep lead days" : "Hover to inspect & scale"}
        </span>
      </div>

      {/* Horizontally scrollable container */}
      <div
        ref={scrollWrapRef}
        className="lead-graph-scroll-wrap"
        onScroll={handleScroll}
      >
        <div className="lead-graph-inner" style={{ minWidth: 980 }}>
          <svg
            ref={svgRef}
            viewBox={`0 0 ${SVG_WIDTH} ${SVG_HEIGHT}`}
            className="lead-graph-svg"
            onPointerMove={handlePointerMove}
            onPointerLeave={handlePointerLeave}
          >
            <defs>
              {/* Area gradient */}
              <linearGradient id="leadAreaGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--info)" stopOpacity="0.32" />
                <stop offset="60%" stopColor="var(--info)" stopOpacity="0.08" />
                <stop offset="100%" stopColor="var(--info)" stopOpacity="0" />
              </linearGradient>

              {/* Line gradient */}
              <linearGradient id="leadLineGrad" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" stopColor="#38bdf8" />
                <stop offset="50%" stopColor="#60a5fa" />
                <stop offset="100%" stopColor="#f59e0b" />
              </linearGradient>

              {/* Guide blur */}
              <filter id="glowFilter" x="-30%" y="-30%" width="160%" height="160%">
                <feGaussianBlur in="SourceGraphic" stdDeviation="3" />
              </filter>
            </defs>

            {/* Horizontal baseline guides */}
            <line
              x1={PAD_X}
              y1={PAD_TOP}
              x2={SVG_WIDTH - PAD_X}
              y2={PAD_TOP}
              stroke="rgba(255,255,255,0.06)"
              strokeDasharray="4 4"
            />
            <line
              x1={PAD_X}
              y1={PAD_TOP + AVAIL_H / 2}
              x2={SVG_WIDTH - PAD_X}
              y2={PAD_TOP + AVAIL_H / 2}
              stroke="rgba(255,255,255,0.06)"
              strokeDasharray="4 4"
            />
            <line
              x1={PAD_X}
              y1={SVG_HEIGHT - PAD_BOTTOM}
              x2={SVG_WIDTH - PAD_X}
              y2={SVG_HEIGHT - PAD_BOTTOM}
              stroke="rgba(255,255,255,0.08)"
            />

            {/* Area Fill */}
            <path d={areaPath} fill="url(#leadAreaGrad)" className="lead-graph-area" />

            {/* Glow line */}
            <path
              d={linePath}
              fill="none"
              stroke="var(--info)"
              strokeWidth={5}
              opacity={0.35}
              filter="url(#glowFilter)"
            />

            {/* Main Crisp Line Graph */}
            <path
              d={linePath}
              fill="none"
              stroke="url(#leadLineGrad)"
              strokeWidth={2.8}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="lead-graph-line"
            />

            {/* Active vertical guide line */}
            {activePoint && (
              <line
                x1={activePoint.x}
                y1={PAD_TOP}
                x2={activePoint.x}
                y2={SVG_HEIGHT - PAD_BOTTOM}
                stroke="var(--info)"
                strokeWidth={1.4}
                strokeDasharray="3 3"
                opacity={0.8}
              />
            )}

            {/* Day Points on the line */}
            {points.map((pt) => {
              const isActive = activePoint && activePoint.day === pt.day;
              const isDimmed = isLineHovered && !isActive;

              return (
                <g
                  key={pt.day}
                  className={`lead-point-group${isActive ? " active" : ""}`}
                  style={{
                    opacity: isDimmed ? 0.22 : 1,
                    transition: "opacity 0.2s ease",
                  }}
                  onClick={() => onSelectDay && onSelectDay(pt.day)}
                >
                  {/* Outer pulse for active point */}
                  {isActive && (
                    <circle
                      cx={pt.x}
                      cy={pt.y}
                      r={13}
                      fill="none"
                      stroke={`var(--${pt.tier})`}
                      strokeWidth={1.5}
                      className="lead-point-pulse"
                    />
                  )}

                  {/* Point circle */}
                  <circle
                    cx={pt.x}
                    cy={pt.y}
                    r={isActive ? 6.5 : 4}
                    fill={isActive ? "#ffffff" : `var(--${pt.tier})`}
                    stroke={isActive ? `var(--${pt.tier})` : "#0a1320"}
                    strokeWidth={isActive ? 2.5 : 1.5}
                    style={{ transition: "all 0.2s ease" }}
                  />

                  {/* Day Score text above/below point */}
                  <text
                    x={pt.x}
                    y={pt.y - 12}
                    textAnchor="middle"
                    className="lead-point-score"
                    style={{
                      fill: isActive ? "#ffffff" : `var(--${pt.tier})`,
                      fontWeight: isActive ? 750 : 600,
                      fontSize: isActive ? 12 : 10.5,
                    }}
                  >
                    {pt.bustProbability}%
                  </text> {hoveredIdx === pt.index && (
                    <g className="lead-hover-info">
                      <rect
                        x={pt.x - 65}
                        y={pt.y - 65}
                        width={130}
                        height={48}
                        rx={8}
                        fill="rgba(5, 14, 25, 0.97)"
                        stroke="var(--info)"
                        strokeWidth={1.5}
                      />

                      <text
                        x={pt.x}
                        y={pt.y - 36}
                        textAnchor="middle"
                        className="lead-hover-date"
                      >
                        {new Date(
                          Date.now() + (pt.day - 1) * 86400000
                        ).toLocaleDateString("en-US", {
                          month: "short",
                          day: "numeric",
                        })}
                      </text>

                      <text
                        x={pt.x}
                        y={pt.y - 24}
                        textAnchor="middle"
                        className="lead-hover-regime"
                      >
                        {pt.regime.label}
                      </text>
                    </g>
                  )}

                  {/* Lead Day indicator on bottom axis */}
                  <text
                    x={pt.x}
                    y={SVG_HEIGHT - 16}
                    textAnchor="middle"
                    className="lead-axis-day"
                    style={{
                      fill: isActive ? "var(--info)" : "var(--muted)",
                      fontWeight: isActive ? 700 : 500,
                    }}
                  >
                    Day {pt.day}
                  </text>
                </g>
              );
            })}
          </svg>

          {/* Revealable Date Labels Strip underneath */}
          <div
            className={`lead-date-labels-strip${hasScrolled || isHovered ? " revealed" : ""}`}
            aria-hidden={!hasScrolled && !isHovered}
          >

          </div>
        </div>
      </div>
    </div>
  );
}
