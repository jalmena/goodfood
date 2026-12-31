# Design: goodfood

The locked system. Every Hallmark run reads this first and screens share it. Change it on purpose; the file is the rule.

## System
- Genre: editorial
- Shape of the first page: app screen (the menu, a printed one whose price column is minutes)
- Theme: custom (vibe: "Besley, egg, aubergine, quiff")
- Axes: dark/slab-serif/warm · posture: committed · dark only, there is no light theme

## Identity
- The name is always lowercase: goodfood.
- Logotype: Besley's g in egg white with a yolk in its eye, and the f, in yolk, standing behind it. The f's hook rises over the head as a quiff, its stem shows again under the head, and the g's ear is its bar. Then "ood", a round yolk on each o. Files in `brand/logo/`, built by `brand/tools/build-logo.mjs`. Never redraw it by hand or set it in a font.
- Icon: the g and its f alone on a full aubergine square (`icon.svg`, safe for a circular mask).
- On a ground that is not aubergine, use the plate (`goodfood-plate.svg`). On any light ground the egg whites stay white.
- Eggs are the product's one figure. An egg seen from above stands for a dish: its yolk grows with how much of the dish is already at home. A row of eggs counts days. In the week an egg is a meal or a serving: with its yolk when it got there, without it when it is still wanted. A ceiling, such as meat, is said in words and not drawn: a row of eggs would look like something reached. In the moment a dish is cooked its egg heads the screen, larger than anywhere else, and its yolk then answers with the cook: larger for a dish worth repeating, smaller for one that did not convince. Nothing else is drawn.
- Egg white says what is good for you, yolk says what you will fancy: a reason in ink is about using up, balance or season; a reason in yolk is about appetite or novelty.
- Diners are shown by name, taken from their profile, never by a pronoun.

## Tokens
`frontend/src/design-system/tokens.css` is the source of truth. The roles:
```css
:root {
  --color-paper: oklch(27% 0.075 335);  --color-paper-2: oklch(32% 0.082 335);  --color-paper-3: oklch(38% 0.088 335);
  --color-ink: oklch(96.5% 0.015 92);  --color-ink-2: oklch(90% 0.02 92);  --color-muted: oklch(80% 0.035 335);  --color-rule: oklch(44% 0.07 335);
  --color-accent: oklch(83% 0.168 86);  --color-accent-ink: oklch(26% 0.06 335);  --color-focus: oklch(86% 0.17 90);
  --font-display: "Besley", ui-serif, Georgia, serif;  --font-body: "Albert Sans", ui-sans-serif, system-ui, sans-serif;
  --radius-card: 6px;  --radius-pill: 999px;  --rule-hair: 1px;  --shadow-card: none;
}
```
The spacing scale, the type scale, the easings and the durations live in the same file.

## Type
- Besley for dish names, headings and figures; Albert Sans for everything else. Both are under the SIL Open Font License and served by goodfood itself, cut from the files in `brand/fonts/`; no font is fetched from a third party.
- Three weights in running use: 400, 600, 800. The big figure ("5 días de carta") is Besley 900 at `--text-figure`, in yolk.
- A list of dishes is a menu: the name in Besley 600, dot leaders from its last word, the minutes of hands-on work at the right, the reason below in a smaller size.

## Controls
- Primary: yolk fill with `--color-accent-ink` text · pill radius · 40px, with a 44px hit target
- Secondary: text or a hairline outline in ink · same radius and height
- A whole menu row is one target: its name is the link and the hit area stretches over the row.
- Tabs: four, text only, at the foot of the screen; the current one takes `--color-paper-2` and a yolk bar above.
- A choice that stays is a pill; something that is picked and done is a row. Plates and dishes are rows, in Besley.
- What was just written down is said in a line above the tabs, with its way back, and the line leaves by itself.
- A form that can lose what was typed keeps its way to save in sight, in a bar above the tabs. What cannot be taken back asks first, in place.
- A list too long for its screen has a screen of its own, reached by one row.
- A screen that asks never opens as a form: one question is there, and the next come with the first answer. Every answer is kept as it is given, and none is owed.
- The answer to a press that has to wait is written under its control, in a place kept for it from the start: nothing moves when it comes, and it is brought clear of the tabs. While it waits, the control says so, stays where the keyboard left it and takes no second press.
- A fill under the pointer is for a device that has one. On a phone, what was tapped goes back to how it was.

## Motion
- Character: still; state changes only (`--dur-micro`, `--dur-short`); under reduced motion everything ends at once.
- One thing moves, and only one: the moment a dish is cooked. The moment covers the screen and its egg heads it, seen from above like every egg here: the white spreads, the yolk falls in and settles (`--dur-beat`, `--ease-spring`). Its row of the menu is printed under it, and the minutes roll to "Hecho", in yolk, on the line of the name. A tap anywhere ends the movement at once, and what has not come up yet cannot be hit. Nothing else borrows it: the stillness everywhere else is what gives it weight.

## Exports
`frontend/src/design-system/tokens.css` in this project. The files of the identity are in `brand/`, with the tools that build them. The three rounds that led here are in the repository's history, up to version 0.8.0.
