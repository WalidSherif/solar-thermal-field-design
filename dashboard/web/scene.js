// 3D view of the field, drawn with WebGL 2 (no library). x runs along the rows, y points to the back of the rows, z is up.
// All sizes, the sun positions and the shaded part come from the Python program.

const RAD = Math.PI / 180, FOV = 38 * RAD;
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const unit = a => { const l = Math.hypot(...a) || 1; return a.map(v => v / l); };
const mix = (a, b, t) => a + (b - a) * t;

function multiply(a, b) {
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++)
    for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k];
  return o;
}
function lookAt(eye, target, up) {
  const z = unit(sub(eye, target)), x = unit(cross(up, z)), y = cross(z, x);
  return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, eye), -dot(y, eye), -dot(z, eye), 1]);
}
function perspective(fov, aspect, near, far) {
  const f = 1 / Math.tan(fov / 2);
  return new Float32Array([f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, 2 * far * near / (near - far), 0]);
}
function ortho(l, r, b, t, n, f) {
  return new Float32Array([2 / (r - l), 0, 0, 0, 0, 2 / (t - b), 0, 0, 0, 0, -2 / (f - n), 0,
    -(r + l) / (r - l), -(t + b) / (t - b), -(f + n) / (f - n), 1]);
}

// one colour scale for water temperature, used by the 3D view and by the strip below it
const HEAT = [[37, 125, 224], [122, 143, 214], [199, 141, 163], [240, 138, 92], [240, 98, 34]];
export function heatColour(t) {
  const p = Math.max(0, Math.min(1, t)) * (HEAT.length - 1), i = Math.min(HEAT.length - 2, Math.floor(p));
  return HEAT[i].map((v, k) => mix(v, HEAT[i + 1][k], p - i) / 255);
}

const BOX_VS = `#version 300 es
layout(location=0) in vec3 corner; layout(location=1) in vec3 side;
layout(location=2) in vec3 centre; layout(location=3) in vec3 ax; layout(location=4) in vec3 ay; layout(location=5) in vec3 az;
layout(location=6) in vec3 colour; layout(location=7) in float kind;
uniform mat4 view, light;
out vec3 place, normal, tint, local; out vec4 lit; flat out vec3 faceSide; flat out float sort; flat out float span;
void main() {
  place = centre + corner.x * ax + corner.y * ay + corner.z * az;
  normal = normalize(side.x * ax / dot(ax, ax) + side.y * ay / dot(ay, ay) + side.z * az / dot(az, az));
  tint = colour; local = corner; faceSide = side; sort = kind; span = length(ax);
  lit = light * vec4(place + normal * 0.03, 1.0);
  gl_Position = view * vec4(place, 1.0);
}`;
const BOX_FS = `#version 300 es
precision highp float; precision highp sampler2DShadow;
in vec3 place, normal, tint, local; in vec4 lit; flat in vec3 faceSide; flat in float sort; flat in float span;
uniform sampler2DShadow shadow; uniform vec3 sun, sunColour, sky, eye, horizon; uniform float day, time, far;
out vec4 result;
float sunlight() {
  vec3 p = lit.xyz / lit.w * 0.5 + 0.5;
  if (any(lessThan(p, vec3(0.0))) || any(greaterThan(p, vec3(1.0)))) return 1.0;
  float s = 0.0; float px = 1.0 / float(textureSize(shadow, 0).x);
  for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) s += texture(shadow, vec3(p.xy + vec2(i, j) * px * 0.8, p.z - 0.0006));
  return s / 9.0;
}
float dice(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float grain(vec2 p) {
  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(dice(i), dice(i + vec2(1, 0)), f.x), mix(dice(i + vec2(0, 1)), dice(i + vec2(1, 1)), f.x), f.y);
}
void main() {
  vec3 n = normalize(normal), toEye = normalize(eye - place), base = tint;
  float shine = 0.0;
  if (sort > 2.5) {                                              // ground
    base *= 0.975 + 0.025 * grain(place.xy * 3.0) + 0.02 * grain(place.xy * 0.3);
    vec2 g = place.xy / 10.0, d = abs(fract(g - 0.5) - 0.5) / max(fwidth(g), 1e-5);      // grid lines every 10 m
    base *= 1.0 - 0.17 * (1.0 - min(min(d.x, d.y), 1.0)) * (1.0 - smoothstep(0.1, 0.5, max(fwidth(g).x, fwidth(g).y)));
  } else if (sort > 1.5) {                                       // pipe: moving marks show the flow direction
    float s = fract((local.x * span) * 0.42 - time * 0.55);
    base = mix(base, vec3(1.0), 0.55 * smoothstep(0.0, 0.06, s) * (1.0 - smoothstep(0.16, 0.24, s)));
  } else if (sort > 0.5 && faceSide.z > 0.5) {                   // collector glass with frame and absorber fins
    vec2 e = 1.0 - abs(local.xy);
    float frame = 1.0 - step(0.055, e.x) * step(0.034, e.y);
    float fin = smoothstep(0.80, 0.96, abs(fract((local.x + 1.0) * 5.0) * 2.0 - 1.0));
    base = mix(base * (0.92 - 0.16 * fin), vec3(0.80, 0.83, 0.87), frame);
    vec3 r = reflect(-toEye, n);
    float fresnel = 0.05 + 0.75 * pow(1.0 - max(dot(n, toEye), 0.0), 4.0);
    shine = (1.0 - frame) * fresnel;
    base += (1.0 - frame) * day * sunColour * 0.9 * pow(max(dot(r, sun), 0.0), 220.0);
  }
  float direct = max(dot(n, sun), 0.0) * day;
  if (direct > 0.0) direct *= sunlight();
  vec3 c = base * (sky * (0.58 + 0.20 * n.z) + sunColour * direct * 0.72);
  c = mix(c, horizon, shine);
  c = mix(c, horizon, smoothstep(far * 0.45, far, length(place.xy - eye.xy)) * step(2.5, sort));
  result = vec4(pow(c, vec3(1.0 / 1.12)), 1.0);
}`;
const DEPTH_VS = `#version 300 es
layout(location=0) in vec3 corner; layout(location=2) in vec3 centre; layout(location=3) in vec3 ax; layout(location=4) in vec3 ay; layout(location=5) in vec3 az;
uniform mat4 light;
void main() { gl_Position = light * vec4(centre + corner.x * ax + corner.y * ay + corner.z * az, 1.0); }`;
const DEPTH_FS = `#version 300 es
precision mediump float; void main() {}`;
const SKY_VS = `#version 300 es
out vec2 p; void main() { p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)) * 2.0 - 1.0; gl_Position = vec4(p, 0.9999, 1.0); }`;
const SKY_FS = `#version 300 es
precision highp float; in vec2 p; uniform vec3 forward, right, up, horizon, zenith; uniform vec2 lens; out vec4 result;
void main() { vec3 d = normalize(forward + p.x * lens.x * right + p.y * lens.y * up);
  result = vec4(mix(horizon, zenith, pow(clamp(d.z, 0.0, 1.0), 0.55)), 1.0); }`;

export class Scene {
  constructor(canvas, overlay, onTurn) {
    this.canvas = canvas; this.overlay = overlay; this.pen = overlay.getContext("2d");
    const gl = this.gl = canvas.getContext("webgl2", { antialias: true, preserveDrawingBuffer: true });
    if (!gl) throw new Error("WebGL 2 is not available");
    this.box = this.program(BOX_VS, BOX_FS); this.depth = this.program(DEPTH_VS, DEPTH_FS); this.air = this.program(SKY_VS, SKY_FS);
    this.makeBuffers();
    this.sun = { altitude: 45, azimuth: 0 }; this.path = null; this.temperature = true; this.labels = true;
    this.camera = { yaw: -52, pitch: 27, distance: 78, target: [0, 0, 0] };
    this.time = 0; this.dirty = true; this.moves = !matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.steer(() => { this.turned = true; this.named = null; onTurn?.(); });
    new ResizeObserver(() => { this.dirty = true; if (this.named && canvas.clientWidth) this.look(this.named, true); }).observe(canvas);
    let last = 0;
    const loop = t => {
      const step = Math.min(0.1, (t - last) / 1000); last = t;
      if (this.moves && this.field && canvas.clientWidth) { this.time += step; this.rest = (this.rest || 0) + step; if (this.rest > 0.032) { this.rest = 0; this.dirty = true; } }
      if (this.dirty && canvas.clientWidth) this.draw();         // the moving marks in the pipes need 30 pictures per second
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  }

  program(vs, fs) {
    const gl = this.gl, p = gl.createProgram();
    for (const [type, text] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, text); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const at = {};
    for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
      const name = gl.getActiveUniform(p, i).name; at[name] = gl.getUniformLocation(p, name);
    }
    return { p, at };
  }

  makeBuffers() {
    const gl = this.gl, corners = [];
    for (const [axis, dir] of [[0, 1], [0, -1], [1, 1], [1, -1], [2, 1], [2, -1]]) {
      const n = [0, 0, 0]; n[axis] = dir;
      const u = [0, 0, 0], v = [0, 0, 0]; u[(axis + 1) % 3] = 1; v[(axis + 2) % 3] = dir;
      for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]])
        corners.push(...[0, 1, 2].map(k => n[k] + a * u[k] + b * v[k]), ...n);
    }
    this.vao = gl.createVertexArray(); gl.bindVertexArray(this.vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(corners), gl.STATIC_DRAW);
    for (const i of [0, 1]) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 3, gl.FLOAT, false, 24, i * 12); }
    this.boxes = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.boxes);
    [[2, 3, 0], [3, 3, 12], [4, 3, 24], [5, 3, 36], [6, 3, 48], [7, 1, 60]].forEach(([i, size, at]) => {
      gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, size, gl.FLOAT, false, 64, at); gl.vertexAttribDivisor(i, 1);
    });
    this.empty = gl.createVertexArray();
    this.size = Math.min(4096, gl.getParameter(gl.MAX_TEXTURE_SIZE));
    this.map = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, this.map);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, this.size, this.size);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE],
      [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL]])
      gl.texParameteri(gl.TEXTURE_2D, k, v);
    this.target = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, this.target);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, this.map, 0);
    gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }

  // ---- the field: f = a design or an existing field, c = sizes of the collector and the land
  show(f, c) {
    this.field = f; this.about = c;
    const W = f.width, D = f.depth, first = !this.named && !this.turned;
    this.middle = [W / 2, D / 2, 0.6];
    this.radius = Math.max(16, Math.hypot(W + 8, D + 14) / 2);
    this.build();
    if (first) this.look("overview", true); else if (this.named) this.look(this.named);       // a view turned by hand stays as it is
  }

  build() {
    const f = this.field, c = this.about, out = [];
    const add = (centre, ax, ay, az, colour, kind = 0) => out.push(...centre, ...ax, ...ay, ...az, ...colour, kind);
    const block = (x, y, z, w, d, h, colour, kind = 0) => add([x, y, z], [w / 2, 0, 0], [0, d / 2, 0], [0, 0, h / 2], colour, kind);
    const pipe = (a, b, r, colour) => {                          // from a to b, in the direction of the flow
      const d = sub(b, a), l = Math.hypot(...d); if (l < 0.01) return;
      const u = unit(d), s = Math.abs(u[2]) > 0.9 ? [1, 0, 0] : unit(cross([0, 0, 1], u)), t = cross(u, s);
      add(a.map((v, i) => (v + b[i]) / 2), u.map(v => v * l / 2), s.map(v => v * r), t.map(v => v * r), colour, 2);
    };
    const n = Math.round(f.series), S = Math.round(f.per_row), R = Math.round(f.rows), all = Math.round(f.parallel);
    const step = c.width + c.gap, L = c.length, P = f.pitch, b = f.tilt * RAD, up = 0.22;
    const T = f.temperatures, cold = T ? T[0] : 0, hot = T ? T[T.length - 1] : 1;
    const steel = [0.62, 0.66, 0.71], blue = [0.145, 0.49, 0.878], orange = [0.957, 0.447, 0.188], plain = [0.13, 0.22, 0.36];

    block(f.width / 2, f.depth / 2, -0.55, 1400, 1400, 1, [0.85, 0.845, 0.82], 3);
    const side = c.header + c.edge, x0 = -side, x1 = f.width + side, y0 = -c.edge, y1 = f.depth + c.edge;
    block((x0 + x1) / 2, (y0 + y1) / 2, -0.045, x1 - x0, y1 - y0, 0.05, [0.97, 0.965, 0.945], 3);
    for (const y of [y0, y1]) block((x0 + x1) / 2, y, 0, x1 - x0, 0.09, 0.05, [1, 1, 1]);
    for (const x of [x0, x1]) block(x, (y0 + y1) / 2, 0, 0.09, y1 - y0, 0.05, [1, 1, 1]);

    if (f.empty) { this.marks = { x0, x1, y0, y1 }; this.fill(out); return; }

    const cb = Math.cos(b), sb = Math.sin(b), h = L * cb;
    for (let r = 0, left = all; r < R; r++) for (let s = 0; s < S && left > 0; s++, left--) {
      const xs = s * f.string_width, y = r * P;
      for (let k = 0; k < n; k++) {
        const x = xs + k * step + c.width / 2;
        const colour = this.temperature && T ? heatColour(((T[k] + T[k + 1]) / 2 - cold) / Math.max(hot - cold, 1)) : plain;
        add([x, y + h / 2, up + L * sb / 2], [c.width / 2, 0, 0], [0, L / 2 * cb, L / 2 * sb], [0, -0.045 * sb, 0.045 * cb], colour, 1);
      }
      const e = (n - 1) * step + c.width;                         // supports: two rails and legs
      for (const q of [0.12, 0.88]) block(xs + e / 2, y + h * q, up + L * sb * q - 0.09, e, 0.05, 0.05, steel);
      for (let k = 0; k <= n; k += Math.max(1, Math.min(2, n))) {
        const x = xs + Math.min(e - 0.06, Math.max(0.06, k * step)), z = up + L * sb * 0.88 - 0.09;
        block(x, y + h * 0.88, z / 2, 0.05, 0.05, z, steel);
        block(x, y + h * 0.12, (up + L * sb * 0.12) / 2, 0.05, 0.05, up + L * sb * 0.12, steel);
      }
    }
    // pipes as in the field drawing: cold supply on the left, hot return on the right and back along the outside
    const off = Math.min(0.35, (P - h) / 4), xc = -c.header, xh = f.width + c.header, xr = xh + 0.6 * c.edge, yp = -7, z = 0.14, zt = up + L * sb;
    for (let r = 0, left = all; r < R; r++, left -= S) {
      const here = Math.min(S, left), y = r * P, last = (here - 1) * f.string_width;
      pipe([xc, y - off, z], [last + 0.1, y - off, z], 0.05, blue);
      pipe([(n - 1) * step + c.width, y + h + off, z], [xh, y + h + off, z], 0.05, orange);
      for (let s = 0; s < here; s++) {
        const a = s * f.string_width, e = a + (n - 1) * step + c.width;
        pipe([a + 0.05, y - off, z], [a + 0.05, y, up], 0.035, blue);
        pipe([e, y + h, zt], [e, y + h + off, z], 0.035, orange);
      }
    }
    const top = (R - 1) * P + h + off;
    pipe([xc, yp, z], [xc, (R - 1) * P - off, z], 0.08, blue);
    pipe([xh, h + off, z], [xh, top, z], 0.08, orange);
    pipe([xh, top, z], [xr, top, z], 0.08, orange);
    pipe([xr, top, z], [xr, yp, z], 0.08, orange);
    pipe([xr, yp, z], [xc + 7.2, yp, z], 0.08, orange);
    pipe([xc + 4, yp, z], [xc, yp, z], 0.1, blue);
    block(xc, yp, 0.4, 0.9, 0.9, 0.8, [0.25, 0.32, 0.42]); block(xc, yp, 0.95, 0.5, 0.5, 0.3, blue);
    block(xc + 5.4, yp, 0.8, 3, 1.3, 1.6, [0.90, 0.92, 0.95]);
    block(xc + 14, yp, 0.65, 4.4, 1.5, 1.3, [0.74, 0.78, 0.83]); block(xc + 14, yp, 1.33, 3.6, 1.1, 0.08, [0.2, 0.25, 0.32]);
    block(xc + 1.9, yp - 1.6, 0.6, 0.8, 0.8, 1.2, [0.78, 0.25, 0.2]); block(xc + 1.9, yp - 0.8, 0.14, 0.08, 1.6, 0.08, steel);
    this.marks = { x0, x1, y0, y1, pump: [xc, yp, 1.3], hx: [xc + 5.4, yp, 1.9], cooler: [xc + 14, yp, 1.6], vessel: [xc + 1.9, yp - 1.6, 1.5] };
    this.fill(out);
  }

  fill(out) {
    const gl = this.gl; this.count = out.length / 16;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.boxes); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(out), gl.DYNAMIC_DRAW);
    this.dirty = this.shadowOld = true;
  }

  // no field fits: show only the available land
  land(c) {
    const side = c.header + c.edge;
    this.show({ empty: true, width: Math.max(1, c.land_width - 2 * side), depth: Math.max(1, c.land_depth - 2 * c.edge), azimuth: 0, tilt: 0, pitch: 1, rows: 0 }, c);
  }

  setSun(altitude, azimuth, path) { this.sun = { altitude, azimuth }; this.path = path; this.dirty = this.shadowOld = true; }

  // sun azimuth is measured from south; the field is turned by its own azimuth
  direction(altitude, azimuth) {
    const r = (azimuth - (this.field ? this.field.azimuth : 0)) * RAD, a = altitude * RAD;
    return [-Math.cos(a) * Math.sin(r), -Math.cos(a) * Math.cos(r), Math.sin(a)];
  }

  // ---- camera
  look(name, now) {
    if (!this.field) return;
    this.named = name;
    if (!this.canvas.clientWidth) return;                         // another page is open: the view is fitted when this one is shown again
    const f = this.field, m = this.middle, R = this.radius, k = this.marks, low = f.empty ? k.y0 : -8.6;
    const around = [[k.x0 - 1, low], [k.x1 + 5, low], [k.x0 - 1, k.y1 + 4], [k.x1 + 5, k.y1 + 4], [k.x1 + 9, f.depth * 0.5 + 3]].map(p => [...p, 0]);
    const views = {
      overview: () => this.fit(38, 24, [...around, [m[0], m[1], R * 0.74]]),
      plan: () => this.fit(0, 89.5, around),
      front: () => this.fit(0, 9, [...around, [m[0], m[1], R * 0.6]]),
      shading: () => ({ yaw: 48, pitch: 27, distance: Math.max(12, f.pitch * 4.4), target: [Math.max(f.width / 2, f.width - 3.5), f.pitch * Math.min(1, (f.rows - 1) / 2) + 1.2, 0.4] }),
    };
    if (views[name]) this.go(views[name](), now);
  }

  // distance and centre of the view that show all these points between the buttons and the time bar
  fit(yaw, pitch, points) {
    const w = Math.max(160, this.canvas.clientWidth), h = Math.max(160, this.canvas.clientHeight), y = yaw * RAD, p = pitch * RAD, ty = Math.tan(FOV / 2), tx = ty * w / h;
    const ahead = [-Math.cos(p) * Math.sin(y), Math.cos(p) * Math.cos(y), -Math.sin(p)], right = [Math.cos(y), Math.sin(y), 0], up = cross(right, ahead);
    const left = -1 + 40 / w, edge = 1 - 40 / w, floor = -1 + 40 / h, roof = 1 - 40 / h;
    let target = [...this.middle], distance = this.radius * 2;
    for (let i = 0; i < 25; i++) {
      const seen = points.map(q => { const v = sub(q, target), z = Math.max(1, distance + dot(v, ahead)); return [dot(v, right) / z / tx, dot(v, up) / z / ty]; });
      const xs = seen.map(s => s[0]), ys = seen.map(s => s[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
      const dx = ((x0 + x1) - (left + edge)) / 2 * distance * tx, dy = ((y0 + y1) - (floor + roof)) / 2 * distance * ty;
      target = target.map((v, n) => v + right[n] * dx * 0.8 + up[n] * dy * 0.8);
      distance *= Math.max(0.6, Math.min(1.6, Math.max((x1 - x0) / (edge - left), (y1 - y0) / (roof - floor)) ** 0.8));
    }
    return { yaw, pitch, distance, target };
  }

  go(to, now) {
    const from = { ...this.camera, target: [...this.camera.target] };
    cancelAnimationFrame(this.trip);
    const set = t => {
      const e = t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2;
      for (const k of ["yaw", "pitch", "distance"]) this.camera[k] = mix(from[k], to[k], e);
      this.camera.target = to.target.map((v, i) => mix(from.target[i], v, e)); this.dirty = true;
    };
    if (now || !this.moves) return set(1);
    from.yaw = to.yaw + ((from.yaw - to.yaw + 540) % 360) - 180;
    const start = performance.now(), run = t => { const p = Math.min(1, (t - start) / 700); set(p); if (p < 1) this.trip = requestAnimationFrame(run); };
    this.trip = requestAnimationFrame(run);
  }

  steer(onTurn) {
    const el = this.overlay, cam = () => this.camera, hold = new Map(); let spread = 0;
    const turn = (dx, dy) => { cam().yaw -= dx * 0.3; cam().pitch = Math.max(1.5, Math.min(89.5, cam().pitch + dy * 0.25)); this.dirty = true; onTurn(); };
    const zoom = f => { cam().distance = Math.max(4, Math.min(this.radius * 6, cam().distance * f)); this.dirty = true; onTurn(); };
    const move = (dx, dy) => {
      const y = cam().yaw * RAD, s = cam().distance * 0.0012, t = cam().target;
      t[0] += (-dx * Math.cos(y) - dy * Math.sin(y)) * s; t[1] += (-dx * Math.sin(y) + dy * Math.cos(y)) * s; this.dirty = true; onTurn();
    };
    el.addEventListener("pointerdown", e => { cancelAnimationFrame(this.trip); hold.set(e.pointerId, [e.clientX, e.clientY]); el.setPointerCapture(e.pointerId); el.classList.add("held"); spread = 0; });
    el.addEventListener("pointermove", e => {
      const was = hold.get(e.pointerId); if (!was) return;
      const dx = e.clientX - was[0], dy = e.clientY - was[1]; hold.set(e.pointerId, [e.clientX, e.clientY]);
      if (hold.size === 2) { const [a, b] = [...hold.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (spread) zoom(spread / d); spread = d; }
      else if (e.shiftKey || e.buttons === 2) move(dx, dy); else turn(dx, dy);
    });
    for (const n of ["pointerup", "pointercancel"]) el.addEventListener(n, e => { hold.delete(e.pointerId); spread = 0; if (!hold.size) el.classList.remove("held"); });
    el.addEventListener("contextmenu", e => e.preventDefault());
    el.addEventListener("wheel", e => { e.preventDefault(); cancelAnimationFrame(this.trip); zoom(Math.exp(Math.max(-60, Math.min(60, e.deltaY)) * 0.0022)); }, { passive: false });
    el.addEventListener("keydown", e => {
      const act = { ArrowLeft: () => turn(-14, 0), ArrowRight: () => turn(14, 0), ArrowUp: () => turn(0, 12), ArrowDown: () => turn(0, -12), "+": () => zoom(0.88), "=": () => zoom(0.88), "-": () => zoom(1.14) }[e.key];
      if (act) { e.preventDefault(); act(); }
    });
  }

  // ---- drawing
  draw() {
    this.dirty = false;
    const gl = this.gl, c = this.canvas, dpr = Math.min(2, devicePixelRatio || 1), w = Math.round(c.clientWidth * dpr), h = Math.round(c.clientHeight * dpr);
    if (!w || !h) return;
    for (const k of [c, this.overlay]) if (k.width !== w || k.height !== h) { k.width = w; k.height = h; }
    const { yaw, pitch, distance, target } = this.camera, y = yaw * RAD, p = pitch * RAD;
    const eye = [target[0] + distance * Math.cos(p) * Math.sin(y), target[1] - distance * Math.cos(p) * Math.cos(y), target[2] + distance * Math.sin(p)];
    const upward = pitch > 88 ? [-Math.sin(y), Math.cos(y), 0] : [0, 0, 1], fov = FOV, aspect = w / h;
    const far = Math.max(260, distance * 5), camera = lookAt(eye, target, upward), view = this.view = multiply(perspective(fov, aspect, Math.max(0.3, distance / 80), far * 4), camera);

    // light: white at noon, warm near the horizon, dim blue at night
    const a = this.sun.altitude, d = this.direction(Math.max(a, 0.6), this.sun.azimuth), day = Math.max(0, Math.min(1, a / 5)), warm = Math.max(0, Math.min(1, (a - 2) / 28));
    const blend = (n, l, f) => n.map((v, i) => mix(v, mix(l[i], f[i], warm), day));
    const horizon = blend([0.10, 0.14, 0.23], [0.93, 0.80, 0.68], [0.88, 0.92, 0.96]), zenith = blend([0.03, 0.05, 0.12], [0.50, 0.58, 0.72], [0.52, 0.68, 0.86]);
    const sunColour = [1.0, mix(0.66, 0.95, warm), mix(0.38, 0.86, warm)], sky = blend([0.20, 0.25, 0.38], [0.72, 0.64, 0.62], [0.55, 0.60, 0.68]);

    gl.enable(gl.DEPTH_TEST);
    if (this.field && this.shadowOld) {                           // the shadows change only with the sun or the field
      this.shadowOld = false;
      const R = this.radius + 4, m = this.middle, light = this.light = multiply(ortho(-R, R, -R, R, 1, 4 * R), lookAt([0, 1, 2].map(i => m[i] + d[i] * 2 * R), m, Math.abs(d[2]) > 0.98 ? [0, 1, 0] : [0, 0, 1]));
      gl.bindVertexArray(this.vao);
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.target); gl.viewport(0, 0, this.size, this.size); gl.clear(gl.DEPTH_BUFFER_BIT);
      gl.useProgram(this.depth.p); gl.uniformMatrix4fv(this.depth.at.light, false, light);
      gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.5, 3); gl.drawArraysInstanced(gl.TRIANGLES, 0, 36, this.count); gl.disable(gl.POLYGON_OFFSET_FILL);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    }
    gl.viewport(0, 0, w, h); gl.clearColor(...horizon, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    const s = this.air.at; gl.useProgram(this.air.p); gl.bindVertexArray(this.empty); gl.depthMask(false);
    gl.uniform3f(s.right, camera[0], camera[4], camera[8]); gl.uniform3f(s.up, camera[1], camera[5], camera[9]); gl.uniform3f(s.forward, -camera[2], -camera[6], -camera[10]);
    gl.uniform2f(s.lens, Math.tan(fov / 2) * aspect, Math.tan(fov / 2)); gl.uniform3fv(s.horizon, horizon); gl.uniform3fv(s.zenith, zenith);
    gl.drawArrays(gl.TRIANGLES, 0, 3); gl.depthMask(true);
    if (this.field) {
      const u = this.box.at; gl.useProgram(this.box.p); gl.bindVertexArray(this.vao);
      gl.uniformMatrix4fv(u.view, false, view); gl.uniformMatrix4fv(u.light, false, this.light);
      gl.uniform3fv(u.sun, d); gl.uniform3fv(u.sunColour, sunColour); gl.uniform3fv(u.sky, sky); gl.uniform3fv(u.eye, eye); gl.uniform3fv(u.horizon, horizon);
      gl.uniform1f(u.day, day); gl.uniform1f(u.time, this.time); gl.uniform1f(u.far, far); gl.uniform1i(u.shadow, 0);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.map);
      gl.drawArraysInstanced(gl.TRIANGLES, 0, 36, this.count);
    }
    this.annotate(w, h, dpr, a > 7);
  }

  project(q) {
    const m = this.view, k = m[3] * q[0] + m[7] * q[1] + m[11] * q[2] + m[15]; if (k <= 0.1) return null;
    return [(m[0] * q[0] + m[4] * q[1] + m[8] * q[2] + m[12]) / k, (m[1] * q[0] + m[5] * q[1] + m[9] * q[2] + m[13]) / k]
      .map((v, i) => (i ? 1 - v : 1 + v) / 2 * (i ? this.overlay.height : this.overlay.width));
  }

  annotate(w, h, dpr, bright) {
    const g = this.pen, ink = bright ? "#15202e" : "#f3f6fa", halo = bright ? "rgba(255,255,255,.82)" : "rgba(10,16,28,.7)";
    g.clearRect(0, 0, w, h); if (!this.field) return;
    const used = [], font = (px, bold) => { g.font = `${bold ? 600 : 400} ${px * dpr}px "Segoe UI", sans-serif`; };
    const text = (q, t, px = 12.5, bold) => {
      const p = this.project(q); if (!p) return;
      font(px, bold); const half = g.measureText(t).width / 2 + 3 * dpr, high = px * dpr * 0.75;
      if (p[0] > 0 && p[0] < w) p[0] = Math.max(half + 3 * dpr, Math.min(w - half - 3 * dpr, p[0]));                 // whole label in the picture, none on top of another
      if (used.some(u => Math.abs(u[0] - p[0]) < u[2] + half && Math.abs(u[1] - p[1]) < u[3] + high)) return; used.push([...p, half, high]); g.textAlign = "center"; g.textBaseline = "middle"; g.lineWidth = 4 * dpr; g.lineJoin = "round";
      g.strokeStyle = halo; g.strokeText(t, ...p); g.fillStyle = ink; g.fillText(t, ...p);
    };
    const line = (a, b, ends) => {
      const p = this.project(a), q = this.project(b); if (!p || !q) return;
      g.strokeStyle = ink; g.lineWidth = 1.3 * dpr; g.beginPath(); g.moveTo(...p); g.lineTo(...q); g.stroke();
      if (ends) for (const [e, o] of [[p, q], [q, p]]) {
        const t = Math.atan2(o[1] - e[1], o[0] - e[0]); g.beginPath();
        for (const k of [-0.42, 0.42]) { g.moveTo(...e); g.lineTo(e[0] + 8 * dpr * Math.cos(t + k), e[1] + 8 * dpr * Math.sin(t + k)); } g.stroke();
      }
    };
    const above = this.camera.pitch > 80;                          // seen as a plan
    // path of the sun over the field, with the hours
    if (this.path && !above) {
      const R = this.radius * 0.86, m = this.middle, at = (alt, az) => this.direction(alt, az).map((v, i) => m[i] * (i < 2) + v * R);
      g.setLineDash([5 * dpr, 5 * dpr]); g.strokeStyle = bright ? "rgba(196,92,20,.75)" : "rgba(255,190,130,.6)"; g.lineWidth = 1.6 * dpr; g.beginPath(); let on = false;
      this.path.altitude.forEach((alt, i) => {
        const p = alt > 0 ? this.project(at(alt, this.path.azimuth[i])) : null;
        if (p) { on ? g.lineTo(...p) : g.moveTo(...p); on = true; } else on = false;
      });
      g.stroke(); g.setLineDash([]);
      this.path.hours.forEach((t, i) => {
        if (Math.abs(t - Math.round(t)) > 0.01 || Math.round(t) % 3 || this.path.altitude[i] <= 0) return;
        text(at(this.path.altitude[i], this.path.azimuth[i]).map((v, k) => k === 2 ? v + R * 0.045 : v), `${Math.round(t)}:00`, 11.5);
      });
      if (this.sun.altitude > 0) {
        const p = this.project(at(this.sun.altitude, this.sun.azimuth));
        if (p) {
          const glow = g.createRadialGradient(...p, 0, ...p, 34 * dpr);
          glow.addColorStop(0, "rgba(255,244,214,1)"); glow.addColorStop(0.3, "rgba(255,214,120,.95)"); glow.addColorStop(0.36, "rgba(255,190,90,.38)"); glow.addColorStop(1, "rgba(255,180,80,0)");
          g.fillStyle = glow; g.beginPath(); g.arc(...p, 34 * dpr, 0, 7); g.fill();
        }
      }
    }
    if (!this.labels) return;
    const k = this.marks, f = this.field, z = 0.1, near = this.camera.distance < this.radius * 0.9;
    if (near) {                                                   // close to the rows: pitch and tilt only
      const x = f.width + 0.6, P = f.pitch;
      if (f.rows > 1) { const h = 0.55 + this.about.length * Math.sin(f.tilt * RAD), y = 0, b = this.about.length * Math.cos(f.tilt * RAD);
        line([x, y + b, h], [x, y + b + P, h], true); text([x, y + b + P / 2, h + 0.45], `D = ${P.toFixed(2)} m, tilt ${f.tilt.toFixed(0)}°`, 13); }
      return;
    }
    line([k.x0, k.y1 + 1.8, z], [k.x1, k.y1 + 1.8, z], true); text([(k.x0 + k.x1) / 2, k.y1 + 3.3, z], `${(k.x1 - k.x0).toFixed(1)} m`, 13);
    line([k.x1 + 1.8, k.y0, z], [k.x1 + 1.8, k.y1, z], true); text([k.x1 + 4, (k.y0 + k.y1) / 2, z], `${(k.y1 - k.y0).toFixed(1)} m`, 13);
    if (f.empty) text([(k.x0 + k.x1) / 2, (k.y0 + k.y1) / 2, z], "Available land", 15, true);
    else { for (const [q, t, up, aside] of [[k.pump, "Pump", 1.5, -0.8], [k.hx, "Heat exchanger", 5, 1.8], [k.cooler, "Cooler", 1.5, 0]]) {
      if (above) text([q[0] + aside, q[1] + 2.6, 0], t); else { line(q, [q[0], q[1], q[2] + up]); text([q[0], q[1], q[2] + up + 0.9], t); } }
      text([k.vessel[0], k.vessel[1] - 1.8, 0], "Expansion vessel"); }
    const g0 = f.azimuth * RAD, v = [-Math.sin(g0), Math.cos(g0)], o = [k.x1 + 9, f.depth * 0.5 - 1];     // north arrow
    const tip = [o[0] + 3.4 * v[0], o[1] + 3.4 * v[1], z], end = [o[0] - 3.4 * v[0], o[1] - 3.4 * v[1], z];
    line(end, tip);
    const head = [[0, 0], [-0.9, -1.9], [0.9, -1.9]].map(([a, b]) => this.project([tip[0] + a * v[1] + b * v[0], tip[1] - a * v[0] + b * v[1], z]));
    if (head.every(Boolean)) { g.fillStyle = ink; g.beginPath(); head.forEach((q, i) => i ? g.lineTo(...q) : g.moveTo(...q)); g.fill(); }
    text([tip[0] + 1.5 * v[0], tip[1] + 1.5 * v[1], z], "N", 16, true);
  }
}
