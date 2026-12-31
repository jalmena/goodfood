// Builds the goodfood logotype and its icons as plain SVG: paths and circles, no clipping.
// Run from the repository root: node brand/tools/build-logo.mjs [output-dir]
//
// The mark: Besley's g in egg white with a yolk in its eye, and the f, in yolk, standing behind it. The
// f's hook rises over the head as a quiff, its stem shows again under the head, and the g's ear, which
// sits exactly where an f carries its bar, is that bar. Then "ood", a yolk on each o.
//
// The outlines in brand/logo/src/ are Besley's own, shaped with HarfBuzz from
// brand/fonts/besley/Besley[wght].ttf at weight 800 and scaled to a cap height of 100:
//   roman-800: the word "goodfood", kerned.   parts-800: the letters "fjd", unkerned.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const src = join(dirname(fileURLToPath(import.meta.url)), '..', 'logo');
const dir = process.argv[2] ?? src;

// ------------------------------------------------------------------ reading the outlines
const n = (v) => Math.round(v * 100) / 100;

// Split one glyph path (absolute M L H V Q Z) into its contours, moved by (dx, dy): dx brings a glyph to
// its own origin, or places it in a composition. Each contour carries its box and its straight vertical
// runs, which is how stems are found.
function contours(d, dx = 0, dy = 0) {
  const toks = d.match(/[MLQHVZ]|-?\d*\.?\d+(?:e-?\d+)?/g);
  const subs = [];
  let cur = null;
  let cmd = null;
  let x = 0;
  let y = 0;
  let i = 0;
  const num = () => Number(toks[i++]);
  const line = (nx, ny) => {
    if (Math.abs(nx - x) < 0.01 && Math.abs(ny - y) > 20) cur.vert.push({ x: nx, y0: Math.min(y, ny), y1: Math.max(y, ny) });
    x = nx;
    y = ny;
    cur.xs.push(x);
    cur.ys.push(y);
  };
  while (i < toks.length) {
    if (/[MLQHVZ]/.test(toks[i])) {
      cmd = toks[i++];
      if (cmd === 'Z') { cur.parts.push('Z'); line(cur.xs[0], cur.ys[0]); continue; }
    }
    if (cmd === 'M') { x = num() + dx; y = num() + dy; cur = { parts: [`M${n(x)},${n(y)}`], xs: [x], ys: [y], vert: [] }; subs.push(cur); cmd = 'L'; }
    else if (cmd === 'L') { const nx = num() + dx; const ny = num() + dy; cur.parts.push(`L${n(nx)},${n(ny)}`); line(nx, ny); }
    else if (cmd === 'H') { const nx = num() + dx; cur.parts.push(`H${n(nx)}`); line(nx, y); }
    else if (cmd === 'V') { const ny = num() + dy; cur.parts.push(`V${n(ny)}`); line(x, ny); }
    else if (cmd === 'Q') { const cx = num() + dx; const cy = num() + dy; const nx = num() + dx; const ny = num() + dy; cur.parts.push(`Q${n(cx)},${n(cy)} ${n(nx)},${n(ny)}`); cur.xs.push(cx); cur.ys.push(cy); x = nx; y = ny; cur.xs.push(x); cur.ys.push(y); }
    else throw new Error(`unexpected path command ${cmd}`);
  }
  const area = (b) => (b[2] - b[0]) * (b[3] - b[1]);
  return subs
    .map((s) => ({ d: s.parts.join(''), box: [Math.min(...s.xs), Math.min(...s.ys), Math.max(...s.xs), Math.max(...s.ys)], vert: s.vert }))
    .sort((a, b) => area(b.box) - area(a.box)); // the outer contour first
}

// Load a word from its outlines. Every glyph is returned at its own origin, with x0 saying where the
// shaping put it in the word.
function loadWord(base, text) {
  const s = readFileSync(`${base}.svg`, 'utf8');
  const m = JSON.parse(readFileSync(`${base}.json`, 'utf8'));
  let x0 = 0;
  return [...s.matchAll(/<path d="([^"]+)"/g)].map((hit, i) => {
    const subs = contours(hit[1], -x0);
    const g = { ch: text[i], x0, adv: m.advances_px[i], subs, box: subs[0].box };
    x0 += m.advances_px[i];
    return g;
  });
}

// The left and right edges of a glyph's main stem.
function stem(g) {
  const xs = g.subs.flatMap((s) => s.vert.map((v) => v.x));
  return [Math.min(...xs), Math.max(...xs)];
}


const roman = loadWord(join(src, 'src', 'roman-800'), 'goodfood');
const [F] = loadWord(join(src, 'src', 'parts-800'), 'fjd');
const G = roman[0];

// ------------------------------------------------------------------ colour
// The identity is specified in OKLCH; standalone SVG files carry the sRGB equivalent.
function oklch(L, C, H) {
  const a = C * Math.cos((H * Math.PI) / 180);
  const b = C * Math.sin((H * Math.PI) / 180);
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const lin = [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s];
  const to8 = (v) => Math.round(255 * Math.min(1, Math.max(0, v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055)));
  return `#${lin.map((v) => to8(v).toString(16).padStart(2, '0')).join('')}`;
}
const colour = { aubergine: oklch(0.27, 0.075, 335), white: oklch(0.965, 0.015, 92), yolk: oklch(0.83, 0.168, 86) };

// ------------------------------------------------------------------ cutting outlines with straight lines
// One closed contour as a list of straight and quadratic segments.
function segments(d) {
  const toks = d.match(/[MLQHVZ]|-?\d*\.?\d+/g);
  const segs = [];
  let i = 0;
  let cmd = null;
  let x = 0;
  let y = 0;
  let sx = 0;
  let sy = 0;
  const num = () => Number(toks[i++]);
  const to = (p, c) => { segs.push(c ? { p0: [x, y], c, p1: p } : { p0: [x, y], p1: p }); [x, y] = p; };
  while (i < toks.length) {
    if (/[MLQHVZ]/.test(toks[i])) {
      cmd = toks[i++];
      if (cmd === 'Z') { if (x !== sx || y !== sy) to([sx, sy]); continue; }
    }
    if (cmd === 'M') { x = sx = num(); y = sy = num(); cmd = 'L'; }
    else if (cmd === 'L') to([num(), num()]);
    else if (cmd === 'H') to([num(), y]);
    else if (cmd === 'V') to([x, num()]);
    else if (cmd === 'Q') { const c = [num(), num()]; to([num(), num()], c); }
  }
  return segs;
}
const lerp = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
const far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]) > 1e-6;
const mid = (s) => (s.c ? lerp(lerp(s.p0, s.c, 0.5), lerp(s.c, s.p1, 0.5), 0.5) : lerp(s.p0, s.p1, 0.5));
function split(s, t) {
  if (!s.c) { const m = lerp(s.p0, s.p1, t); return [{ p0: s.p0, p1: m }, { p0: m, p1: s.p1 }]; }
  const a = lerp(s.p0, s.c, t);
  const b = lerp(s.c, s.p1, t);
  const m = lerp(a, b, t);
  return [{ p0: s.p0, c: a, p1: m }, { p0: m, c: b, p1: s.p1 }];
}
// Keep the part of a closed contour where f(point) <= 0, f being linear (a half-plane), and close it
// along the cut. Because f is linear, it is exactly quadratic along a quadratic segment.
function keep(segs, f) {
  const pieces = segs.flatMap((s) => {
    const f0 = f(s.p0);
    const f1 = f(s.p1);
    let ts = [];
    if (s.c) {
      const fc = f(s.c);
      const A = f0 - 2 * fc + f1;
      const B = 2 * (fc - f0);
      if (Math.abs(A) < 1e-9) { if (Math.abs(B) > 1e-9) ts = [-f0 / B]; }
      else { const disc = B * B - 4 * A * f0; if (disc >= 0) ts = [(-B - Math.sqrt(disc)) / (2 * A), (-B + Math.sqrt(disc)) / (2 * A)]; }
    } else if (Math.abs(f1 - f0) > 1e-9) ts = [f0 / (f0 - f1)];
    ts = ts.filter((t) => t > 1e-6 && t < 1 - 1e-6).sort((a, b) => a - b);
    const out = [];
    let rest = s;
    let done = 0;
    for (const t of ts) { const [a, b] = split(rest, (t - done) / (1 - done)); out.push(a); rest = b; done = t; }
    return [...out, rest];
  });
  const kept = pieces.filter((s) => f(mid(s)) <= 0);
  if (!kept.length) return [];
  const loop = [];
  kept.forEach((s, k) => {
    const prev = kept[(k - 1 + kept.length) % kept.length];
    if (far(prev.p1, s.p0)) loop.push({ p0: prev.p1, p1: s.p0 }); // the cut itself
    loop.push(s);
  });
  return loop;
}
const above = (y) => (p) => p[1] - y;
const below = (y) => (p) => y - p[1];
const rightOf = (x) => (p) => x - p[0];
const leftOf = (x) => (p) => p[0] - x;
// A closed list of segments as path data, moved by (dx, dy).
function path(segs, dx, dy) {
  if (!segs.length) return '';
  const pt = (p) => `${n(p[0] + dx)},${n(p[1] + dy)}`;
  return `M${pt(segs[0].p0)}${segs.map((s) => (s.c ? `Q${pt(s.c)} ${pt(s.p1)}` : `L${pt(s.p1)}`)).join('')}Z`;
}

// ------------------------------------------------------------------ the pieces
const place = (g, dx, dy) => contours(g.subs.map((s) => s.d).join(''), dx, dy).map((s) => s.d).join('');
const eye = G.subs.slice(1).sort((a, b) => a.box[1] - b.box[1])[0].box; // the upper counter of the g
const [fl, fr] = stem(F);
const quiffDx = eye[2] - fl; // the stem of the f stands on the right side of the head
const fOutline = segments(F.subs[0].d);
const gOutline = segments(G.subs[0].d);

// The f, in its own coordinates, without its foot and without the lower half of its stem:
// the hook with everything above the bar, and a plain stem that reaches down behind the head.
const BALL = -75; // just below the hook's ball terminal, so cuts under this line never touch it
const hook = keep(keep(fOutline, above(BALL)), rightOf(fl - 0.6));
const shaft = keep(keep(keep(fOutline, above(-63)), rightOf(fl - 0.6)), leftOf(fr));
// The stem of the f going on behind the g down to the baseline; it only shows where the g is open.
const shaftLow = keep(keep(keep(fOutline, below(-66)), rightOf(fl + 0.5)), leftOf(fr));
// The ear of the g, cut off along its neck: from the notch on top of the bowl to the crotch under the ear.
const NECK = { top: [58.2, -64.6], bottom: [63.9, -57.5] };
const earSide = (p) => -((p[0] - NECK.top[0]) * (NECK.bottom[1] - NECK.top[1]) - (p[1] - NECK.top[1]) * (NECK.bottom[0] - NECK.top[0]));
const ear = keep(gOutline, earSide);

// The g with its quiff and its eye, as SVG elements, moved by (dx, dy).
function face(dx, dy) {
  const fx = quiffDx + dx;
  const yolk = (d) => `<path fill="${colour.yolk}" d="${d}"/>`;
  return (
    yolk(path(shaft, fx, dy)) +
    yolk(path(shaftLow, fx, dy)) +
    yolk(path(hook, fx, dy)) +
    `<path fill="${colour.white}" d="${place(G, dx, dy)}"/>` +
    yolk(path(ear, dx, dy)) +
    `<circle fill="${colour.yolk}" cx="${n((eye[0] + eye[2]) / 2 + dx)}" cy="${n((eye[1] + eye[3]) / 2 + dy)}" r="9.5"/>`
  );
}
const faceBox = { left: G.box[0], right: Math.max(G.box[2], quiffDx + F.box[2]), top: F.box[1], bottom: G.box[3] };

// "ood" where the shaping put it after the g: two eggs and a d.
function ood(dx, dy) {
  const [o1, o2, d] = roman.slice(1, 4);
  const eggAt = (o) => {
    const [a, b, c, e] = o.box;
    return `<path fill="${colour.white}" d="${contours(o.subs[0].d, o.x0 + dx, dy)[0].d}"/><circle fill="${colour.yolk}" cx="${n((a + c) / 2 + o.x0 + dx)}" cy="${n((b + e) / 2 + dy)}" r="15"/>`;
  };
  return eggAt(o1) + eggAt(o2) + `<path fill="${colour.white}" d="${place(d, d.x0 + dx, dy)}"/>`;
}
const wordRight = roman[3].x0 + roman[3].box[2];

const file = (name, w, h, body, title) =>
  writeFileSync(join(dir, name), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${n(w)} ${n(h)}" role="img" aria-label="${title}"><title>${title}</title>${body}</svg>\n`);

mkdirSync(dir, { recursive: true });

// The logotype, tight to its ink, for use on the aubergine ground.
{
  const w = wordRight - faceBox.left;
  const h = faceBox.bottom - faceBox.top;
  file('goodfood.svg', w, h, face(-faceBox.left, -faceBox.top) + ood(-faceBox.left, -faceBox.top), 'goodfood');
}

// The logotype on its own aubergine plate, for anywhere the ground is not ours (a README, a store card).
{
  const pad = 56;
  const w = wordRight - faceBox.left + 2 * pad;
  const h = faceBox.bottom - faceBox.top + 2 * pad;
  const dx = pad - faceBox.left;
  const dy = pad - faceBox.top;
  file('goodfood-plate.svg', w, h, `<rect width="${n(w)}" height="${n(h)}" rx="28" fill="${colour.aubergine}"/>` + face(dx, dy) + ood(dx, dy), 'goodfood');
}

// The icon: the face alone on a full aubergine square. `share` is the height the face takes; 0.6 keeps
// it inside the circle Android may crop a maskable icon to.
function icon(name, share, radius) {
  const S = 512;
  const h = faceBox.bottom - faceBox.top;
  const k = (S * share) / h;
  // Centre between the whole mark and the head alone, so the quiff's overhang does not push the face
  // off centre; and sit a touch above the middle.
  const cx = (faceBox.left + faceBox.right) / 2 - (faceBox.right - G.box[2]) / 4;
  const tx = S / 2 - cx * k;
  const ty = S / 2 - ((faceBox.top + faceBox.bottom) / 2) * k - S * 0.012;
  file(name, S, S, `<rect width="${S}" height="${S}" rx="${radius}" fill="${colour.aubergine}"/><g transform="translate(${n(tx)},${n(ty)}) scale(${n(k)})">${face(0, 0)}</g>`, 'goodfood');
}
icon('icon.svg', 0.6, 0);
icon('favicon.svg', 0.78, 112);

console.log(`logo in ${dir}: goodfood.svg, goodfood-plate.svg, icon.svg, favicon.svg`);
