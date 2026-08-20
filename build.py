#!/usr/bin/env python3
"""
Build the Hyaku Asura docs site from the design doc.

    python build.py            # re-scrape the doc, then build
    python build.py --local    # build from the cached doc.txt

The doc is the source of truth. Everything under docs/ is generated -- edit the
Google Doc and re-run, don't hand-edit the output.
"""
import io, os, re, sys, html, urllib.request

DOC_ID = "1AlSCyfkDszWNuCYoryqSzSwa4bJIfRsT92utkWwUa94"
EXPORT = f"https://docs.google.com/document/d/{DOC_ID}/export?format=txt"
ROOT = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(ROOT, "doc.txt")
OUT = os.path.join(ROOT, "docs")

# ---------------------------------------------------------------- scrape ----
def fetch():
    req = urllib.request.Request(EXPORT, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8-sig")

# ----------------------------------------------------------------- parse ----
# Range starts at U+1F000, not U+1F300: the doc heads its New Content section with 🆕
# (U+1F195), which the narrower range silently skipped -- dropping the entire section.
EMOJI = re.compile("^[\U0001F000-\U0001FAFF←-➿⬀-⯿️]+\\s*")
# status tokens the doc's own legend defines, longest first so "★ NEW" beats "NEW"
STATUS = ["★ NEW", "◆ REWORKED", "▲ BUFFED", "▼ NERFED", "● RETURNING",
          "✦ IN DEVELOPMENT", "✦ SERVER-DISABLED", "⚪ UNCHANGED", "★ LIVE",
          "IN DEVELOPMENT", "FULL REWORK", "REWORKED", "RETURNING", "ADJUSTED",
          "EXPANDED", "SIDEGRADE", "UNCHANGED", "REMOVED", "NERFED", "BUFFED",
          "CHANGED", "MIXED", "LIVE", "NEW"]
KIND = {"NEW": "new", "LIVE": "new", "REWORKED": "rework", "FULL REWORK": "rework",
        "CHANGED": "rework", "ADJUSTED": "rework", "EXPANDED": "buff",
        "BUFFED": "buff", "NERFED": "nerf", "REMOVED": "nerf",
        "RETURNING": "ret", "UNCHANGED": "ret", "SIDEGRADE": "ret", "MIXED": "ret",
        "IN DEVELOPMENT": "dev", "SERVER-DISABLED": "dev"}

def slug(s):
    s = EMOJI.sub("", s).strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "section"

def split_status(head):
    """'SUMO  FULL REWORK — FAT BUILD' -> ('SUMO', 'FULL REWORK — FAT BUILD', 'rework')"""
    for tok in STATUS:
        i = head.find(tok)
        if i > 0:
            name, rest = head[:i].strip(" —·-"), head[i:].strip()
            bare = re.sub(r"^[^\w]+", "", rest).split("—")[0].split("·")[0].strip()
            return name, rest, KIND.get(bare, "ret")
    return head.strip(), None, None

def is_heading(s):
    if not s or s.startswith(("•", "↳", "←")):
        return False
    letters = [c for c in s if c.isalpha()]
    return bool(letters) and all(c.isupper() for c in letters) and len(s) < 90

def parse(text):
    raw_lines = [l.rstrip() for l in text.replace("\r", "").split("\n")]
    lines = [l.strip() for l in raw_lines if l.strip() and not l.strip().startswith("←")]

    # A real section opens with an emoji Title-Case line that the doc IMMEDIATELY echoes
    # in caps ('🆕 New Content' then '🆕 NEW CONTENT'). The Overview's own NAVIGATION list
    # uses the same emoji+title shape but follows it with a description, so keying off the
    # echo is what separates a genuine section from a link in the table of contents --
    # without it the nav entries opened phantom duplicate sections.
    def opens_section(i):
        s = lines[i]
        if not (EMOJI.match(s) and not is_heading(s) and len(s) < 60):
            return False
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        # Only require that the echo is emoji+CAPS, not that it matches word for word:
        # the doc renames some of them ("Social & QoL" -> "SOCIAL & QUALITY OF LIFE").
        # Nav entries are followed by a sentence, so this still excludes them.
        return bool(EMOJI.match(nxt)) and is_heading(nxt)

    sections, cur, sub = [], None, None
    for i, s in enumerate(lines):
        if opens_section(i):
            title = EMOJI.sub("", s).strip()
            cur = {"title": title, "slug": slug(title), "icon": s[:2].strip(), "blocks": []}
            sections.append(cur); sub = None
            continue
        if cur is None:
            # everything before the first real section is the Overview page
            cur = {"title": "Overview", "slug": "overview", "icon": "📌", "blocks": []}
            sections.append(cur); sub = None
        if EMOJI.match(s) and is_heading(s):             # the caps echo itself
            continue
        if is_heading(s):
            name, status, kind = split_status(s)
            sub = {"name": name, "status": status, "kind": kind, "items": []}
            cur["blocks"].append(sub); continue
        item = ("li", s.lstrip("•").strip()) if s.startswith("•") else \
               ("sub", s.lstrip("↳").strip()) if s.startswith("↳") else ("p", s)
        if sub is None:
            sub = {"name": None, "status": None, "kind": None, "items": []}
            cur["blocks"].append(sub)
        sub["items"].append(item)
    return [s for s in sections if s["blocks"]]

# ------------------------------------------------------------- overrides ----
# The doc is the source of truth for the bulk of the site, but a few entries are wrong or
# are internal notes that shouldn't be public. Corrections live here rather than in the
# generated HTML so re-scraping the doc never silently reverts them. Fix the doc and the
# matching line here can go.

# Entries removed entirely: (section slug, entry name).
DROP_ENTRIES = {
    # Internal QA/verification notes, not player-facing information.
    ("ui-visuals", "IN DEVELOPMENT"),
    ("coming-soon", "ARCHAEOLOGY RUNTIME CHECKS"),
    ("economy-loot", "EXPLOSIVE BARREL OBTAINABILITY"),
    # Internal data-model detail -- lists every private save key. Not for a public page.
    ("technical-performance", "SAVED DATA EXPANSION"),
    # Already shipped, so it does not belong under Coming Soon.
    ("coming-soon", "COMBAT REWORKS"),
}

# Entries relocated to the section they actually belong to: (slug, name) -> target slug.
MOVE_ENTRIES = {
    # Fishing is a phone app: ReplicatedStorage.Modules.PhoneUi.Phone.Frame.Apps.Monitor
    # .Fishing, handler at PhoneUi.Games.FishingHandler. It was filed under Economy & Loot.
    ("economy-loot", "FISHING"): "phone-apps",
    # The catch list belongs with the app. FISH AS FOOD / FISH HUNGER TABLE and the
    # FISH STOCK / FISH MARKET shop stay in Economy -- those are food and shop data.
    ("economy-loot", "CATCHABLE FISH"): "phone-apps",
}

# Individual bullets rewritten or removed: (slug, name) -> [(match, replacement or None)].
EDIT_BULLETS = {
    ("social-qol", "BIKE SKINS"): [
        ("Bikes return from the previous version",
         "Bikes are new in the revamp, with Bike Skins and full bike-model support."),
    ],
    ("coming-soon", "NEW FIGHTING STYLES"): [
        # Judo is not an upcoming style. CombatCalcsData.Styles has no "Judo" entry -- it
        # was renamed to Jujutsu, which is live. (Kung_Fu, by contrast, really is present
        # but incomplete, so that line stays.)
        ("Judo", None),
    ],
    ("coming-soon", "CUSTOMIZATION"): [
        # Duplicates of the removed "still being finalized" filler above.
        ("Implant upgrading is still being finalized", None),
        ("Body Mod / appearance customization is still being finalized", None),
    ],
}

def apply_overrides(sections):
    by_slug = {s["slug"]: s for s in sections}
    moved, dropped, edited = [], [], []
    for s in sections:
        keep = []
        for b in s["blocks"]:
            key = (s["slug"], (b["name"] or "").strip())
            if key in DROP_ENTRIES:
                dropped.append(f"{s['slug']}/{b['name']}")
                continue
            for match, repl in EDIT_BULLETS.get(key, []):
                items = []
                for kind, txt in b["items"]:
                    if kind == "li" and match in txt:
                        edited.append(f"{s['slug']}/{b['name']}: {'edit' if repl else 'drop'} “{txt[:44]}…”")
                        if repl:
                            items.append((kind, repl))
                        continue
                    items.append((kind, txt))
                b["items"] = items
            target = MOVE_ENTRIES.get(key)
            if target and target in by_slug:
                by_slug[target]["blocks"].append(b)
                moved.append(f"{s['slug']}/{b['name']} -> {target}")
                continue
            keep.append(b)
        s["blocks"] = keep
    return dropped, moved, edited

# ------------------------------------------------------------------ emit ----
def e(s):
    return html.escape(s, quote=False)

def nav(sections, active, depth):
    up = "../" if depth else ""
    out = [f'<a class="brand" href="{up}index.html">'
           f'<img src="{up}logo.webp" alt="Hyaku Asura" width="1100" height="588"></a>',
           f'<a class="navitem{" on" if active=="overview" else ""}" href="{up}index.html">Overview</a>']
    for s in sections:
        if s["slug"] == "overview":     # the overview IS index.html, linked above
            continue
        on = " on" if active == s["slug"] else ""
        out.append(f'<a class="navitem{on}" href="{up}docs/{s["slug"]}.html">'
                   f'<span class="ni">{e(s["icon"])}</span>{e(s["title"])}</a>')
    out.append(f'<div class="navgap"></div>'
               f'<a class="navitem sm{" on" if active=="patch001" else ""}" href="{up}patch-001.html">Patch 001 — earlier fixes</a>')
    return "\n".join(out)

def page(title, desc, body, sections, active, depth=0):
    up = "../" if depth else ""
    base = "https://cweamy.github.io/hyaku-asura-updates/"
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} — Hyaku Asura</title>
<meta name="description" content="{e(desc)}">
<link rel="icon" href="{up}icon.png"><meta name="theme-color" content="#0B0C10">
<link rel="canonical" href="{base}{'docs/' + active + '.html' if depth else ''}">
<meta property="og:site_name" content="Hyaku Asura"><meta property="og:type" content="article">
<meta property="og:url" content="{base}{'docs/' + active + '.html' if depth else ''}">
<meta property="og:title" content="{e(title)} — Hyaku Asura">
<meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="{base}embed.jpg">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{base}embed.jpg">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Big+Shoulders+Display:wght@400;600;800;900&family=Chivo:wght@300;400;600&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{up}docs.css">
</head><body>
<input type="checkbox" id="navtoggle" hidden>
<label for="navtoggle" class="burger" aria-label="Menu"><span></span><span></span><span></span></label>
<nav class="side">{nav(sections, active, depth)}</nav>
<main class="doc">{body}</main>
<footer class="fend"><div class="inner">Hyaku Asura Revamp · generated from the design doc · <a href="https://github.com/Cweamy/hyaku-asura-updates">source</a></div></footer>
</body></html>"""

def render_blocks(blocks):
    out = []
    for b in blocks:
        if b["name"]:
            badge = ""
            if b["status"]:
                badge = f'<span class="badge {b["kind"] or "ret"}">{e(b["status"])}</span>'
            out.append(f'<h3 id="{slug(b["name"])}">{e(b["name"])}{badge}</h3>')
        # Emit in DOCUMENT ORDER, grouping consecutive bullets into one list. The previous
        # version wrote every paragraph first and then appended a single <ul> of every
        # bullet in the block, which destroyed the interleaving: a "Name / its bullets /
        # next Name / its bullets" run (Traits V2, the whole zodiac list) rendered as all
        # twelve names stacked together followed by every bullet under the last one, so
        # Pisces looked like it owned all the other traits' effects.
        items = b["items"]
        i = 0
        while i < len(items):
            kind, txt = items[i]
            if kind == "li":
                j = i
                while j < len(items) and items[j][0] == "li":
                    j += 1
                out.append("<ul>" + "".join(f"<li>{e(t)}</li>" for _, t in items[i:j]) + "</ul>")
                i = j
                continue
            if kind == "sub":
                out.append(f'<p class="sub">↳ {e(txt)}</p>')
            else:
                # A short, unpunctuated line immediately followed by bullets is a label for
                # them (the trait names), not prose -- give it a heading so the grouping is
                # visible rather than implied by position alone.
                nxt = items[i + 1][0] if i + 1 < len(items) else None
                if nxt == "li" and len(txt) < 42 and not txt.endswith((".", ":", "!", "?")):
                    out.append(f'<h4 id="{slug(txt)}">{e(txt)}</h4>')
                else:
                    out.append(f"<p>{e(txt)}</p>")
            i += 1
    return "\n".join(out)

def main():
    if "--local" in sys.argv and os.path.exists(CACHE):
        text = io.open(CACHE, encoding="utf-8-sig").read()
    else:
        text = fetch()
        io.open(CACHE, "w", encoding="utf-8").write(text)
    sections = parse(text)
    dropped, moved, edited = apply_overrides(sections)
    print(f"overrides: {len(dropped)} dropped, {len(moved)} moved, {len(edited)} bullets edited")
    for x in dropped: print("  drop  " + x)
    for x in moved:   print("  move  " + x)
    for x in edited:  print("  edit  " + x)
    print()
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):            # stale pages from a previous parse must not survive
        if f.endswith(".html"): os.remove(os.path.join(OUT, f))

    overview, rest = sections[0], sections[1:]
    hero = f"""<div class="hero">
  <img class="keyart" src="keyart.jpg" alt="" width="768" height="212">
  <p class="kick">Design document</p>
  <h1>Hyaku Asura<span>Revamp</span></h1>
  <p class="lede">The full specification: every system, style, stat and number in the rebuild.
  {len(rest)} sections, {sum(len(s['blocks']) for s in sections)} entries, generated straight from the design doc.</p>
</div>
<div class="legend"><b>Status legend</b>
  <span class="badge new">★ NEW</span><span class="badge rework">◆ REWORKED</span>
  <span class="badge buff">▲ BUFFED</span><span class="badge nerf">▼ NERFED</span>
  <span class="badge ret">● RETURNING</span><span class="badge dev">✦ IN DEVELOPMENT</span>
</div>
<div class="cards">""" + "".join(
        f'<a class="card" href="docs/{s["slug"]}.html"><span class="ci">{e(s["icon"])}</span>'
        f'<b>{e(s["title"])}</b><i>{len(s["blocks"])} {"entry" if len(s["blocks"])==1 else "entries"}</i></a>' for s in rest
    ) + "</div>"

    io.open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(
        page("Revamp", "The full Hyaku Asura revamp specification — systems, styles, stats and numbers.",
             hero + render_blocks(overview["blocks"]), sections, "overview", 0))

    for i, s in enumerate(rest):
        prev = rest[i-1] if i else None
        nxt = rest[i+1] if i+1 < len(rest) else None
        pager = '<div class="pager">' + \
            (f'<a href="{prev["slug"]}.html">← {e(prev["title"])}</a>' if prev else "<span></span>") + \
            (f'<a class="nx" href="{nxt["slug"]}.html">{e(nxt["title"])} →</a>' if nxt else "<span></span>") + "</div>"
        body = (f'<p class="kick">{e(s["icon"])} Revamp</p><h1 class="ph">{e(s["title"])}</h1>'
                + render_blocks(s["blocks"]) + pager)
        io.open(os.path.join(OUT, s["slug"] + ".html"), "w", encoding="utf-8").write(
            page(s["title"], f'{s["title"]} — Hyaku Asura revamp specification.', body, sections, s["slug"], 1))

    print(f"built {1+len(rest)} pages, {sum(len(s['blocks']) for s in sections)} entries")
    for s in sections:
        print(f"  {s['slug']:34s} {len(s['blocks']):3d} entries")

if __name__ == "__main__":
    main()
