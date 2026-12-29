// Builds identity round 3: ways of joining the g and the f of logotype 1 (Besley with yolks), dark only.
// Run from the repository root: node brand/tools/build-ronda-3.mjs
//
// Outlines in brand/ronda-3/besley/ (wordmark.py, Besley[wght].ttf, weight 800, cap height 100, pad 0):
//   roman-800: the word "goodfood", kerned.   parts-800: the letters "fjd", unkerned.
import { n, svg, logo, loadWord, stem, whole, moved, run, clip, tile, menuApp, eggsRow } from './kit.mjs';
import { writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const out = join(dirname(fileURLToPath(import.meta.url)), '..', 'ronda-3');
const roman = loadWord(join(out, 'besley', 'roman-800'), 'goodfood');
const [F, J, D] = loadWord(join(out, 'besley', 'parts-800'), 'fjd');
const G = roman[0];
const XH = -69.33; // the x-height line
const endOf = (g, dx = 0) => g.x0 + dx + g.box[2];

// The upper counter of the g: its eye.
const eyeBox = G.subs.slice(1).sort((a, b) => a.box[1] - b.box[1])[0].box;

// Logotype 1, unchanged: the whole name, a yolk on each o.
function linea() {
  return { vb: [G.box[0] - 2, F.box[1] - 2, endOf(roman[7]) - G.box[0] + 4, G.box[3] - F.box[1] + 4], body: run(roman) };
}

// The g of Besley is a face: an eye above, a mouth below, a nose where type calls it an ear. The hook of
// the f stands on its head as a quiff, and that ear does the work of the f's bar.
function tupe({ eye = false, blond = false, ood = true } = {}) {
  const [fl, fr] = stem(F);
  const dx = eyeBox[2] - fl; // the stem of the f over the right side of the head
  const top = F.box[1] - 2;
  // Blond: the hook, plus enough stem to tuck behind the head, which is drawn over it. Otherwise the bar stays too.
  const quiff = blond
    ? moved(clip(whole(F, 'f-yolk'), [fl - 0.5, top, 200, XH - 1 - top]) + clip(whole(F, 'f-yolk'), [fl, XH - 2, fr - fl - 5, 7]), dx)
    : moved(clip(whole(F, 'f-ink'), [fl - 0.5, top, 200, -57 - top]), dx);
  const pupil = eye ? `<circle cx="${n((eyeBox[0] + eyeBox[2]) / 2)}" cy="${n((eyeBox[1] + eyeBox[3]) / 2)}" r="9.5" class="f-yolk"/>` : '';
  let body = quiff + whole(G, 'f-ink') + pupil;
  let right = Math.max(G.box[2], dx + F.box[2]);
  if (ood) {
    body += run(roman.slice(1, 4));
    right = endOf(roman[3]);
  }
  return { vb: [G.box[0] - 2, top, right - G.box[0] + 4, G.box[3] - top + 2], body };
}

// A one-eyed g made of Besley's own parts (the bowl of the d, the tail of the j) that shares its stem
// with the f, as direction A did.
function tallo({ blond = false, ood = true } = {}) {
  const [dl, dr] = stem(D);
  const [fl, fr] = stem(F);
  const [jl] = stem(J);
  const top = F.box[1] - 2;
  const bowl = clip(whole(D, 'f-ink'), [D.box[0] - 2, XH - 4, dr - D.box[0] + 2.2, 80]);
  const tail = moved(clip(whole(J, 'f-ink'), [J.box[0] - 2, -20, J.box[2] - J.box[0] + 4, 66]), dl - jl);
  const fdx = dl - fl;
  const upper = blond
    ? moved(clip(whole(F, 'f-yolk'), [fl, top, 200, XH + 0.5 - top]) + clip(whole(F, 'f-yolk'), [fr - 0.3, XH - 1, 200, 15]), fdx)
    : moved(clip(whole(F, 'f-ink'), [fl, top, 200, -16 - top]), fdx);
  let body = bowl + tail + upper;
  let right = fdx + F.box[2];
  if (ood) {
    const dx = fdx - roman[4].x0; // the kerned distance from f to o
    body += run(roman.slice(5), dx);
    right = endOf(roman[7], dx);
  }
  return { vb: [D.box[0] - 2, top, right - D.box[0] + 4, J.box[3] - top + 2], body };
}

// The g and the f side by side, tied where the ear of one meets the bar of the other.
function ligadura() {
  const fdx = G.box[2] - 10 - F.box[0];
  const dx = fdx - roman[4].x0;
  const top = F.box[1] - 2;
  return { vb: [G.box[0] - 2, top, endOf(roman[7], dx) - G.box[0] + 4, G.box[3] - top + 2], body: whole(G, 'f-ink') + moved(whole(F, 'f-ink'), fdx) + run(roman.slice(5), dx) };
}

// Logotype 1 with the quiffed g beside it as the app's mascot.
function conMascota() {
  const m = tupe({ eye: true, ood: false });
  const [x, y, w, h] = m.vb;
  const S = 150;
  const k = (S * 0.68) / Math.max(w, h);
  const icon = `<rect width="${S}" height="${S}" rx="${S * 0.22}" class="f-paper"/><g transform="translate(${n((S - w * k) / 2 - x * k)},${n((S - h * k) / 2 - y * k)}) scale(${n(k)})">${m.body}</g>`;
  const wx = S + 40 - G.box[0];
  return { vb: [0, 0, wx + endOf(roman[7]) + 2, S], body: icon + moved(run(roman), wx, S / 2 + 35) };
}

const icons = (make) => `<span class="panel-icon">${tile(make(), 0.66, 64)}${tile(make(), 0.66, 32)}</span>`;
const candidates = [
  { mark: tupe(), name: '1. Tupé', text: 'La g de Besley, entera. El gancho de la f le sale de la cabeza y su oreja hace de barra.', icon: () => tupe({ ood: false }) },
  { mark: tupe({ eye: true }), name: '2. Tupé con ojo', text: 'Lo mismo, con una yema en el hueco de arriba. Aquí la cara se ve sola: ojo, boca, nariz y tupé.', icon: () => tupe({ eye: true, ood: false }) },
  { mark: tupe({ eye: true, blond: true }), name: '3. Tupé rubio', text: 'El gancho de la f en yema. La g es la clara y la f la yema.', icon: () => tupe({ eye: true, blond: true, ood: false }) },
  { mark: tallo(), name: '4. Tallo compartido', text: 'Una g de un solo ojo hecha con piezas de Besley, que comparte el trazo vertical con la f, como en A.', icon: () => tallo({ ood: false }) },
  { mark: ligadura(), name: '5. Ligadura', text: 'La g y la f una al lado de la otra, unidas donde la oreja toca la barra.' },
  { mark: conMascota(), name: '6. Nombre entero con mascota', text: 'El logotipo 1 tal cual, y la g con tupé como icono de la app.' },
];
const cand = (c) =>
  `<figure class="cand is-single"><div class="panel" data-theme="night">${svg(c.mark.vb, c.mark.body, logo(`${c.name}, logotipo`))}${c.icon ? icons(c.icon) : ''}</div><figcaption><b>${c.name}</b> ${c.text}</figcaption></figure>`;

const range = `<div class="range has-figure"><p class="range-figure">5</p><div><p class="range-title">días de carta</p>${eggsRow}<p class="range-note">Tres con frescos. Dos de despensa y congelador.</p></div></div>`;
const screens = [
  { key: 'uno', name: 'Con el logotipo 1', text: 'El nombre entero en la cabecera.', mark: linea(), cls: '' },
  { key: 'tupe', name: 'Con la g de tupé', text: 'La misma pantalla con la variación 2 en la cabecera.', mark: tupe({ eye: true }), cls: 'is-compact' },
];
const shot = (s) => `<article class="shot">
<div class="app menu" data-theme="night">${menuApp(s.key, s.mark, range, s.cls)}</div>
<div class="shot-text"><h3>${s.name}</h3><p>${s.text}</p></div>
</article>`;

const html = `<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>goodfood: la g y la f, juntas</title>
<meta name="description" content="Tercera ronda de identidad de goodfood: seis maneras de juntar la g y la f del logotipo en Besley, y la pantalla de noche con el cinco grande.">
<link rel="stylesheet" href="r3.css">
</head>
<body>
<main class="board">
<header class="intro">
<h1>La g y la f, juntas</h1>
<p>Variaciones del logotipo 1, en oscuro. Las tres primeras siguen tu idea: la g de Besley es una cara y el gancho de la f le hace de tupé.</p>
</header>
<section class="part">
<h2>Seis maneras de juntarlas</h2>
<p>Abajo a la derecha de cada una, cómo quedaría de icono.</p>
<div class="cands">
${candidates.map(cand).join('\n')}
</div>
</section>
<section class="part">
<h2>La pantalla de noche, con el cinco grande</h2>
<p>La base que elegiste, con el número que te gustó de A.</p>
<div class="shots">
${screens.map(shot).join('\n')}
</div>
</section>
<p class="closing">Dime un número. Si el tupé te convence, afino la unión y dibujo el icono a todos sus tamaños.</p>
</main>
</body>
</html>
`;
writeFileSync(join(out, 'index.html'), html);
console.log('ronda-3: index.html');
console.log('  f box', F.box.map(n).join(' '), 'stem', stem(F).map(n).join(' '));
console.log('  j box', J.box.map(n).join(' '), 'stem', stem(J).map(n).join(' '));
console.log('  d box', D.box.map(n).join(' '), 'stem', stem(D).map(n).join(' '));
console.log('  g box', G.box.map(n).join(' '), 'eye', eyeBox.map(n).join(' '), 'adv', n(G.adv));
