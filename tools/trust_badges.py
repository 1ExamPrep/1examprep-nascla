"""Trust seals right under the main Buy now button on every product page.

Shared by every 1 Exam Prep site (same file in each repo). build.py calls inject_all(out_dir) as its last step,
so the seals survive every rebuild. Five seals, in the site's own colours (PALETTES, read from each site's
Buy now button and headings on Dec 9, 2026):
  0% financing available, lowest guaranteed prices, 98% pass rate, Google reviews, 250+ 5-star reviews.
The claims were confirmed by the owner on Dec 9, 2026. Change a number in CLAIMS and rebuild to update every page.
"""
import os, re, html, math

CLAIMS = {"pass_rate": "98%", "reviews": "250+", "google_rating": "4.9"}
VERSION = "2"
MARK = 'class="trust-seals"'
CSS_ID = "trust-seals-css"

# host: (seal body, ribbon/accent, text on ribbon)
PALETTES = {
    "passyourmasterelectricianexam.com": ("#1b1f3b", "#ff5a1f", "#ffffff"),
    "passyourhvacexam.com": ("#021f4a", "#fa7a00", "#1a1000"),
    "passyourplumbingexam.com": ("#03183a", "#fa7a00", "#1a1000"),
    "passyourtexascontractorexam.com": ("#002759", "#e2580b", "#ffffff"),
    "passyourfloridacontractorexam.com": ("#14284b", "#1a8f55", "#ffffff"),
    "passyourmississippicontractorexam.com": ("#0e211d", "#b5562c", "#ffffff"),
    "passyournasclaexam.com": ("#2a5fd6", "#8db6ff", "#0b0f1a"),
    "passyournorthcarolinacontractorexam.com": ("#0b3d26", "#d4a12a", "#0b3d26"),
    "passyoursouthcarolinacontractorexam.com": ("#0b2545", "#2e9e5b", "#ffffff"),
    "passyourvirginiacontractorexam.com": ("#2a3f45", "#2f7d5b", "#ffffff"),
    "passyournevadacontractorexam.com": ("#0b2545", "#3d7fd9", "#ffffff"),
}
DEFAULT = ("#1b1f3b", "#ff5a1f", "#ffffff")

CSS = ('<style id="%s">.trust-seals{margin:1rem auto .5rem;text-align:center;max-width:440px}'
       '.trust-seals .ts-row{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:.4rem;align-items:center}'
       '.trust-seals .ts{display:block;width:100%%;aspect-ratio:1/1;line-height:0;text-decoration:none;transition:transform .15s}'
       '.trust-seals a.ts:hover{transform:translateY(-2px)}'
       '.trust-seals svg{width:100%%;height:100%%;display:block;overflow:visible}'
       '.trust-seals .ts-note{margin:.45rem 0 0;font-size:.8rem;line-height:1.35;opacity:.85}'
       '.trust-seals .ts-note a{color:inherit;font-weight:700;white-space:nowrap}</style>') % CSS_ID

F = 'font-family="Arial Black,Arial,Helvetica,sans-serif" font-weight="900" text-anchor="middle"'

def _ribbon(y, label, acc, txt, w=96, size=9.5):
    x = (100 - w) / 2
    return ('<path d="M%.1f %.1f h%.1f l-5 6 l5 6 h-%.1f l5 -6z" fill="%s" opacity=".75"/>' % (x - 5, y, w + 10, w + 10, acc)
            + '<rect x="%.1f" y="%.1f" width="%.1f" height="12" rx="1.5" fill="%s"/>' % (x, y, w, acc)
            + '<text x="50" y="%.1f" %s font-size="%s" fill="%s" letter-spacing=".3">%s</text>' % (y + 9.3, F, size, txt, label))

def _stars(cx, y, n=5, r=4.2, gap=9.2, fill="#ffc83d"):
    out, x0 = [], cx - gap * (n - 1) / 2
    for i in range(n):
        x, pts = x0 + i * gap, []
        for k in range(10):
            ang, rr = -math.pi / 2 + k * math.pi / 5, (r if k % 2 == 0 else r * 0.45)
            pts.append("%.2f,%.2f" % (x + rr * math.cos(ang), y + rr * math.sin(ang)))
        out.append('<polygon points="%s" fill="%s"/>' % (" ".join(pts), fill))
    return "".join(out)

def _scallop(cx, cy, r, n=20, depth=3.2):
    pts = []
    for k in range(n * 2):
        ang, rr = k * math.pi / n, (r if k % 2 == 0 else r - depth)
        pts.append("%.2f,%.2f" % (cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    return " ".join(pts)

def seals_svg(main, acc, txt):
    S = '<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">%s</svg>'
    fin = S % ('<circle cx="50" cy="50" r="46" fill="%s"/><circle cx="50" cy="50" r="40" fill="none" stroke="#fff" stroke-width="1.4" stroke-dasharray="2.5 2"/>' % main
               + '<text x="50" y="50" %s font-size="27" fill="#fff">0%%</text>' % F
               + _ribbon(56, "FINANCING", acc, txt)
               + '<text x="50" y="80" %s font-size="7.5" fill="#fff" letter-spacing=".6">AVAILABLE</text>' % F)
    low = S % ('<polygon points="%s" fill="%s"/>' % (_scallop(50, 50, 48), main)
               + '<circle cx="50" cy="50" r="38" fill="none" stroke="#fff" stroke-width="1.3"/>'
               + '<text x="50" y="40" %s font-size="12" fill="#fff">LOWEST</text>' % F
               + _ribbon(45, "GUARANTEED", acc, txt, w=98, size=9)
               + '<text x="50" y="71" %s font-size="12" fill="#fff">PRICES</text>' % F)
    pas = S % ('<polygon points="50,3 84,16 97,50 84,84 50,97 16,84 3,50 16,16" fill="%s"/>' % main
               + '<polygon points="50,10 79,21 90,50 79,79 50,90 21,79 10,50 21,21" fill="none" stroke="#fff" stroke-width="1.3"/>'
               + '<text x="50" y="50" %s font-size="25" fill="#fff">%s</text>' % (F, html.escape(CLAIMS["pass_rate"]))
               + _ribbon(56, "PASS RATE", acc, txt)
               + _stars(50, 79, n=3, r=3.4, gap=8, fill="#fff"))
    word = main if acc.lower() in ("#8db6ff", "#d4a12a") else acc
    goo = S % ('<rect x="4" y="4" width="92" height="92" rx="18" fill="#fff" stroke="%s" stroke-width="3"/>' % main
               + '<text x="50" y="30" font-family="Arial,Helvetica,sans-serif" font-weight="700" text-anchor="middle" font-size="15" fill="%s">Google</text>' % main
               + '<text x="50" y="60" %s font-size="25" fill="%s">%s</text>' % (F, main, html.escape(CLAIMS["google_rating"]))
               + _stars(50, 72, n=5, r=4.6, gap=10.5, fill="#f4b400")
               + '<text x="50" y="90" %s font-size="8.5" fill="%s" letter-spacing=".4">REVIEWS</text>' % (F, word))
    rev = S % ('<circle cx="50" cy="50" r="46" fill="%s"/><circle cx="50" cy="50" r="40" fill="none" stroke="%s" stroke-width="2.2"/>' % (main, acc)
               + _stars(50, 22, n=5, r=3.6, gap=8, fill="#ffc83d")
               + '<text x="50" y="52" %s font-size="23" fill="#fff">%s</text>' % (F, html.escape(CLAIMS["reviews"]))
               + _ribbon(58, "5-STAR REVIEWS", acc, txt, w=100, size=8))
    return fin, low, pas, goo, rev

def seals_html(page):
    m = re.search(r'<link rel="canonical" href="https?://(?:www\.)?([^/"]+)', page)
    host = m.group(1).lower() if m else ""
    main, acc, txt = PALETTES.get(host, DEFAULT)
    fin, low, pas, goo, rev = seals_svg(main, acc, txt)
    tel = re.search(r'<a\b[^>]*href="(tel:[^"]+)"[^>]*>(?:\s*<[^>]+>)*\s*([^<]*\d[^<]*)<', page)
    if tel:
        t_href, t_text = html.escape(tel.group(1)), html.escape(html.unescape(tel.group(2).strip()))
        fin_tag = '<a class="ts" href="%s" aria-label="0%% financing available. Call %s to ask.">%s</a>' % (t_href, t_text, fin)
        note = '<p class="ts-note">Call <a href="%s">%s</a> to ask about financing.</p>' % (t_href, t_text)
    else:
        fin_tag = '<span class="ts" role="img" aria-label="0% financing available">%s</span>' % fin
        note = '<p class="ts-note">Call us to ask about financing.</p>'
    items = [fin_tag,
             '<span class="ts" role="img" aria-label="Lowest guaranteed prices">%s</span>' % low,
             '<span class="ts" role="img" aria-label="%s pass rate">%s</span>' % (html.escape(CLAIMS["pass_rate"]), pas),
             '<a class="ts" href="/reviews/" aria-label="Google reviews, rated %s out of 5. Read the reviews.">%s</a>' % (html.escape(CLAIMS["google_rating"]), goo),
             '<a class="ts" href="/reviews/" aria-label="%s five-star reviews. Read the reviews.">%s</a>' % (html.escape(CLAIMS["reviews"]), rev)]
    return '<div %s data-v="%s"><div class="ts-row">%s</div>%s</div>' % (MARK, VERSION, "".join(items), note)

# (where the buy box starts, the main Buy now link inside it) for each page design in use
ANCHORS = [
    ('id="buyBtn"', None),                                         # Texas, HVAC, Electrical, Plumbing, Virginia, Nevada
    ('class="buybox"', r'<a\b[^>]*\bdata-buy\b[^>]*>'),           # NASCLA
    ('class="pdp-buy"', r'<a\b[^>]*class="btn[^"]*"[^>]*>'),      # Florida
    ('class="r-card r-buy"', r'<a\b[^>]*class="btn[^"]*"[^>]*>'), # Mississippi
    ('<div class="buy-b">', r'<a\b[^>]*class="btn[^"]*"[^>]*>'),  # North and South Carolina
]
# earlier versions to remove before adding the current one
OLD = [re.compile(r'<ul class="trust-badges".*?</ul>', re.S), re.compile(r'<style id="trust-badges-css">.*?</style>\n?', re.S),
       re.compile(r'<div class="trust-seals".*?<p class="ts-note">.*?</p></div>', re.S), re.compile(r'<style id="trust-seals-css">.*?</style>\n?', re.S)]

def inject(page):
    """Return the page with seals after the main Buy now link (replacing any older version), or None if nothing changes."""
    if 'class="trust-seals" data-v="%s"' % VERSION in page: return None
    for rx in OLD: page = rx.sub("", page)
    for start, link_rx in ANCHORS:
        i = page.find(start)
        if i < 0: continue
        if link_rx is None:  # the marker is on the link itself
            a = page.rfind("<a", 0, i)
        else:
            m = re.compile(link_rx).search(page, i)
            if not m or m.start() - i > 4000: continue
            a = m.start()
        end = page.find("</a>", a)
        if a < 0 or end < 0: continue
        end += 4
        out = page[:end] + seals_html(page) + page[end:]
        if CSS_ID not in out and "</head>" in out:
            h = out.index("</head>"); out = out[:h] + CSS + "\n" + out[h:]
        return out
    return None

def inject_all(out_dir):
    n = 0
    for d, dirs, files in os.walk(out_dir):
        dirs[:] = [x for x in dirs if x not in (".git", ".github", "source", "node_modules", "tools", "brand", "content", "store", "templates")]
        if "index.html" not in files: continue
        p = os.path.join(d, "index.html")
        t = open(p, encoding="utf-8").read()
        if '"Product"' not in t: continue
        new = inject(t)
        if new: open(p, "w", encoding="utf-8").write(new); n += 1
    print("Trust seals: added to %d product pages" % n)
    return n
