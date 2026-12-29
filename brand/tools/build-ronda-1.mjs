// Builds the three direction sheets of identity round 1 from the parametric letterforms.
// Run from the repository root: node brand/tools/build-ronda-1.mjs
import { makeAlphabet } from './letters.mjs';
import { writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const out = join(dirname(fileURLToPath(import.meta.url)), '..', 'ronda-1');
const n = (v) => Math.round(v * 100) / 100;
const svg = (vb, body, attrs = '') => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${vb.map(n).join(' ')}" ${attrs}>${body}</svg>`;
const DECO = 'aria-hidden="true" focusable="false"';
const logo = (label, extra = '') => `role="img" aria-label="${label}" class="logo" ${extra}`;

// ------------------------------------------------------------------ A: two inks in register
// "good" and "food" printed on the same spot. The g and the f share one stem; what both words
// share (that stem and "ood") is drawn in the mix, so no blend mode is needed.
function markA({ S = 20, ood = true } = {}) {
  const al = makeAlphabet({ S });
  const xs = al.gStemX(0);
  const barR = 44;
  const o1 = xs + barR + 12;
  const good = al.draw([al.bowl(0), al.gTail(0, { from: -2 })], 'class="k-good"');
  const food = al.draw([al.fStem(xs, { from: -98 }), { d: `M${xs},${-100 + S / 2} L${xs + barR},${-100 + S / 2}` }], 'class="k-food"');
  const mixed = [{ d: `M${xs},-100 L${xs},0` }];
  if (ood) mixed.push(...al.o(o1), ...al.o(o1 + 114), ...al.d(o1 + 228));
  const right = ood ? o1 + 328 : xs + al.hr * 1.766 + S / 2;
  const top = -150 - S / 2;
  const bottom = 50 + S / 2;
  return { vb: [-4, top - 4, right + 8, bottom - top + 8], body: good + food + al.draw(mixed, 'class="k-mix"') };
}

// Centre a mark in a 256 square at a given share of its height.
function tile(mark, groundClass, share, size, wrapClass = '') {
  const [x, y, w, h] = mark.vb;
  const k = (256 * share) / h;
  const tx = (256 - w * k) / 2 - x * k;
  const ty = (256 - h * k) / 2 - y * k;
  const inner = `<rect width="256" height="256" class="${groundClass}"/><g transform="translate(${n(tx)},${n(ty)}) scale(${n(k)})" class="${wrapClass}">${mark.body}</g>`;
  return svg([0, 0, 256, 256], inner, `width="${size}" height="${size}" class="icon" ${DECO}`);
}

// ------------------------------------------------------------------ B: the recipe brace
function brace(x, top, bot, r, dir, S, cls) {
  const mid = (top + bot) / 2;
  const sx = x + dir * r;
  const tip = x + dir * 2 * r;
  const d = `M${x},${top} Q${sx},${top} ${sx},${top + r} L${sx},${mid - r} Q${sx},${mid} ${tip},${mid} Q${sx},${mid} ${sx},${mid + r} L${sx},${bot - r} Q${sx},${bot} ${x},${bot}`;
  return `<path d="${d}" fill="none" stroke-width="${S}" stroke-linecap="butt" stroke-linejoin="round" class="${cls}"/>`;
}

// g over f inside braces, then "ood" once: {g,f}ood.
function lockupB({ S = 16, ood = true } = {}) {
  const al = makeAlphabet({ S, asc: 34, desc: 34, hookR: 30 });
  const top = -298;
  const bot = 8;
  const r = 22;
  const colX = 2 * r + 16;
  const g = `<g transform="translate(${colX},-190)">${al.draw(al.g(0), 'class="k-ink"')}</g>`;
  const f = al.draw(al.f(colX + 46, { barL: 28, barR: 34 }), 'class="k-ink"');
  const rx = colX + 100 + 16;
  let body = brace(2 * r, top + S / 2, bot - S / 2, r, -1, S, 'k-accent') + g + f + brace(rx, top + S / 2, bot - S / 2, r, 1, S, 'k-accent');
  let right = rx + 2 * r + S / 2;
  if (ood) {
    const o1 = rx + 2 * r + 24;
    body += `<g transform="translate(0,-95)">${al.draw([...al.o(o1), ...al.o(o1 + 112), ...al.d(o1 + 224)], 'class="k-ink"')}</g>`;
    right = o1 + 324;
  }
  return { vb: [-S / 2 - 4, top - 4, right + S / 2 + 8, bot - top + 8], body };
}

// The same idea on one line, as a shell would write it.
function inlineB({ S = 16 } = {}) {
  const al = makeAlphabet({ S, asc: 44, desc: 44, hookR: 34 });
  const top = -152;
  const bot = 52;
  const r = 18;
  const gx = 2 * r + 14;
  const comma = `<path d="M${gx + 124},-16 L${gx + 113},22" fill="none" stroke-width="${S}" class="k-accent"/>`;
  const fx = gx + 100 + 60;
  const rx = fx + 76;
  const o1 = rx + 2 * r + 22;
  const body =
    brace(2 * r, top + S / 2, bot - S / 2, r, -1, S, 'k-accent') +
    al.draw(al.g(gx), 'class="k-ink"') +
    comma +
    al.draw(al.f(fx, { barL: 28, barR: 36 }), 'class="k-ink"') +
    brace(rx, top + S / 2, bot - S / 2, r, 1, S, 'k-accent') +
    al.draw([...al.o(o1), ...al.o(o1 + 112), ...al.d(o1 + 224)], 'class="k-ink"');
  return { vb: [-S / 2 - 4, top - 4, o1 + 324 + S / 2 + 8, bot - top + 8], body };
}

// A lone closing brace, used inside the screen to group a list.
const loneBrace = (h) => svg([-4, 0, 44, h], brace(0, 6, h - 6, 16, 1, 6, 'k-accent'), DECO);

// ------------------------------------------------------------------ C: yolks
// Round caps add half a stroke at each end, so stems are drawn short by that much.
function lettersC(S) {
  const al = makeAlphabet({ S, asc: 46, desc: 46, cap: 'round', hookR: 30 });
  const g = (x) => [al.bowl(x), al.gTail(x, { from: -100 + S / 2 })];
  const d = (x) => [al.bowl(x), { d: `M${x + 50 + al.R},${-146} L${x + 50 + al.R},${-S / 2}` }];
  const f = (xs) => [al.fStem(xs, { from: -S / 2 }), al.fBar(xs, { barL: 22, barR: 30 })];
  const yolk = (x) => `<circle cx="${x + 50}" cy="-50" r="${al.R - S / 2}" class="k-yolk"/>`;
  return { al, g, d, f, yolk };
}

function wordC({ S = 30 } = {}) {
  const { al, g, d, f, yolk } = lettersC(S);
  const fStem = 430 + 18 + 22 + S / 2;
  const o3 = fStem + 30 + S / 2 + 8;
  const prims = [...g(0), ...al.o(110), ...al.o(220), ...d(330), ...f(fStem), ...al.o(o3), ...al.o(o3 + 110), ...d(o3 + 220)];
  const yolks = [110, 220, o3, o3 + 110].map(yolk).join('');
  const top = -146 - S / 2;
  const bottom = 46 + S / 2;
  return { vb: [-6, top - 6, o3 + 320 + 12, bottom - top + 12], body: yolks + al.draw(prims, 'class="k-ink"') };
}

function monoC({ S = 30 } = {}) {
  const { al, g, yolk } = lettersC(S);
  return { vb: [-4, -104, 108, 104 + 46 + S / 2 + 4], body: yolk(0) + al.draw(g(0), 'class="k-ink"') };
}

// An egg seen from above; the yolk grows with how much of the dish is at home.
const egg = (fill, size = 40) =>
  svg(
    [0, 0, 40, 40],
    `<circle cx="20" cy="20" r="13" fill="none" stroke-width="10" class="k-ink"/>` + (fill > 0 ? `<circle cx="20" cy="20" r="${n(8 * fill)}" class="k-yolk"/>` : ''),
    `width="${size}" height="${size}" ${DECO}`,
  );
const tabEgg = svg([0, 0, 18, 18], `<circle cx="9" cy="9" r="6" fill="none" stroke-width="4" class="k-ink"/><circle cx="9" cy="9" r="4" class="k-yolk"/>`, DECO);

// ------------------------------------------------------------------ the carta shown on every screen
// In the app the name comes from the diner's profile; here it is the sample diner of the proofs.
const DINER = 'Luz';
const dishes = [
  { soon: true, name: 'Merluza en salsa verde', mine: '15 min', total: '25 en total', why: 'La merluza es de hoy', day: 'hoy', dk: 'lun', date: '2026-12-28', have: 1 },
  { soon: true, name: 'Alcachofas salteadas con huevo', mine: '15 min', total: '', why: 'Las alcachofas, antes del martes', day: 'mar', dk: 'mar', date: '2026-12-29', have: 1 },
  { name: 'Curri verde de pollo con brócoli', mine: '15 min', total: '', why: `Con tofu si viene ${DINER}`, day: 'mié', dk: 'mie', date: '2026-12-30', have: 1 },
  { name: 'Dal de lentejas rojas con espinacas', mine: '10 min', total: '30 en total', why: 'Casi todo de despensa', day: 'jue', dk: 'jue', date: '2026-12-31', have: 1 },
  { name: 'Coliflor al Dual Crisp con tahini', mine: '10 min', total: '25 en total', why: 'El microondas trabaja solo', day: 'sáb', dk: 'sab', date: '2027-01-02', have: 1 },
  { name: 'Tacos de frijoles y calabaza asada', mine: '15 min', total: '', why: 'Faltan tortillas', day: '', dk: '', date: '', have: 0.55 },
];
const TABS = ['Carta', 'Despensa', 'Compra', 'Semana'];
const tabs = (inner = () => '') =>
  `<div class="tabs" role="tablist" aria-label="Secciones">${TABS.map((t, i) => `<button type="button" class="tab" role="tab" aria-selected="${i === 0}">${inner(i)}${t}</button>`).join('')}</div>`;
const guest = `<label class="guest">Hoy come ${DINER} <input class="switch" type="checkbox" role="switch" name="comensal"></label>`;
// A dish row is a list item whose name is the link; until dish pages exist it points at its own row.
const slug = (name) => name.toLowerCase().normalize('NFD').replace(/[^a-z ]/g, '').trim().split(' ').slice(0, 2).join('-');
const list = (items, row, cls = '') => `<ul class="dishes ${cls}">${items.map((x) => `<li class="dish" id="plato-${slug(x.name)}">${row(x, `#plato-${slug(x.name)}`)}</li>`).join('')}</ul>`;
const soon = dishes.filter((x) => x.soon);
const later = dishes.filter((x) => !x.soon);

const page = ({ title, description, css, body }) => `<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title}</title>
<meta name="description" content="${description}">
<link rel="stylesheet" href="${css}">
</head>
<body>
<main class="sheet">
${body}
</main>
</body>
</html>
`;

// ------------------------------------------------------------------ sheet A
{
  const full = markA();
  const rowA = (x, href) =>
    `<a class="dish-name" href="${href}">${x.name}</a><span class="dish-time">${x.mine}</span><span class="dish-why">${x.total ? `${x.total}. ` : ''}${x.why}.</span>`;
  const app = `<div class="app">
<header class="app-top"><span class="app-logo">${svg(full.vb, full.body, logo('goodfood'))}</span><time datetime="2026-12-28">Lunes 28 de diciembre</time></header>
<div class="range"><p class="range-figure">5</p><div><p class="range-title">días de carta</p><p class="range-note">Con lo que hay en casa. Los frescos aguantan hasta el jueves.</p></div></div>
${guest}
<h2>Conviene gastar pronto</h2>
${list(soon, rowA, 'soon')}
<h2>Cuando te apetezca</h2>
${list(later, rowA)}
<p class="note">De temporada esta semana: alcachofa, coliflor, calabaza y naranja. Vas corto de legumbre, por eso está el dal.</p>
${tabs()}
</div>`;
  const icon = (s) => tile(markA({ S: 24, ood: false }), 'k-paper', 0.66, s);
  const brand = `<section class="brand">
<h1>La carta impresa</h1>
<p class="idea">«good» va en una tinta y «food» en otra, impresas en el mismo sitio. Lo que comparten sale en el color de la mezcla.</p>
<figure class="stage">${svg(full.vb, full.body, logo('Logotipo de goodfood a dos tintas'))}</figure>
<div class="marks">
<figure>${icon(96)}<figcaption>Icono, 96 px</figcaption></figure>
<figure>${icon(48)}<figcaption>48 px</figcaption></figure>
<figure>${icon(24)}<figcaption>24 px</figcaption></figure>
<figure class="one-ink">${svg(full.vb, full.body, logo('Logotipo de goodfood a una tinta', 'width="210"'))}<figcaption>A una sola tinta</figcaption></figure>
</div>
<dl class="system">
<div><dt>Azul</dt><dd>Lo que te conviene: aprovechar, equilibrar, comer de temporada.</dd></div>
<div><dt>Rojo</dt><dd>Lo que te apetece: el antojo y lo nuevo.</dd></div>
<div><dt>Mezcla</dt><dd>Donde coinciden. Es la tinta del texto y de la carta.</dd></div>
</dl>
<div class="swatches">
<figure><div class="swatch sw-paper"></div><figcaption>Papel</figcaption></figure>
<figure><div class="swatch sw-good"></div><figcaption>Azul</figcaption></figure>
<figure><div class="swatch sw-food"></div><figcaption>Rojo</figcaption></figure>
<figure><div class="swatch sw-mix"></div><figcaption>Mezcla</figcaption></figure>
</div>
<p class="faces"><b>Besley</b> en los platos, Albert Sans en lo demás.</p>
</section>`;
  writeFileSync(
    join(out, 'a-la-carta-impresa.html'),
    page({
      title: 'goodfood, dirección A: la carta impresa',
      description: 'Primera dirección de identidad para goodfood: dos tintas en registro, letra de carta y la pantalla principal de la app.',
      css: 'a.css',
      body: `${brand}\n<section class="screen" aria-label="La pantalla de la carta en esta dirección">${app}</section>`,
    }),
  );
}

// ------------------------------------------------------------------ sheet B
{
  const stacked = lockupB();
  const line = inlineB();
  const chip = (x) => (x.dk ? `<time class="chip d-${x.dk}" datetime="${x.date}">${x.day}</time>` : '<span></span>');
  const rowB = (x, href) =>
    `<span class="dish-text"><a class="dish-name" href="${href}">${x.name}</a><span class="dish-meta">${x.mine} tuyos${x.total ? `, ${x.total}` : ''}${x.dk ? '' : `. ${x.why}`}</span></span>${chip(x)}`;
  const app = `<div class="app">
<header class="app-head on-field">
<div class="app-top"><span class="app-logo">${svg(line.vb, line.body, logo('goodfood'))}</span><time datetime="2026-12-28">lun 28 dic</time></div>
<p class="range-figure">5 días</p>
<p class="range-note">Comes bien con lo que hay en casa. Los frescos aguantan hasta el jueves.</p>
</header>
${guest}
<h2>Conviene gastar pronto</h2>
${list(soon, rowB)}
<h2>Cuando te apetezca</h2>
${list(later, rowB)}
<div class="season"><ul><li>alcachofa</li><li>coliflor</li><li>calabaza</li><li>naranja</li></ul>${loneBrace(84)}<p>de temporada esta semana</p></div>
${tabs()}
</div>`;
  const icon = (s) => tile(lockupB({ S: 20, ood: false }), 'k-field', 0.7, s, 'on-field');
  const days = [['lun', 'lun'], ['mar', 'mar'], ['mie', 'mié'], ['jue', 'jue'], ['vie', 'vie'], ['sab', 'sáb'], ['dom', 'dom']];
  const brand = `<section class="brand">
<h1>La llave</h1>
<p class="idea">En una receta, una llave agrupa los ingredientes que comparten instrucción. Aquí agrupa la g y la f, que comparten «ood».</p>
<figure class="stage">${svg(stacked.vb, stacked.body, logo('Logotipo de goodfood con llaves'))}</figure>
<div class="marks">
<figure>${icon(96)}<figcaption>Icono, 96 px</figcaption></figure>
<figure>${icon(48)}<figcaption>48 px</figcaption></figure>
<figure>${icon(24)}<figcaption>24 px</figcaption></figure>
<figure class="shell">${svg(line.vb, line.body, logo('goodfood escrito en una línea'))}<figcaption>En tu terminal, <code>echo {g,f}ood</code> escribe «good food».</figcaption></figure>
</div>
<dl class="system">
<div><dt>Color</dt><dd>El del día de la semana, como las etiquetas de fecha de una cocina. Dice de un vistazo qué toca gastar.</dd></div>
<div><dt>Llave</dt><dd>Agrupa lo que varios platos comparten.</dd></div>
<div><dt>Letra</dt><dd>Archivo en los platos. Sometype Mono en cifras y notas, como una comanda.</dd></div>
</dl>
<figure class="shell"><div class="days">${days.map(([k, t]) => `<span class="chip d-${k}">${t}</span>`).join('')}</div><figcaption>Hoy es lunes, así que la app va de azul.</figcaption></figure>
</section>`;
  writeFileSync(
    join(out, 'b-la-llave.html'),
    page({
      title: 'goodfood, dirección B: la llave',
      description: 'Segunda dirección de identidad para goodfood: la llave de las recetas, un color por día de la semana y la pantalla principal de la app.',
      css: 'b.css',
      body: `${brand}\n<section class="screen" aria-label="La pantalla de la carta en esta dirección">${app}</section>`,
    }),
  );
}

// ------------------------------------------------------------------ sheet C
{
  const word = wordC();
  const rowC = (x, href) =>
    `${egg(x.have)}<span class="dish-text"><a class="dish-name" href="${href}">${x.name}</a><span class="dish-meta">${x.mine}. ${x.why}</span></span>`;
  const app = `<div class="app">
<header class="app-top"><span class="app-logo">${svg(word.vb, word.body, logo('goodfood'))}</span><time datetime="2026-12-28">Lunes 28</time></header>
<div class="range">
<p class="range-figure">Tienes para 5 días</p>
<div class="eggs">${[1, 1, 1, 0, 0].map((v) => egg(v, 38)).join('')}</div>
<p class="range-note">Tres con frescos. Dos de despensa y congelador.</p>
</div>
${guest}
<h2>Conviene gastar pronto</h2>
${list(soon, rowC)}
<h2>Cuando te apetezca</h2>
${list(later, rowC)}
<p class="note">De temporada: alcachofa, coliflor, calabaza y naranja. Vas corto de legumbre, por eso está el dal.</p>
${tabs(() => tabEgg)}
</div>`;
  const icon = (s) => tile(monoC(), 'k-paper', 0.6, s);
  const brand = `<section class="brand">
<h1>Yema</h1>
<p class="idea">Las cuatro «o» que comparten good y food son huevos vistos desde arriba.</p>
<figure class="stage">${svg(word.vb, word.body, logo('Logotipo de goodfood con yemas'))}</figure>
<div class="marks">
<figure>${icon(96)}<figcaption>Icono, 96 px</figcaption></figure>
<figure>${icon(48)}<figcaption>48 px</figcaption></figure>
<figure>${icon(24)}<figcaption>24 px</figcaption></figure>
</div>
<dl class="system">
<div><dt>Yema</dt><dd>Se llena según cuánto del plato tienes ya en casa.</dd></div>
<div><dt>Berenjena</dt><dd>El fondo. Oscuro y cálido, lejos del negro.</dd></div>
<div><dt>Letra</dt><dd>M PLUS Rounded, redonda como el logotipo.</dd></div>
</dl>
<div class="swatches">
<figure><div class="swatch sw-paper"></div><figcaption>Berenjena</figcaption></figure>
<figure><div class="swatch sw-well"></div><figcaption>Pocillo</figcaption></figure>
<figure><div class="swatch sw-white"></div><figcaption>Clara</figcaption></figure>
<figure><div class="swatch sw-yolk"></div><figcaption>Yema</figcaption></figure>
</div>
</section>`;
  writeFileSync(
    join(out, 'c-yema.html'),
    page({
      title: 'goodfood, dirección C: yema',
      description: 'Tercera dirección de identidad para goodfood: las o como huevos, fondo berenjena, letra redonda y la pantalla principal de la app.',
      css: 'c.css',
      body: `${brand}\n<section class="screen" aria-label="La pantalla de la carta en esta dirección">${app}</section>`,
    }),
  );
}

// ------------------------------------------------------------------ the board that frames the three sheets
{
  const dirs = [
    { file: 'a-la-carta-impresa', name: 'A. La carta impresa', line: 'Editorial. Dos tintas en registro, letra de carta, papel salmón.', alt: 'Dirección A, la carta impresa: logotipo a dos tintas sobre papel salmón y la carta como un menú impreso' },
    { file: 'b-la-llave', name: 'B. La llave', line: 'Utilitaria. La llave de las recetas, un color por día de la semana, letra de comanda.', alt: 'Dirección B, la llave: logotipo con llaves y la carta como una fila de etiquetas fechadas' },
    { file: 'c-yema', name: 'C. Yema', line: 'Lúdica y cálida. Las o son huevos, fondo berenjena, letra redonda.', alt: 'Dirección C, yema: logotipo con yemas sobre fondo berenjena y la carta con un huevo por plato' },
  ];
  const fig = (d) => `<figure class="dir">
<a class="shot" href="${d.file}.html" aria-label="Abrir ${d.name} en vivo"><img src="capturas/${d.file}.png" width="2880" height="2120" alt="${d.alt}"></a>
<figcaption><div><h2>${d.name}</h2><p>${d.line}</p></div><a class="open" href="${d.file}.html" aria-label="Abrir la página viva de ${d.name}">Abrir la página viva</a></figcaption>
</figure>`;
  const html = `<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>goodfood: tres direcciones de identidad</title>
<meta name="description" content="Primera ronda de identidad de goodfood: tres direcciones con su logotipo, su color, su letra y la misma pantalla de la carta.">
<link rel="stylesheet" href="index.css">
</head>
<body>
<main class="board">
<header class="intro">
<h1>Tres direcciones para goodfood</h1>
<p>Cada una resuelve a su manera la coincidencia de good y food. Las tres enseñan la misma carta, con los mismos platos de invierno, para comparar solo el carácter.</p>
</header>
${dirs.map(fig).join('\n')}
<p class="closing">No hace falta elegir una entera. Vale quedarse con el logotipo de una y el color o la letra de otra.</p>
</main>
</body>
</html>
`;
  writeFileSync(join(out, 'index.html'), html);
}

console.log('ronda-1: index.html, a-la-carta-impresa.html, b-la-llave.html, c-yema.html');
