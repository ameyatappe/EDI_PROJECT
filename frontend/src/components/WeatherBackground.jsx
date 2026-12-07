import React, { useEffect, useMemo, useState } from "react";
import WeatherAudio from "../weather-audio";

/* ============================================================
   WeatherBackground — minimal, realistic atmospheric simulator.
   - Minimal, realistic drifting cloud vapor wisps with feathered edges.
   - Rain physics dynamically scale by rainfall volume & predictability:
     * Unpredictable / light rain: slow, gentle, soft droplets.
     * Heavy rain / storm: fast, dense streaks with ground splash ripples.
   - Thunderstorms: branching lightning bolts that visibly strike down
     all the way to the ground horizon, producing impact flares and
     triggering realistic ducked thunder sound.
   ============================================================ */

function generateLightningBolt(startX, groundX) {
  const segments = 16;
  let curX = startX;
  let curY = 4;
  let trunk = `M ${curX} ${curY}`;
  const branches = [];

  for (let i = 1; i <= segments; i++) {
    const progress = i / segments;
    const targetY = 4 + progress * 92;
    const baseX = startX + (groundX - startX) * progress;
    const jitter = (Math.random() - 0.5) * (14 * (1 - progress * 0.3));
    curX = Math.max(6, Math.min(94, baseX + jitter));
    curY = targetY;
    trunk += ` L ${curX.toFixed(1)} ${curY.toFixed(1)}`;

    // Realistic subsidiary branches splitting off
    if (i === 4 || i === 7 || i === 11) {
      const branchDir = Math.random() > 0.5 ? 1 : -1;
      let bx = curX;
      let by = curY;
      let bPath = `M ${bx.toFixed(1)} ${by.toFixed(1)}`;
      const branchSegs = 2 + Math.floor(Math.random() * 3);
      for (let j = 0; j < branchSegs; j++) {
        bx += branchDir * (3.5 + Math.random() * 5.5);
        by += 4.5 + Math.random() * 6.5;
        bPath += ` L ${bx.toFixed(1)} ${by.toFixed(1)}`;
      }
      branches.push(bPath);
    }
  }

  return { trunk, branches, strikeGroundX: curX };
}

export default function WeatherBackground({ weather = "rain", rainMm = 24, bustProbability = 30 }) {
  const [bolt, setBolt] = useState(null);
  const [flashLevel, setFlashLevel] = useState(0); // 0 = off, 1 = bolt only, 2 = full sky burst

  // Determine rain speed and density based on rainfall amount & predictability
  const isHeavy = rainMm > 35 || weather === "storm";
  const isUnpredictable = bustProbability > 45 || rainMm < 18;

  // Rain drop count: 50 for gentle/unpredictable, up to 160 for heavy downpour
  const dropCount = isHeavy ? 150 : isUnpredictable ? 55 : 95;

  // Rain fall duration (speed): 1.4s - 2.2s for slow/unpredictable, 0.3s - 0.5s for heavy
  const minDur = isHeavy ? 0.32 : isUnpredictable ? 1.4 : 0.75;
  const maxDur = isHeavy ? 0.52 : isUnpredictable ? 2.1 : 1.15;

  const stars = useMemo(
    () =>
      Array.from({ length: 80 }, () => ({
        left: Math.random() * 100,
        top: Math.random() * 68,
        size: Math.random() * 1.5 + 0.6,
        delay: (Math.random() * 3.6).toFixed(2),
      })),
    []
  );

  /* Minimal, realistic drifting cloud layers (soft feathered atmospheric wisps).
     Overcast skies drift noticeably slower/foggier than a scattered-cloud day. */
  const cloudSpeedMult = weather === "cloudy" ? 1.7 : weather === "clear-day" ? 0.9 : 1;
  const clouds = useMemo(
    () =>
      Array.from({ length: 6 }, (_, i) => {
        const dur = (75 + Math.random() * 55) * cloudSpeedMult;
        const width = 450 + Math.random() * 350;
        const height = 110 + Math.random() * 90;
        const top = 3 + i * 7 + Math.random() * 4;
        return {
          top,
          width,
          height,
          dur,
          delay: -Math.random() * dur,
          opacity: 0.32 + Math.random() * 0.28,
        };
      }),
    [cloudSpeedMult]
  );

  /* Dynamically calculated raindrops reacting to rainfall heaviness and predictability */
  const drops = useMemo(
    () =>
      Array.from({ length: dropCount }, () => {
        const dur = minDur + Math.random() * (maxDur - minDur);
        const height = isHeavy ? 85 + Math.random() * 45 : isUnpredictable ? 35 + Math.random() * 25 : 60 + Math.random() * 35;
        return {
          left: Math.random() * 100,
          dur,
          delay: -Math.random() * 2,
          height,
          opacity: isHeavy
            ? (0.5 + Math.random() * 0.45).toFixed(2)
            : isUnpredictable
            ? (0.2 + Math.random() * 0.3).toFixed(2)
            : (0.35 + Math.random() * 0.4).toFixed(2),
        };
      }),
    [dropCount, minDur, maxDur, isHeavy, isUnpredictable]
  );

  /* Ground splash ripples for heavy rainfall */
  const splashes = useMemo(
    () =>
      isHeavy
        ? Array.from({ length: 18 }, () => ({
            left: Math.random() * 100,
            delay: Math.random() * 1.5,
            dur: 0.5 + Math.random() * 0.4,
          }))
        : [],
    [isHeavy]
  );

  /* Ground-striking lightning scheduler with realistic multi-flash stutter and thunder ducking */
  useEffect(() => {
    if (weather !== "storm") {
      setBolt(null);
      setFlashLevel(0);
      return undefined;
    }

    let strikeTimer;
    const timers = [];

    const scheduleNext = () => {
      const delay = 2400 + Math.random() * 3800;
      strikeTimer = setTimeout(strike, delay);
    };

    const strike = () => {
      // Pick random cloud origin and ground impact coordinates
      const startX = 22 + Math.random() * 56;
      const groundX = startX + (Math.random() - 0.5) * 26;
      const newBolt = generateLightningBolt(startX, groundX);
      setBolt(newBolt);

      // Trigger realistic ducked thunderclap
      WeatherAudio.strikeThunder();

      // Multi-stroke flash cadence (pre-flash flutter -> main ground contact burst)
      timers.push(setTimeout(() => setFlashLevel(1), 0));
      timers.push(setTimeout(() => setFlashLevel(0), 55));
      timers.push(setTimeout(() => setFlashLevel(1), 110));
      timers.push(setTimeout(() => setFlashLevel(0), 160));

      // Main powerful ground-strike return stroke
      timers.push(setTimeout(() => setFlashLevel(2), 220));
      timers.push(setTimeout(() => setFlashLevel(1), 380));
      timers.push(
        setTimeout(() => {
          setFlashLevel(0);
          setBolt(null);
        }, 580)
      );

      scheduleNext();
    };

    scheduleNext();
    return () => {
      clearTimeout(strikeTimer);
      timers.forEach(clearTimeout);
    };
  }, [weather]);

  return (
    <div id="bg-scene">
      <div className="bg-glow" />

      {/* Celestial Night Stars */}
      <div id="bg-stars">
        {stars.map((s, i) => (
          <span
            key={i}
            className="star"
            style={{
              left: `${s.left}%`,
              top: `${s.top}%`,
              width: s.size,
              height: s.size,
              animationDelay: `${s.delay}s`,
            }}
          />
        ))}
      </div>

      <div id="bg-moon" />
      <div id="bg-sun" />

      {/* Minimal Realistic Atmospheric Clouds */}
      <div id="bg-clouds">
        {clouds.map((c, i) => (
          <div
            key={i}
            className="cloud-drift"
            style={{
              top: `${c.top}%`,
              width: c.width,
              height: c.height,
              animationDuration: `${c.dur}s`,
              animationDelay: `${c.delay}s`,
            }}
          >
            <div className="cloud-minimal-wisp" style={{ opacity: c.opacity }} />
          </div>
        ))}
      </div>

      {/* Predictability & Intensity Reactive Rain */}
      <div id="bg-rain">
        {drops.map((d, i) => (
          <span
            key={i}
            className={`drop ${isHeavy ? "heavy" : isUnpredictable ? "slow" : ""}`}
            style={{
              left: `${d.left}%`,
              height: `${d.height}px`,
              animationDuration: `${d.dur}s`,
              animationDelay: `${d.delay}s`,
              opacity: d.opacity,
            }}
          />
        ))}

        {/* Heavy Rain Ground Splash Ripples */}
        {splashes.map((sp, i) => (
          <span
            key={i}
            className="rain-splash"
            style={{
              left: `${sp.left}%`,
              animationDuration: `${sp.dur}s`,
              animationDelay: `${sp.delay}s`,
            }}
          />
        ))}
      </div>

      {/* Realistic Ground-Striking Lightning Bolt & Ground Impact Burst */}
      {bolt && flashLevel > 0 && (
        <div className="fd-lightning-container" aria-hidden="true">
          <svg
            className="fd-lightning-svg"
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
          >
            <defs>
              <filter id="bolt-glow" x="-20%" y="-20%" width="140%" height="140%">
                <feGaussianBlur in="SourceGraphic" stdDeviation="0.8" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>

            {/* Main Trunk Arc (Glow + Core) */}
            <path
              d={bolt.trunk}
              className="bolt-glow"
              filter="url(#bolt-glow)"
              stroke="rgba(140, 210, 255, 0.85)"
              strokeWidth={flashLevel === 2 ? "1.6" : "1.0"}
              fill="none"
              strokeLinecap="round"
            />
            <path
              d={bolt.trunk}
              className="bolt-core"
              stroke="#ffffff"
              strokeWidth={flashLevel === 2 ? "0.7" : "0.45"}
              fill="none"
              strokeLinecap="round"
            />

            {/* Branching Forks */}
            {bolt.branches.map((b, idx) => (
              <path
                key={idx}
                d={b}
                className="bolt-branch"
                stroke="rgba(180, 225, 255, 0.75)"
                strokeWidth="0.32"
                fill="none"
                strokeLinecap="round"
              />
            ))}
          </svg>

          {/* Ground Strike Impact Flare & Horizon Shockwave */}
          <div
            className={`fd-lightning-ground-burst ${flashLevel === 2 ? "peak" : ""}`}
            style={{ left: `${bolt.strikeGroundX}%` }}
          />
        </div>
      )}

      {/* Atmospheric Sky Illumination Flash */}
      <div
        id="bg-lightning"
        className={flashLevel === 2 ? "flash-intense" : flashLevel === 1 ? "flash-soft" : ""}
      />

      <div id="bg-vignette" />
    </div>
  );
}
