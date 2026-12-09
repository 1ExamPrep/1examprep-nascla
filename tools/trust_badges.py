"""Trust badges right under the main Buy now button on every product page.

Shared by every 1 Exam Prep site (same file in each repo). build.py calls inject_all(out_dir) as its last step,
so the badges survive every rebuild. Only claims the store backs up are shown:
  - Secure checkout (Shopify checkout at 1examprep.com)
  - Free USPS Media Mail on books, or instant access by email for online-only products
  - Payment methods the 1 Exam Prep checkout accepts (seen at checkout on Dec 7, 2026)
  - The phone number already on the page
No money-back or guarantee badge: the store lists all sales as final.
"""
import os, re, html

MARK = 'class="trust-badges"'
CSS_ID = "trust-badges-css"
CSS = ("<style id=\"%s\">.trust-badges{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.5rem;margin:.9rem 0 .4rem;padding:0;list-style:none;font-size:.82rem;line-height:1.3;text-align:left;max-width:100%%;box-sizing:border-box}"
       ".trust-badges li{display:flex;align-items:center;gap:.55rem;min-width:0;padding:.55rem .65rem;border:1px solid rgba(127,127,127,.35);border:1px solid color-mix(in srgb,currentColor 22%%,transparent);border-radius:10px;background:color-mix(in srgb,currentColor 4%%,transparent);color:inherit;margin:0;box-sizing:border-box}"
       ".trust-badges li::before{content:none!important;display:none!important}"
       ".trust-badges svg{flex:0 0 22px;width:22px;height:22px;opacity:.85}"
       ".trust-badges div{min-width:0}"
       ".trust-badges b{display:block;font-weight:700;font-size:.84rem}"
       ".trust-badges span{display:block;opacity:.8;overflow-wrap:anywhere}"
       ".trust-badges a{color:inherit;font-weight:700;text-decoration:underline;text-underline-offset:2px;white-space:nowrap}"
       ".r-card .trust-badges{grid-template-columns:1fr}</style>") % CSS_ID

def _svg(path):
    return ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            'stroke-linejoin="round" aria-hidden="true">%s</svg>' % path)
LOCK = _svg('<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/><path d="M12 15v2"/>')
TRUCK = _svg('<path d="M3 6h11v10H3z"/><path d="M14 9h4l3 3v4h-7z"/><circle cx="7" cy="17.5" r="1.8"/><circle cx="17" cy="17.5" r="1.8"/>')
MAIL = _svg('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>')
CARD = _svg('<rect x="2.5" y="5" width="19" height="14" rx="2"/><path d="M2.5 10h19"/><path d="M6 15h4"/>')
PHONE = _svg('<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>')

# (where the buy box starts, the main Buy now link inside it) for each page design in use
ANCHORS = [
    ('id="buyBtn"', None),                                   # Texas, HVAC, Electrical, Plumbing, Virginia, Nevada
    ('class="buybox"', r'<a\b[^>]*\bdata-buy\b[^>]*>'),     # NASCLA
    ('class="pdp-buy"', r'<a\b[^>]*class="btn[^"]*"[^>]*>'),  # Florida
    ('class="r-card r-buy"', r'<a\b[^>]*class="btn[^"]*"[^>]*>'),  # Mississippi
    ('<div class="buy-b">', r'<a\b[^>]*class="btn[^"]*"[^>]*>'),  # North and South Carolina
]
ONLINE = re.compile(r"Online access by email|delivered by email|instant online access", re.I)

def badges(page, region):
    if "Free USPS Media Mail" in page and re.search(r'"shippingLabel":\s*"Free USPS Media Mail"', page):
        online = False                                   # the product's own shipping data says it ships
    elif re.search(r'"shippingLabel":\s*"Online access by email', page):
        online = True                                    # the product's own shipping data says email delivery
    else:
        online = bool(ONLINE.search(region)) and not re.search(r"ships? free|media mail", region, re.I)
    items = ['<li>%s<div><b>Secure checkout</b><span>Encrypted Shopify checkout</span></div></li>' % LOCK]
    if online:
        items.append('<li>%s<div><b>Instant access</b><span>Login details by email</span></div></li>' % MAIL)
    else:
        items.append('<li>%s<div><b>Free shipping</b><span>USPS Media Mail on books</span></div></li>' % TRUCK)
    items.append('<li>%s<div><b>Pay your way</b><span>Visa, Mastercard, Amex, Apple Pay, Shop Pay</span></div></li>' % CARD)
    tel = re.search(r'<a\b[^>]*href="(tel:[^"]+)"[^>]*>(?:\s*<[^>]+>)*\s*([^<]*\d[^<]*)<', page)
    if tel:
        items.append('<li>%s<div><b>Real people</b><span>Call <a href="%s">%s</a></span></div></li>'
                     % (PHONE, html.escape(tel.group(1)), html.escape(html.unescape(tel.group(2).strip()))))
    return '<ul %s aria-label="Why buy here">%s</ul>' % (MARK, "".join(items))

def inject(page):
    """Return the page with badges after the main Buy now link, or None if it has no buy box or already has badges."""
    if MARK in page: return None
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
        out = page[:end] + badges(page, page[i:i + 4000]) + page[end:]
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
    print("Trust badges: added to %d product pages" % n)
    return n
