# The identity

What goodfood looks like is decided in [DESIGN.md](../DESIGN.md). This folder holds what that identity is made of.

| Path | What it is |
| --- | --- |
| `logo/goodfood.svg` | The logotype, tight to its ink, for the aubergine ground. |
| `logo/goodfood-plate.svg` | The logotype on its own aubergine plate, for any other ground. |
| `logo/icon.svg` | The icon: the g and its f on a full square, safe for a circular mask. |
| `logo/favicon.svg` | The same face with rounded corners, for a browser tab or a dashboard tile. |
| `logo/src/` | Besley's outlines for the word "goodfood" and for the letters the mark is cut from. |
| `fonts/` | Besley and Albert Sans as variable fonts, each with its licence, the SIL Open Font License. |
| `tools/build-logo.mjs` | Draws the four files of `logo/` from the outlines. |
| `tools/export-app-assets.sh` | Writes what the application serves into `frontend/public/`: the favicon, the logotype, the icons as bitmaps and the typefaces cut down to the characters the interface uses. |

The colours, the type scale and the spacing live with the interface, in `frontend/src/design-system/tokens.css`.

## Rebuilding

```sh
node brand/tools/build-logo.mjs
CHROME=/path/to/chromium sh brand/tools/export-app-assets.sh
```

Both write the same bytes every time, so a run that changes nothing leaves the repository clean. The logotype is never redrawn by hand or set in a font.
