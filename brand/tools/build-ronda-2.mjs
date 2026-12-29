// Builds identity round 2: six logotype candidates and four screens that mix directions A and C.
// Run from the repository root: node brand/tools/build-ronda-2.mjs
//
// The Besley outlines in brand/ronda-2/besley/ come from the graphic-designer skill's wordmark.py
// (HarfBuzz shaping), run on brand/fonts/besley with a cap height of 100:
//   wordmark.py "Besley[wght].ttf" goodfood --weight 800 --cap-height 100 --transparent --pad 0 --metrics roman-800.json --out roman-800.svg
//   wordmark.py "Besley-Italic[wght].ttf" goodfood --weight 900 --cap-height 100 --transparent --pad 0 --metrics italic-900.json --out italic-900.svg
import { makeAlphabet } from './letters.mjs';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const out = join(dirname(fileURLToPath(import.meta.url)), '..', 'ronda-2');
const n = (v) => Math.round(v * 100) / 100;
const svg = (vb, body, attrs = '') => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${vb.map(n).join(' ')}" ${attrs}>${body}</svg>`;
const DECO = 'aria-hidden="true" focusable="false"';
const logo = (label, extra = '') => `role="img" aria-label="${label}" class="logo" ${extra}`;

// ------------------------------------------------------------------ Besley outlines
// Split a path into its contours and measure each, so a letter's outer shape and counters can be told apart.
function contours(d) {
  const toks = d.match(/[MLQHVZ]|-?\d*\.?\d+(?:e-?\d+)?/g);
  const subs = [];
  let cur = null;
  let cmd = null;
  let x = 0;
  let y = 0;
  let i = 0;
  const num = () => Number(toks[i++]);
  const mark = (px, py) => { cur.xs.push(px); cur.ys.push(py); };
  while (i < toks.length) {
    if (/[MLQHVZ]/.test(toks[i])) {
      cmd = toks[i++];
      if (cmd === 'Z') { cur.parts.push('Z'); continue; }
    }
    if (cmd === 'M') { x = num(); y = num(); cur = { parts: [`M${n(x)},${n(y)}`], xs: [x], ys: [y] }; subs.push(cur); cmd = 'L'; }
    else if (cmd === 'L') { x = num(); y = num(); cur.parts.push(`L${n(x)},${n(y)}`); mark(x, y); }
    else if (cmd === 'H') { x = num(); cur.parts.push(`H${n(x)}`); mark(x, y); }
    else if (cmd === 'V') { y = num(); cur.parts.push(`V${n(y)}`); mark(x, y); }
    else if (cmd === 'Q') { const cx = num(); const cy = num(); x = num(); y = num(); cur.parts.push(`Q${n(cx)},${n(cy)} ${n(x)},${n(y)}`); mark(cx, cy); mark(x, y); }
    else throw new Error(`unexpected path command ${cmd}`);
  }
  const area = (b) => (b[2] - b[0]) * (b[3] - b[1]);
  return subs
    .map((s) => ({ d: s.parts.join(''), box: [Math.min(...s.xs), Math.min(...s.ys), Math.max(...s.xs), Math.max(...s.ys)] }))
    .sort((a, b) => area(b.box) - area(a.box)); // the outer contour first
}

function loadWord(name) {
  const s = readFileSync(join(out, 'besley', `${name}.svg`), 'utf8');
  const m = JSON.parse(readFileSync(join(out, 'besley', `${name}.json`), 'utf8'));
  let x0 = 0;
  return [...s.matchAll(/<path d="([^"]+)"/g)].map((hit, i) => {
    const subs = contours(hit[1]);
    const g = { ch: 'goodfood'[i], x0, adv: m.advances_px[i], subs, box: subs[0].box };
    x0 += m.advances_px[i];
    return g;
  });
}

const whole = (g, cls) => `<path d="${g.subs.map((s) => s.d).join('')}" class="${cls}"/>`;
// An "o" becomes an egg: its outer shape solid, with a round yolk on it.
const eggO = (g, cls, r = 15) => {
  const [a, b, c, d] = g.box;
  return `<path d="${g.subs[0].d}" class="${cls}"/><circle cx="${n((a + c) / 2)}" cy="${n((b + d) / 2)}" r="${r}" class="f-yolk"/>`;
};
const letter = (g, cls) => (g.ch === 'o' ? eggO(g, cls) : whole(g, cls));
const moved = (inner, dx, dy = 0, k = 1) => `<g transform="translate(${n(dx)},${n(dy)})${k === 1 ? '' : ` scale(${k})`}">${inner}</g>`;
const span = (gs) => [Math.min(...gs.map((g) => g.box[0])), Math.max(...gs.map((g) => g.box[2]))];

const roman = loadWord('roman-800');
const italic = loadWord('italic-900');

// 1 and 2: the whole name on one line.
function lineMark(gs) {
  const [x0, x1] = span(gs);
  const top = Math.min(...gs.map((g) => g.box[1]));
  const bottom = Math.max(...gs.map((g) => g.box[3]));
  return { vb: [x0 - 4, top - 4, x1 - x0 + 8, bottom - top + 8], body: gs.map((g) => letter(g, 'f-ink')).join('') };
}

// 3: good over food, set so that what they share falls in columns; g and f take the second ink.
function stackedMark(gs) {
  const [g, , , , f] = gs;
  const lead = g.box[3] - f.box[1] + 8;
  const dx = gs[1].x0 - gs[5].x0;
  const row1 = gs.slice(0, 4).map((x) => letter(x, x.ch === 'g' ? 'f-food' : 'f-ink')).join('');
  const row2 = gs.slice(4).map((x) => letter(x, x.ch === 'f' ? 'f-food' : 'f-ink')).join('');
  const left = Math.min(g.box[0], f.box[0] + dx);
  const right = gs[3].box[2];
  const top = gs[3].box[1];
  const bottom = lead + gs[7].box[3];
  return { vb: [left - 4, top - 4, right - left + 8, bottom - top + 8], body: row1 + moved(row2, dx, lead) };
}

// 6: the two initials stacked in front of a single "ood".
function initialsMark(gs) {
  const [g, o1, o2, d, f] = gs;
  const k = 0.5;
  const fTop = f.box[1] * k;
  const gBase = fTop - 6 - g.box[3] * k;
  const colW = Math.max(g.box[2] - g.box[0], f.box[2] - f.box[0]) * k;
  const small =
    `<g transform="translate(${n(-g.box[0] * k)},${n(gBase)}) scale(${k})">${whole(g, 'f-food')}</g>` +
    `<g transform="translate(${n(-f.box[0] * k + (colW - (f.box[2] - f.box[0]) * k) / 2)},0) scale(${k})">${whole(f, 'f-food')}</g>`;
  const dx = colW + 10 - o1.box[0];
  const big = [o1, o2, d].map((x) => letter(x, 'f-ink')).join('');
  const top = Math.min(d.box[1], gBase + g.box[1] * k);
  const right = d.box[2] + dx;
  return { vb: [-4, top - 4, right + 8, 2 - top + 8], body: small + moved(big, dx) };
}

// ------------------------------------------------------------------ the shared stem, drawn
const polar = (cx, cy, r, deg) => [cx + r * Math.cos((deg * Math.PI) / 180), cy + r * Math.sin((deg * Math.PI) / 180)];

// 4: direction A's idea in direction C's hand. The g is the white, the f the yolk, the rest whole eggs.
function roundMark({ S = 30, ood = true } = {}) {
  const al = makeAlphabet({ S, asc: 46, desc: 46, cap: 'round', hookR: 30 });
  const xs = al.gStemX(0);
  const barR = 34;
  const butt = (d, cls) => `<path d="${d}" fill="none" stroke-width="${S}" stroke-linecap="butt" class="${cls}"/>`;
  const food = al.draw([al.fStem(xs, { from: -100 }), { d: `M${xs},${-100 + S / 2} L${xs + barR},${-100 + S / 2}` }], 'class="s-food"');
  const good = al.draw([al.bowl(0), al.gTail(0, { from: -60 })], 'class="s-good"') + butt(`M${xs},-100 L${xs},-50`, 's-good');
  let body = food + good;
  let right = xs + al.hr * 1.766 + S / 2;
  if (ood) {
    const o1 = xs + barR + S / 2 + 12;
    const yolk = (x) => `<circle cx="${x + 50}" cy="-50" r="${al.R - S / 2}" class="f-yolk"/>`;
    const d = (x) => [al.bowl(x), { d: `M${x + 50 + al.R},-146 L${x + 50 + al.R},${-S / 2}` }];
    body += yolk(o1) + yolk(o1 + 110) + al.draw([al.bowl(o1), al.bowl(o1 + 110), ...d(o1 + 220)], 'class="s-good"');
    right = o1 + 320;
  }
  const top = -146 - S / 2;
  return { vb: [-4, top - 4, right + 8, 46 + S / 2 - top + 8], body };
}

// 5: direction A's logotype, a little heavier, with ball terminals like Besley's and an egg in each "o".
function inkMark({ S = 22, ood = true } = {}) {
  const al = makeAlphabet({ S });
  const xs = al.gStemX(0);
  const barR = 44;
  const ball = S * 0.72;
  const [hx, hy] = polar(xs + al.hr, -150 + al.hr, al.hr, -40);
  const [tx, ty] = polar(xs - al.hr, 50 - al.hr, al.hr, 150);
  const good = al.draw([al.bowl(0), al.gTail(0, { from: -2 })], 'class="s-good"') + `<circle cx="${n(tx)}" cy="${n(ty)}" r="${ball}" class="f-good"/>`;
  const food =
    al.draw([al.fStem(xs, { from: -98 }), { d: `M${xs},${-100 + S / 2} L${xs + barR},${-100 + S / 2}` }], 'class="s-food"') + `<circle cx="${n(hx)}" cy="${n(hy)}" r="${ball}" class="f-food"/>`;
  const mixed = [{ d: `M${xs},-100 L${xs},0` }];
  let eggs = '';
  let right = hx + ball;
  if (ood) {
    const o1 = xs + barR + 14;
    const egg = (x) => `<circle cx="${x + 50}" cy="-50" r="${al.R - S / 2 + 1}" class="f-egg"/><circle cx="${x + 50}" cy="-50" r="13" class="f-yolk"/>`;
    eggs = egg(o1) + egg(o1 + 114);
    mixed.push(...al.o(o1), ...al.o(o1 + 114), ...al.d(o1 + 228));
    right = o1 + 328;
  }
  const top = -150 - S / 2;
  return { vb: [-6, top - 6, right + 12, 50 + S / 2 + ball - top + 12], body: good + food + eggs + al.draw(mixed, 'class="s-mix"') };
}

// Direction C's own wordmark, kept for the screen that only changes its typeface.
function yolkWord({ S = 30 } = {}) {
  const al = makeAlphabet({ S, asc: 46, desc: 46, cap: 'round', hookR: 30 });
  const g = (x) => [al.bowl(x), al.gTail(x, { from: -100 + S / 2 })];
  const d = (x) => [al.bowl(x), { d: `M${x + 50 + al.R},-146 L${x + 50 + al.R},${-S / 2}` }];
  const f = (xs) => [al.fStem(xs, { from: -S / 2 }), al.fBar(xs, { barL: 22, barR: 30 })];
  const yolk = (x) => `<circle cx="${x + 50}" cy="-50" r="${al.R - S / 2}" class="f-yolk"/>`;
  const fx = 430 + 18 + 22 + S / 2;
  const o3 = fx + 30 + S / 2 + 8;
  const prims = [...g(0), ...al.o(110), ...al.o(220), ...d(330), ...f(fx), ...al.o(o3), ...al.o(o3 + 110), ...d(o3 + 220)];
  const top = -146 - S / 2;
  return { vb: [-6, top - 6, o3 + 332, 46 + S / 2 - top + 12], body: [110, 220, o3, o3 + 110].map(yolk).join('') + al.draw(prims, 'class="s-good"') };
}

// ------------------------------------------------------------------ small parts
// An egg seen from above, in its pan on light paper. The yolk grows with how much of the dish is at home.
const egg = (fill, size = 34) =>
  svg(
    [0, 0, 40, 40],
    `<circle cx="20" cy="20" r="17" class="f-egg"/><circle cx="20" cy="20" r="16" fill="none" stroke-width="5" class="s-pan"/>` + (fill > 0 ? `<circle cx="20" cy="20" r="${n(8 * fill)}" class="f-yolk"/>` : ''),
    `width="${size}" height="${size}" ${DECO}`,
  );
const tabEgg = svg([0, 0, 18, 18], `<circle cx="9" cy="9" r="6" fill="none" stroke-width="4" class="s-good"/><circle cx="9" cy="9" r="4" class="f-yolk"/>`, DECO);

function tile(mark, share, size) {
  const [x, y, w, h] = mark.vb;
  const k = (256 * share) / Math.max(w, h);
  const tx = (256 - w * k) / 2 - x * k;
  const ty = (256 - h * k) / 2 - y * k;
  return svg([0, 0, 256, 256], `<rect width="256" height="256" class="f-paper"/><g transform="translate(${n(tx)},${n(ty)}) scale(${n(k)})">${mark.body}</g>`, `width="${size}" height="${size}" class="icon" ${DECO}`);
}

// The Besley g with a yolk in its upper bowl, as an app icon.
function besleyG(gs) {
  const g = gs[0];
  const bowl = g.subs.slice(1).sort((a, b) => a.box[1] - b.box[1])[0].box; // the upper counter
  const yolk = `<circle cx="${n((bowl[0] + bowl[2]) / 2)}" cy="${n((bowl[1] + bowl[3]) / 2)}" r="13" class="f-yolk"/>`;
  return { vb: [g.box[0] - 2, g.box[1] - 2, g.box[2] - g.box[0] + 4, g.box[3] - g.box[1] + 4], body: `<path d="${g.subs[0].d}${g.subs.slice(1).filter((s) => s.box !== bowl).map((s) => s.d).join('')}" class="f-ink"/>` + yolk };
}

// ------------------------------------------------------------------ the carta shown on every screen
const DINER = 'Luz'; // in the app the name comes from the diner's profile
const dishes = [
  { soon: true, name: 'Merluza en salsa verde', mine: '15 min', total: '25 en total', why: 'La merluza es de hoy', kind: 'good', have: 1 },
  { soon: true, name: 'Alcachofas salteadas con huevo', mine: '15 min', total: '', why: 'Las alcachofas, antes del martes', kind: 'good', have: 1 },
  { name: 'Curri verde de pollo con brócoli', mine: '15 min', total: '', why: `Con tofu si viene ${DINER}`, kind: '', have: 1 },
  { name: 'Dal de lentejas rojas con espinacas', mine: '10 min', total: '30 en total', why: 'Vas corto de legumbre', kind: 'good', have: 1 },
  { name: 'Coliflor al Dual Crisp con tahini', mine: '10 min', total: '25 en total', why: 'Nueva para ti', kind: 'food', have: 1 },
  { name: 'Tacos de frijoles y calabaza asada', mine: '15 min', total: '', why: 'Faltan tortillas', kind: '', have: 0.55 },
];
const slug = (name) => name.toLowerCase().normalize('NFD').replace(/[^a-z ]/g, '').trim().split(' ').slice(0, 2).join('-');
const TABS = ['Carta', 'Despensa', 'Compra', 'Semana'];
const tabs = (inner = '') => `<div class="tabs" role="tablist" aria-label="Secciones">${TABS.map((t, i) => `<button type="button" class="tab" role="tab" aria-selected="${i === 0}">${inner}${t}</button>`).join('')}</div>`;
const guest = `<label class="guest">Hoy come ${DINER} <input class="switch" type="checkbox" role="switch" name="comensal"></label>`;
const eggsRow = `<div class="eggs">${[1, 1, 1, 0, 0].map((v) => egg(v, 30)).join('')}</div>`;
const kind = (x) => (x.kind ? ` is-${x.kind}` : '');

// The carta as a printed menu: leaders run to the minutes, an egg at the head of each line.
function menuApp(key, mark, range, logoClass = '') {
  const row = (x) => {
    const id = `${key}-${slug(x.name)}`;
    return `<li class="dish" id="${id}">${egg(x.have)}<a class="dish-name" href="#${id}">${x.name}</a><span class="dish-time">${x.mine}</span><span class="dish-why${kind(x)}">${x.total ? `${x.total}. ` : ''}${x.why}.</span></li>`;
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
${tabs()}`;
}

// Direction C's layout: each dish in its own well.
function wellsApp(key, mark) {
  const row = (x) => {
    const id = `${key}-${slug(x.name)}`;
    return `<li class="dish" id="${id}">${egg(x.have, 40)}<span class="dish-text"><a class="dish-name" href="#${id}">${x.name}</a><span class="dish-why${kind(x)}">${x.mine}. ${x.why}</span></span></li>`;
  };
  const list = (items) => `<ul class="dishes">${items.map(row).join('')}</ul>`;
  return `<header class="app-top"><span class="app-logo">${svg(mark.vb, mark.body, logo('goodfood'))}</span><time datetime="2026-12-28">Lunes 28</time></header>
<div class="range"><p class="range-title">Tienes para 5 días</p>${eggsRow}<p class="range-note">Tres con frescos. Dos de despensa y congelador.</p></div>
${guest}
<h3>Conviene gastar pronto</h3>
${list(dishes.filter((x) => x.soon))}
<h3>Cuando te apetezca</h3>
${list(dishes.filter((x) => !x.soon))}
<p class="note">De temporada esta semana: alcachofa, coliflor, calabaza y naranja.</p>
${tabs(tabEgg)}`;
}

const eggRange = `<div class="range"><p class="range-title">5 días de carta</p>${eggsRow}<p class="range-note">Tres con frescos. Dos de despensa y congelador.</p></div>`;
const figureRange = `<div class="range has-figure"><p class="range-figure">5</p><div><p class="range-title">días de carta</p><p class="range-note">Con lo que hay en casa. Los frescos aguantan hasta el jueves.</p></div></div>`;

// ------------------------------------------------------------------ the page
const candidates = [
  { mark: lineMark(roman), name: '1. Besley con yemas', text: 'El nombre entero en la letra de la carta. Cada «o» es un huevo.', icon: besleyG(roman) },
  { mark: lineMark(italic), name: '2. Besley cursiva', text: 'Lo mismo con más gesto, como el rótulo de una casa de comidas.', icon: besleyG(italic) },
  { mark: stackedMark(roman), name: '3. Apilado', text: 'Good sobre food. Lo que comparten cae en columna y salen cuatro huevos; la g y la f van en otra tinta.' },
  { mark: roundMark(), name: '4. Trazo compartido, redondo', text: 'La idea de A con la mano de C. La g es la clara, la f es la yema.', icon: roundMark({ ood: false }) },
  { mark: inkMark(), name: '5. Trazo compartido, afinado', text: 'El logotipo de A algo más grueso, con remates de bola como los de Besley y un huevo en cada «o».', icon: inkMark({ ood: false }), inksA: true },
  { mark: initialsMark(roman), name: '6. G sobre f', text: 'Las dos iniciales apiladas delante de un solo «ood».' },
];

const cand = (c) => {
  const light = c.inksA ? 'data-theme="a"' : 'data-theme="day"';
  const dark = c.inksA ? 'data-theme="night" data-mode="a"' : 'data-theme="night"';
  const panel = (theme) =>
    `<div class="panel" ${theme}>${svg(c.mark.vb, c.mark.body, logo(`${c.name}, logotipo`))}${c.icon ? `<span class="panel-icon">${tile(c.icon, 0.62, 44)}</span>` : ''}</div>`;
  return `<figure class="cand">${panel(light)}${panel(dark)}<figcaption><b>${c.name}</b> ${c.text}</figcaption></figure>`;
};

const screens = [
  { theme: 'day', layout: 'menu', name: 'Mezcla, de día', app: menuApp('dia', lineMark(roman), eggRange), a: 'El papel salmón, Besley y la carta como menú impreso.', c: 'La berenjena como tinta, la yema y un huevo por plato.' },
  { theme: 'night', layout: 'menu', name: 'Mezcla, de noche', app: menuApp('noche', lineMark(roman), eggRange), a: 'Besley y la carta como menú impreso.', c: 'El fondo berenjena, la clara y la yema.' },
  { theme: 'night', layout: 'wells', name: 'C con la letra de A', app: wellsApp('c', yolkWord()), a: 'Besley en títulos y platos.', c: 'Todo lo demás: fondo, pocillos, pestañas y su logotipo.' },
  { theme: 'a', layout: 'menu', name: 'A con los huevos de C', app: menuApp('a', inkMark(), figureRange, 'is-compact'), a: 'Todo: papel, azul, rojo y su logotipo afinado.', c: 'Un huevo por plato y en cada «o».' },
];

const shot = (s) => `<article class="shot">
<div class="app ${s.layout}" data-theme="${s.theme}">${s.app}</div>
<div class="shot-text"><h3>${s.name}</h3><dl><div><dt>De la A</dt><dd>${s.a}</dd></div><div><dt>De la C</dt><dd>${s.c}</dd></div></dl></div>
</article>`;

const html = `<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>goodfood: logotipos y mezclas de A y C</title>
<meta name="description" content="Segunda ronda de identidad de goodfood: seis logotipos y cuatro pantallas que mezclan la letra y el papel de A con los huevos y los colores de C.">
<link rel="stylesheet" href="r2.css">
</head>
<body>
<main class="board">
<header class="intro">
<h1>Logotipos y mezclas de A y C</h1>
<p>La letra y el papel de A, los huevos y los colores de C. Primero el logotipo, que era lo que faltaba por resolver. Después, cuatro pantallas.</p>
</header>
<section class="part">
<h2>Seis logotipos</h2>
<p>Cada uno, sobre papel salmón y sobre berenjena.</p>
<div class="cands">
${candidates.map(cand).join('\n')}
</div>
</section>
<section class="part">
<h2>Cuatro pantallas</h2>
<p>Las dos primeras son la misma mezcla, de día y de noche. Las otras dos son A y C por separado, con un solo cambio cada una.</p>
<div class="shots">
${screens.map(shot).join('\n')}
</div>
</section>
<p class="closing">Dime un número de logotipo y una pantalla. Si dudas entre dos, los afino juntos.</p>
</main>
</body>
</html>
`;
writeFileSync(join(out, 'index.html'), html);
console.log('ronda-2: index.html');
