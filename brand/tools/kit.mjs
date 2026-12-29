// Shared drawing kit for the goodfood identity rounds: Besley outlines, eggs and the carta screen.
// Besley outlines are produced with the graphic-designer skill's wordmark.py (HarfBuzz shaping) at a cap
// height of 100, which puts the baseline at y = 0 and the x-height line at about y = -69.3.
import { readFileSync } from 'node:fs';

export const n = (v) => Math.round(v * 100) / 100;
export const svg = (vb, body, attrs = '') => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${vb.map(n).join(' ')}" ${attrs}>${body}</svg>`;
export const DECO = 'aria-hidden="true" focusable="false"';
export const logo = (label, extra = '') => `role="img" aria-label="${label}" class="logo" ${extra}`;

// Split one glyph path (absolute M L H V Q Z) into its contours, moved by (dx, dy): dx brings a glyph to
// its own origin, or places it in a composition. Each contour carries its box and its straight vertical
// runs, which is how stems are found.
export function contours(d, dx = 0, dy = 0) {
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

// Load a word set by wordmark.py. Every glyph is returned at its own origin, with x0 saying where the
// shaping put it in the word.
export function loadWord(base, text) {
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
export function stem(g) {
  const xs = g.subs.flatMap((s) => s.vert.map((v) => v.x));
  return [Math.min(...xs), Math.max(...xs)];
}

export const whole = (g, cls) => `<path d="${g.subs.map((s) => s.d).join('')}" class="${cls}"/>`;
// An "o" becomes an egg: its outer shape solid, with a round yolk on it.
export const eggO = (g, cls, r = 15) => {
  const [a, b, c, d] = g.box;
  return `<path d="${g.subs[0].d}" class="${cls}"/><circle cx="${n((a + c) / 2)}" cy="${n((b + d) / 2)}" r="${r}" class="f-yolk"/>`;
};
export const letter = (g, cls = 'f-ink') => (g.ch === 'o' ? eggO(g, cls) : whole(g, cls));
export const moved = (inner, dx, dy = 0, k = 1) => `<g transform="translate(${n(dx)},${n(dy)})${k === 1 ? '' : ` scale(${k})`}">${inner}</g>`;
// Glyphs of a word, placed where the shaping put them (optionally all moved by dx).
export const run = (gs, dx = 0, cls = 'f-ink') => gs.map((g) => moved(letter(g, cls), g.x0 + dx)).join('');

let clips = 0;
// Keep only what falls inside a rectangle [x, y, width, height].
export const clip = (inner, [x, y, w, h]) => {
  const id = `clip-${++clips}`;
  return `<clipPath id="${id}"><rect x="${n(x)}" y="${n(y)}" width="${n(w)}" height="${n(h)}"/></clipPath><g clip-path="url(#${id})">${inner}</g>`;
};

// An egg seen from above. The yolk grows with how much of the dish is already at home.
export const egg = (fill, size = 34) =>
  svg(
    [0, 0, 40, 40],
    `<circle cx="20" cy="20" r="17" class="f-egg"/><circle cx="20" cy="20" r="16" fill="none" stroke-width="5" class="s-pan"/>` + (fill > 0 ? `<circle cx="20" cy="20" r="${n(8 * fill)}" class="f-yolk"/>` : ''),
    `width="${size}" height="${size}" ${DECO}`,
  );

// A mark centred in a square app-icon tile.
export function tile(mark, share, size) {
  const [x, y, w, h] = mark.vb;
  const k = (256 * share) / Math.max(w, h);
  const tx = (256 - w * k) / 2 - x * k;
  const ty = (256 - h * k) / 2 - y * k;
  return svg([0, 0, 256, 256], `<rect width="256" height="256" class="f-paper"/><g transform="translate(${n(tx)},${n(ty)}) scale(${n(k)})">${mark.body}</g>`, `width="${size}" height="${size}" class="icon" ${DECO}`);
}

// ------------------------------------------------------------------ the carta shown on every screen
export const DINER = 'Luz'; // in the app the name comes from the diner's profile
export const dishes = [
  { soon: true, name: 'Merluza en salsa verde', mine: '15 min', total: '25 en total', why: 'La merluza es de hoy', kind: 'good', have: 1 },
  { soon: true, name: 'Alcachofas salteadas con huevo', mine: '15 min', total: '', why: 'Las alcachofas, antes del martes', kind: 'good', have: 1 },
  { name: 'Curri verde de pollo con brócoli', mine: '15 min', total: '', why: `Con tofu si viene ${DINER}`, kind: '', have: 1 },
  { name: 'Dal de lentejas rojas con espinacas', mine: '10 min', total: '30 en total', why: 'Vas corto de legumbre', kind: 'good', have: 1 },
  { name: 'Coliflor al Dual Crisp con tahini', mine: '10 min', total: '25 en total', why: 'Nueva para ti', kind: 'food', have: 1 },
  { name: 'Tacos de frijoles y calabaza asada', mine: '15 min', total: '', why: 'Faltan tortillas', kind: '', have: 0.55 },
];
const slug = (name) => name.toLowerCase().normalize('NFD').replace(/[^a-z ]/g, '').trim().split(' ').slice(0, 2).join('-');
const TABS = ['Carta', 'Despensa', 'Compra', 'Semana'];
const tabs = `<div class="tabs" role="tablist" aria-label="Secciones">${TABS.map((t, i) => `<button type="button" class="tab" role="tab" aria-selected="${i === 0}">${t}</button>`).join('')}</div>`;
const guest = `<label class="guest">Hoy come ${DINER} <input class="switch" type="checkbox" role="switch" name="comensal"></label>`;
export const eggsRow = `<div class="eggs">${[1, 1, 1, 0, 0].map((v) => egg(v, 26)).join('')}</div>`;

// The carta as a printed menu: leaders run to the minutes, an egg at the head of each line.
// `key` keeps the row ids apart when a page shows several screens.
export function menuApp(key, mark, range, logoClass = '') {
  const row = (x) => {
    const id = `${key}-${slug(x.name)}`;
    return `<li class="dish" id="${id}">${egg(x.have)}<a class="dish-name" href="#${id}">${x.name}</a><span class="dish-time">${x.mine}</span><span class="dish-why${x.kind ? ` is-${x.kind}` : ''}">${x.total ? `${x.total}. ` : ''}${x.why}.</span></li>`;
  };
  const list = (items) => `<ul class="dishes">${items.map(row).join('')}</ul>`;
  return `<header class="app-top"><span class="app-logo ${logoClass}">${svg(mark.vb, mark.body, logo('goodfood'))}</span><time datetime="2026-12-28">Lunes 28 de diciembre</time></header>
${range}
${guest}
<h3>Conviene gastar pronto</h3>
${list(dishes.filter((x) => x.soon))}
<h3>Cuando te apetezca</h3>
${list(dishes.filter((x) => !x.soon))}
<p class="note">De temporada esta semana: alcachofa, coliflor, calabaza y naranja.</p>
${tabs}`;
}
