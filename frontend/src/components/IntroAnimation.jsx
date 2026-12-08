import React, { useEffect, useRef } from "react";

function Earth() {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas.getContext("2d");
    const texture = new Image();
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    let frame, ready = false, turn = 0;
    let render;
    let last = 0;
    function start() {
      cancelAnimationFrame(frame);
      if (!ready || document.hidden) return;
      if (reduced.matches) { render(); return; }
      last = 0;
      const tick = (now) => {
        if (!last || now - last >= 60) {
          if (last) turn += Math.min(now - last, 100) / 123000;
          last = now;
          render();
        }
        frame = requestAnimationFrame(tick);
      };
      frame = requestAnimationFrame(tick);
    }
    texture.onload = () => {
      const source = document.createElement("canvas");
      source.width = texture.width; source.height = texture.height;
      const pixels = source.getContext("2d", { willReadFrequently: true });
      pixels.drawImage(texture, 0, 0);
      const bitmap = pixels.getImageData(0, 0, source.width, source.height).data;
      const size = canvas.width;
      const image = ctx.createImageData(size, size);
      const indices = new Uint32Array(size * size);
      const longitude = new Uint16Array(size * size);
      const latitude = new Uint32Array(size * size);
      const lighting = new Float32Array(size * size);
      const atmosphere = new Float32Array(size * size);
      let count = 0;
      const radius = size / 2 - 2;
      for (let py = 0; py < size; py++) for (let px = 0; px < size; px++) {
        const x = (px - size / 2) / radius, y = (size / 2 - py) / radius;
        if (x * x + y * y >= 1) continue;
        const z = Math.sqrt(1 - x * x - y * y);
        const lat = Math.asin(y * 0.958 + z * 0.287);
        const lon = Math.atan2(x, z * 0.958 - y * 0.287);
        const u = ((lon + 1.36) / (2 * Math.PI) + 1.5) % 1;
        const v = Math.floor((0.5 - lat / Math.PI) * (source.height - 1));
        const light = 0.21 + 0.96 * Math.max(0, (-0.52*x + 0.45*y + 0.72*z));
        const rim = 27 * Math.pow(1 - z, 3);
        indices[count] = 4 * (py * size + px);
        longitude[count] = Math.floor(u * source.width);
        latitude[count] = v * source.width;
        lighting[count] = light;
        atmosphere[count] = rim;
        count++;
      }
      render = () => {
        const rotation = Math.floor(turn * source.width) % source.width;
        for (let k = 0; k < count; k++) {
          const i = indices[k], light = lighting[k], rim = atmosphere[k];
          const j = 4 * (latitude[k] + (longitude[k] + rotation) % source.width);
          image.data[i] = bitmap[j] * light + rim * 0.2;
          image.data[i + 1] = bitmap[j + 1] * light + rim * 0.7;
          image.data[i + 2] = bitmap[j + 2] * light + rim;
          image.data[i + 3] = 255;
        }
        ctx.putImageData(image, 0, 0);
      };
      ready = true;
      start();
    };
    texture.src = "/blue-marble.jpg";
    document.addEventListener("visibilitychange", start);
    reduced.addEventListener("change", start);
    return () => {
      cancelAnimationFrame(frame);
      texture.onload = null;
      document.removeEventListener("visibilitychange", start);
      reduced.removeEventListener("change", start);
    };
  }, []);
  return <div className="earth-wrap" aria-hidden="true"><div className="earth-orbit" /><canvas ref={ref} width="432" height="432" /></div>;
}
export default function IntroAnimation({ explore, skip, leaving }) {
  return <section className={`cinematic intro-scene ${leaving ? "scene-leaving" : ""}`}>
    <header className="intro-header"><span className="intro-brand">ForSURE</span><button className="glass-action" onClick={skip}>Skip introduction <span aria-hidden="true">↗</span></button></header>
    <div className="intro-content"><div className="intro-copy">
      <p className="weather-kicker">ForSURE · Forecast intelligence</p>
      <h1>Beyond forecasting.<br /><em>Understand its reliability.</em></h1>
      <p className="intro-description">Explore rainfall forecasts and AI-estimated bust risk across five Indian cities.</p>
      <button className="cinema-primary" onClick={explore}>Explore Forecasts <span aria-hidden="true">→</span></button>
    </div><Earth /></div>
    <footer className="intro-footer"><span>ECMWF IFS · ERA5 verification reference</span><span>Earth imagery · NASA GSFC</span></footer>
  </section>;
}
