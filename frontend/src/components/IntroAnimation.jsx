import React, { useEffect, useRef, useState } from "react";
import "../intro.css";

/* ============================================================
   IntroAnimation — cinematic splash shown before the location
   picker. A real rotating-Earth video (Pexels, free license,
   streamed from their CDN) replaces the earlier CSS globe.
   Auto-advances after durationMs, or immediately on Skip.

   Props:
     onFinish() — called once the intro should be removed, either
     because the auto-timer elapsed or the user hit Skip.
   ============================================================ */
const EARTH_VIDEO_URL = "https://videos.pexels.com/video-files/10949305/10949305-hd_1280_720_25fps.mp4";

export default function IntroAnimation({ onFinish, durationMs = 1900 }) {
  const [leaving, setLeaving] = useState(false);
  const finished = useRef(false);
  const videoRef = useRef(null);

  const finish = () => {
    if (finished.current) return;
    finished.current = true;
    setLeaving(true);
    setTimeout(onFinish, 600);
  };

  useEffect(() => {
    const t = setTimeout(finish, durationMs);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const v = videoRef.current;
    if (v) v.play().catch(() => {});
  }, []);

  return (
    <div className={`fd-intro${leaving ? " leaving" : ""}`}>
      <video ref={videoRef} className="fd-intro-video" src={EARTH_VIDEO_URL} autoPlay muted loop playsInline aria-hidden="true" />
      <div className="fd-intro-video-scrim" />

      <button className="intro-skip" onClick={finish}>
        Skip ›
      </button>

      <div className="intro-eyebrow">Forecast-Bust Intelligence</div>
      <h1 className="intro-title">
        <span>ForSURE</span>
      </h1>
      <p className="intro-tagline">Knowing when to trust the forecast</p>

      <div className="intro-loadbar">
        <div className="intro-loadbar-fill" style={{ animationDuration: `${Math.max(durationMs - 500, 800)}ms` }} />
      </div>
    </div>
  );
}
