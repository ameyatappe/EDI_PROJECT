import React, { useEffect, useRef } from "react";

const vertex = `#version 300 es
out vec2 point;
void main() {
  point = vec2(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0);
  gl_Position = vec4(point, 0.0, 1.0);
}`;

const fragment = `#version 300 es
precision highp float;
in vec2 point;
uniform sampler2D earth;
uniform float longitude;
out vec4 pixel;
const float PI = 3.14159265359;

void main() {
  // Orthographic ray/sphere intersection. The limb has subpixel coverage.
  vec2 plane = point / 0.975;
  float radius = length(plane);
  float edge = fwidth(radius) * 0.5;
  float coverage = 1.0 - smoothstep(1.0 - edge, 1.0 + edge, radius);
  vec2 xy = plane / max(1.0, radius);
  vec3 normal = vec3(xy, sqrt(max(0.0, 1.0 - dot(xy, xy))));
  // Rotate the view north by 18 degrees. The texture starts at 180 W.
  vec3 tilted = vec3(normal.x,
    normal.y * 0.951057 + normal.z * 0.309017,
    normal.z * 0.951057 - normal.y * 0.309017);
  vec2 uv = vec2(0.5 + (atan(tilted.x, tilted.z) + longitude) / (2.0 * PI),
    0.5 - asin(clamp(tilted.y, -1.0, 1.0)) / PI);
  vec2 dx = dFdx(uv), dy = dFdy(uv);
  // Keep mip selection continuous across atan's longitude discontinuity.
  dx.x -= round(dx.x);
  dy.x -= round(dy.x);
  vec3 surface = textureGrad(earth, uv, dx, dy).rgb;

  vec3 sun = normalize(vec3(-0.61, 0.46, 0.65));
  float daylight = smoothstep(-0.08, 0.90, dot(normal, sun));
  float rim = pow(1.0 - normal.z, 4.0) * mix(0.24, 1.0, daylight);
  vec3 color = surface * mix(0.22, 1.04, daylight) + rim * vec3(0.06, 0.13, 0.24);
  pixel = vec4(color, coverage);
}`;

function makeProgram(gl) {
  const program = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (gl.getShaderParameter(shader, gl.COMPILE_STATUS)) gl.attachShader(program, shader);
    gl.deleteShader(shader);
  }
  gl.linkProgram(program);
  if (gl.getProgramParameter(program, gl.LINK_STATUS)) return program;
  gl.deleteProgram(program);
  return null;
}

export default function Earth() {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    const gl = canvas.getContext("webgl2", { alpha: true, antialias: true, premultipliedAlpha: false });
    if (!gl || gl.getParameter(gl.MAX_TEXTURE_SIZE) < 4096) return undefined;

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const image = new Image();
    const startLongitude = 77 * Math.PI / 180;
    let program, texture, angle, frame, last, rotation = 0;

    function draw() {
      const cssSize = canvas.clientWidth;
      if (!cssSize || !texture) return;
      // Cap device density and the total backing resolution on large displays.
      const size = Math.round(Math.min(cssSize * Math.min(window.devicePixelRatio || 1, 2), 1280));
      if (canvas.width !== size || canvas.height !== size) {
        canvas.width = size;
        canvas.height = size;
      }
      gl.viewport(0, 0, size, size);
      gl.uniform1f(angle, startLongitude + (reduced.matches ? 0 : rotation));
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      canvas.dataset.ready = "true";
    }

    function tick(now) {
      if (last !== undefined) rotation = (rotation + Math.min(now - last, 50) * 0.000055) % (2 * Math.PI);
      last = now;
      draw();
      frame = requestAnimationFrame(tick);
    }

    function start() {
      cancelAnimationFrame(frame);
      last = undefined;
      if (!texture || document.hidden) return;
      draw();
      if (!reduced.matches) frame = requestAnimationFrame(tick);
    }

    function initialize() {
      program = makeProgram(gl);
      if (!program) return;
      texture = gl.createTexture();
      gl.useProgram(program);
      angle = gl.getUniformLocation(program, "longitude");
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, image);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.generateMipmap(gl.TEXTURE_2D);
      start();
    }

    function loseContext(event) {
      event.preventDefault();
      cancelAnimationFrame(frame);
      delete canvas.dataset.ready;
      texture = null;
    }
    function restoreContext() {
      if (image.naturalWidth) initialize();
    }

    const resize = new ResizeObserver(start);
    resize.observe(canvas);
    window.addEventListener("resize", start);
    document.addEventListener("visibilitychange", start);
    reduced.addEventListener("change", start);
    canvas.addEventListener("webglcontextlost", loseContext);
    canvas.addEventListener("webglcontextrestored", restoreContext);
    image.onload = () => { if (!gl.isContextLost()) initialize(); };
    // NASA Earth Observatory, Blue Marble: Next Generation, July 2004,
    // topography and bathymetry (5400 x 2700 original, resized to 4096 x 2048).
    // https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography-bathymetry/
    image.src = `${import.meta.env.BASE_URL}blue-marble.webp`;

    return () => {
      cancelAnimationFrame(frame);
      image.onload = null;
      resize.disconnect();
      window.removeEventListener("resize", start);
      document.removeEventListener("visibilitychange", start);
      reduced.removeEventListener("change", start);
      canvas.removeEventListener("webglcontextlost", loseContext);
      canvas.removeEventListener("webglcontextrestored", restoreContext);
      gl.deleteTexture(texture);
      if (program) gl.deleteProgram(program);
      delete canvas.dataset.ready;
    };
  }, []);

  return <div className="earth-wrap" aria-hidden="true">
    <div className="earth-orbit" />
    <img className="earth-preview" src={`${import.meta.env.BASE_URL}blue-marble-preview.webp`} alt="" />
    <canvas ref={ref} />
  </div>;
}
