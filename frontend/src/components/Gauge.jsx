import React, { useEffect, useRef, useState } from "react";

/* ============================================================
   Sweep gauge — a semicircular arc, three risk zones, and a
   needle that animates ("sweeps") to the new value whenever
   the `value` prop changes.
   ============================================================ */
function gaugePoint(deg) {
  const rad = (deg * Math.PI) / 180;
  return { x: 100 + 78 * Math.cos(rad), y: 100 - 78 * Math.sin(rad) };
}
function gaugeArc(fromDeg, toDeg) {
  const p1 = gaugePoint(fromDeg);
  const p2 = gaugePoint(toDeg);
  return `M ${p1.x.toFixed(2)} ${p1.y.toFixed(2)} A 78 78 0 0 1 ${p2.x.toFixed(2)} ${p2.y.toFixed(2)}`;
}

export default function Gauge({ value, size = 220, showReadout = false, condition, isSunny }) {
  const needleRef = useRef(null);
  const wrapRef = useRef(null);
  const valueRef = useRef(0);
  const rafRef = useRef(null);
  const [readout, setReadout] = useState(0);
  const [themeSunny, setThemeSunny] = useState(false);

  useEffect(() => {
    if (wrapRef.current) {
      const appEl = wrapRef.current.closest(".fd-app");
      if (appEl) {
        const theme = appEl.getAttribute("data-theme");
        const weather = appEl.getAttribute("data-weather");
        setThemeSunny(theme === "sunny" || weather === "clear-day");
      }
    }
  }, [condition, isSunny]);

  useEffect(() => {
    const needle = needleRef.current;
    if (!needle) return;
    const from = valueRef.current;
    const to = Math.max(0, Math.min(100, value || 0));
    const start = performance.now();
    const dur = 900;
    const ease = (t) => 1 - Math.pow(1 - t, 3);

    function frame(now) {
      const t = Math.min(1, (now - start) / dur);
      const e = ease(t);
      const cur = from + (to - from) * e;
      const deg = 180 - (cur / 100) * 180;
      const p = gaugePoint(deg);
      needle.setAttribute("x2", p.x.toFixed(2));
      needle.setAttribute("y2", p.y.toFixed(2));
      if (showReadout) setReadout(Math.round(cur));
      if (t < 1) {
        rafRef.current = requestAnimationFrame(frame);
      } else {
        valueRef.current = to;
      }
    }
    rafRef.current = requestAnimationFrame(frame);
    return () => rafRef.current && cancelAnimationFrame(rafRef.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  /* single-hue red sweep: one gradient spans the full arc in the same
     coordinate space (userSpaceOnUse), so even though the arc is still
     drawn as three path pieces (needed to avoid the exact-semicircle
     ambiguity), the colour reads as one continuous red scale — pale
     near 0% and deepening to a dark red as the value climbs to 100% */
  const gradId = useRef(`gaugeRedSweep-${Math.random().toString(36).slice(2)}`).current;
  const left = gaugePoint(180);
  const right = gaugePoint(0);

  const sunnyActive = isSunny || condition === "clear-day" || themeSunny;
  const needleColor = sunnyActive ? "#111318" : "#eef4fb";

  return (
    <div ref={wrapRef} className="gauge-wrap" data-size={size}>
      <svg viewBox="0 0 200 118" width={size} height={size * 0.59}>
        <defs>
          <linearGradient id={gradId} x1={left.x} y1={left.y} x2={right.x} y2={right.y} gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#ffd0d4" />
            <stop offset="28%" stopColor="#ff9aa1" />
            <stop offset="55%" stopColor="#e2404b" />
            <stop offset="78%" stopColor="#a3131d" />
            <stop offset="100%" stopColor="#5c0b11" />
          </linearGradient>
        </defs>
        <path d={gaugeArc(180, 120)} stroke={`url(#${gradId})`} strokeWidth="10" fill="none" strokeLinecap="round" />
        <path d={gaugeArc(120, 60)} stroke={`url(#${gradId})`} strokeWidth="10" fill="none" />
        <path d={gaugeArc(60, 0)} stroke={`url(#${gradId})`} strokeWidth="10" fill="none" strokeLinecap="round" />
        <circle cx="100" cy="100" r="5" fill={needleColor} />
        <line ref={needleRef} x1="100" y1="100" x2={100 - 78 * 0.86} y2="100" stroke={needleColor} strokeWidth="3" strokeLinecap="round" />
      </svg>
      {showReadout && (
        <div className="gauge-readout">
          {readout}
          <span>%</span>
        </div>
      )}
    </div>
  );
}
