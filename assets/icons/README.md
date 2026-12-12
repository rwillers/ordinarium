# Icon sources

`touch-icon-celtic.svg` is the canonical vector source for Ordinarium's
favicon, Apple touch icons, and web app icons. It uses the same B2 Celtic-cross
geometry as Occasional Prayers. The cross and ring use wine (`#792b3d`) on
a flat, opaque parchment background (`#e8ddcc`).

`icon-celtic.html` is a standalone generator with an embedded copy of the
geometry and palette. Keep it in sync with the SVG. Render each PNG at its
final dimensions and save it in `ordinarium/static/images/`. The multi-size
`favicon.ico` contains independent 16, 32, and 48 pixel renders of the SVG.

The header and footer use `ordinarium/static/images/cross.svg` as a transparent
mask that takes the wordmark color in each theme. The legacy `coda-celtic.svg`
and `coda.png` retain their original 10% black treatment.
