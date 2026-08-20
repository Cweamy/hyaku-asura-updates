# Hyaku Asura — Update Docs

Live: <https://cweamy.github.io/hyaku-asura-updates/>

## How it works

The Google design doc is the source of truth. `docs/` and `index.html` are **generated** — do not hand-edit them.

```
python build.py           # re-scrape the doc, then rebuild
python build.py --local   # rebuild from the cached doc.txt
```

Edit the doc, run `build.py`, commit, push. GitHub Pages redeploys automatically.

## Structure

- `index.html` — overview + section cards (generated)
- `docs/*.html` — one page per doc section (generated)
- `patch-001.html` — earlier patch notes, hand-written
- `docs.css` — shared styles
- `doc.txt` — cached scrape of the design doc

## Design

The palette is the game's own grade ladder from `StatGradeCalc` (B `#34C2FF`, A `#1AFF00`, S `#4800FF`, SS `#FFEE00`, SSS `#FF8800`), so the site is coloured by the system it documents. Status badges use the doc's own legend.
