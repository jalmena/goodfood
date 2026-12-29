// Parametric monoline letterforms for the goodfood identity explorations.
// The baseline is y = 0 and the x-height line is y = -100 (SVG y grows downward).
// A round letter is 100 units wide whatever the stroke, so letters space on one grid.
// Letters are returned as stroke primitives; colour is given by the caller as an attribute string.

export function makeAlphabet({ S = 20, asc = 50, desc = 50, cap = 'butt', hookR = null } = {}) {
  const R = 50 - S / 2; // centre-line radius of a bowl
  const hr = hookR ?? R; // radius of the f hook and the g tail
  const n = (v) => Math.round(v * 100) / 100;
  const polar = (cx, cy, r, deg) => [n(cx + r * Math.cos((deg * Math.PI) / 180)), n(cy + r * Math.sin((deg * Math.PI) / 180))];

  const bowl = (x) => ({ c: [x + 50, -50, R] });
  const o = (x) => [bowl(x)];
  const d = (x) => [bowl(x), { d: `M${x + 50 + R},${-100 - asc} L${x + 50 + R},0` }];

  // g: the stem sits on the right of the bowl and ends in a tail that curls left under it.
  const gStemX = (x) => x + 50 + R;
  const gTail = (x, { from = -100, tailTo = 150 } = {}) => {
    const sx = gStemX(x);
    const cy = desc - hr;
    const [ex, ey] = polar(sx - hr, cy, hr, tailTo);
    return { d: `M${sx},${from} L${sx},${n(cy)} A${hr},${hr} 0 0 1 ${ex},${ey}` };
  };
  const g = (x, opts) => [bowl(x), gTail(x, opts)];

  // f: a stem with a hook curling right, and a bar hanging from the x-height line.
  const fStem = (xs, { from = 0, hookTo = -40 } = {}) => {
    const cy = -100 - asc + hr;
    const [ex, ey] = polar(xs + hr, cy, hr, hookTo);
    return { d: `M${xs},${from} L${xs},${n(cy)} A${hr},${hr} 0 0 1 ${ex},${ey}` };
  };
  const fBar = (xs, { barL = 30, barR = 42 } = {}) => ({ d: `M${xs - barL},${-100 + S / 2} L${xs + barR},${-100 + S / 2}` });
  const f = (xs, opts = {}) => [fStem(xs, opts), fBar(xs, opts)];

  const draw = (prims, attrs = '') =>
    prims
      .map((p) =>
        p.c
          ? `<circle cx="${p.c[0]}" cy="${p.c[1]}" r="${p.c[2]}" fill="none" stroke-width="${S}" ${attrs}/>`
          : `<path d="${p.d}" fill="none" stroke-width="${S}" stroke-linecap="${cap}" stroke-linejoin="round" ${attrs}/>`,
      )
      .join('');

  return { S, R, hr, asc, desc, bowl, o, d, g, gTail, gStemX, f, fStem, fBar, draw };
}
