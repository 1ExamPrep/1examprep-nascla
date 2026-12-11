#!/usr/bin/env python3
"""Post-build integrity pass: runs on the finished HTML after build.py, the same on every exam site.

Why: Google's spam policies flag networks of near-identical pages (doorway abuse, scaled content). This pass
keeps each site's pages distinct and its ownership plain:

  1. Package pages: license-level sections (exam details, licensing steps, state requirements...) that repeat
     on every package of a license are removed and replaced by one short pointer to the license page,
     which is the single home of those facts. FAQ questions that only repeat them go too, from the page and
     from the FAQPage schema.
  2. Same package, older code year (or the same title twice): rel=canonical to the current one, a visible
     edition note, and out of the sitemap. The page stays live for shoppers.
  3. Page rules from integrity.json strip sitewide boilerplate blocks from given page types.
  4. A visible "run by 1 Exam Prep" line in every footer, plus an /about/ page with AboutPage schema.
  5. A free practice test page (/free-practice-test/) from tools/quiz/<set>.json, with Quiz schema.
  6. Optional: the electrical calculators page (/electrical-calculators/).

Settings: integrity.json next to this file. Every step is idempotent, so running it twice changes nothing.
Usage: python3 tools/site_integrity.py [SITE_ROOT]
"""
import html as H, json, os, re, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "integrity.json"), encoding="utf-8"))
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else CFG.get("root", os.path.dirname(HERE)))
SITE = CFG["siteUrl"].rstrip("/") + "/"
BRAND, OWNER, OWNER_URL = CFG["brand"], CFG.get("owner", "1 Exam Prep"), CFG.get("ownerUrl", "https://1examprep.com")
TODAY = datetime.date.today().isoformat()
SKIP = {".git", ".github", "store", "content", "tools", "admin", "search", "shared", "designs", "brand", "source", "assets", "node_modules", "about", "free-practice-test", "electrical-calculators"}
YEAR = re.compile(r"\b(19|20)\d\d\b")

def text(h): return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", h))).strip()
def esc(s): return H.escape(s, quote=True)
def url_of(rel): return SITE + (rel.strip("/") + "/" if rel.strip("/") not in ("", ".") else "")

# ---------- reading pages ----------
def all_pages():
    out = {}
    for d, dirs, files in os.walk(ROOT):
        rel = os.path.relpath(d, ROOT)
        dirs[:] = [x for x in dirs if not (rel == "." and x in SKIP) and not x.startswith(".")]
        if "index.html" in files:
            out["" if rel == "." else rel.replace(os.sep, "/")] = os.path.join(d, "index.html")
    return out

def lds(s):
    res = []
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
        try: res.append((m, json.loads(m.group(1))))
        except Exception: pass
    return res

def types_of(obj, acc=None):
    acc = set() if acc is None else acc
    if isinstance(obj, dict):
        t = obj.get("@type"); acc.update(t if isinstance(t, list) else [t] if t else [])
        for v in obj.values(): types_of(v, acc)
    elif isinstance(obj, list):
        for v in obj: types_of(v, acc)
    return acc

def is_product(s): return any("Product" in types_of(o) for _, o in lds(s))
def h1_text(s):
    m = re.search(r"<h1\b([^>]*)>(.*?)</h1>", s, re.S)
    if not m: return ""
    lab = re.search(r'aria-label="([^"]+)"', m.group(1))
    return H.unescape(lab.group(1)) if lab else text(m.group(2))
def noindex(s): return bool(re.search(r'<meta name="robots" content="[^"]*noindex', s))

# ---------- block removal ----------
BLOCK = r"div|section|article|aside|ul|ol|table|details|figure|form|nav|header|footer|main"
TAG = re.compile(r"<(/?)(%s)\b[^>]*>|<h2\b" % BLOCK, re.I)

def section_span(s, h2_start):
    """(start, end, prefix_tags) of the block that belongs to the h2 starting at h2_start."""
    # case 1: the h2 opens its own <section>, maybe inside wrapper divs
    before = s[:h2_start]
    m = re.search(r"<section\b[^>]*>((?:\s|<div\b[^>]*>)*)$", before)
    if m:
        start = m.start(); depth = 0
        for t in re.finditer(r"<(/?)section\b[^>]*>", s[start:]):
            depth += -1 if t.group(1) else 1
            if depth == 0:
                end = start + t.end()
                inner = s[start:end]
                if len(re.findall(r"<h2\b", inner)) == 1:
                    return start, end, s[start:h2_start]
                break
    # case 2: flat run of siblings until the next h2 or the end of the parent block
    depth, pos = 0, s.find(">", h2_start) + 1
    for t in TAG.finditer(s, pos):
        if t.group(0).lower().startswith("<h2"):
            if depth == 0: return h2_start, t.start(), ""
            continue
        depth += -1 if t.group(1) else 1
        if depth < 0: return h2_start, t.start(), ""
    return h2_start, len(s), ""

def close_tags(prefix):
    return "".join("</%s>" % t for t in reversed(re.findall(r"<(section|div)\b", prefix)))

def strip_sections(s, patterns, pointer_html=None):
    """Remove h2 sections whose heading text matches any pattern. Returns (html, n_removed)."""
    if not patterns: return s, 0
    rx = [re.compile(p, re.I) for p in patterns]
    main = re.search(r"<main\b.*?</main>", s, re.S)
    lo, hi = (main.start(), main.end()) if main else (0, len(s))
    removed, first_at, first_prefix = 0, None, ""
    while True:
        hit = None
        for m in re.finditer(r"<h2\b[^>]*>(.*?)</h2>", s[lo:hi], re.S):
            if any(r.search(text(m.group(1))) for r in rx) and 'id="exam-facts"' not in m.group(0):
                hit = lo + m.start(); break
        if hit is None: break
        a, b, prefix = section_span(s, hit)
        if first_at is None: first_at, first_prefix = a, prefix
        elif a < first_at: first_at, first_prefix = a, prefix
        s = s[:a] + s[b:]; hi -= (b - a); removed += 1
    if removed and pointer_html and 'id="exam-facts"' not in s:
        block = first_prefix + pointer_html + close_tags(first_prefix)
        s = s[:first_at] + block + s[first_at:]
    return s, removed

def demote_question_runs(s):
    """A run of 3+ short question H2s (under 40 words each) reads as an FAQ: group it under one H2 and make the questions H3."""
    ms = list(re.finditer(r"<h2\b([^>]*)>(.*?)</h2>", s, re.S))
    runs, cur = [], []
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else s.find("</main>", m.end())
        seg = s[m.end():end if end > 0 else len(s)]
        if text(m.group(2)).endswith("?") and len(text(seg).split()) < 40 and "<section" not in seg and "</section>" not in seg and "</div>" not in seg:
            cur.append(m)
        else:
            if len(cur) >= 3: runs.append(cur)
            cur = []
    if len(cur) >= 3: runs.append(cur)
    for run in reversed(runs):
        for m in reversed(run):
            s = s[:m.start()] + "<h3%s>%s</h3>" % (m.group(1), m.group(2)) + s[m.end():]
        s = s[:run[0].start()] + '<h2 id="package-faq">Questions about this package</h2>' + s[run[0].start():]
    return s

def strip_faq(s, patterns, hub=None):
    """FAQ questions that only repeat the license facts. With "faq_mode": "rewrite" the question stays and its answer
    becomes a short pointer to the license page (keeps the FAQ count); otherwise the question is removed."""
    if not patterns: return s, 0
    rx = [re.compile(p, re.I) for p in patterns]
    rewrite = CFG.get("faq_mode") == "rewrite" and hub
    names, n = {}, 0
    def ans(q):
        prod = h1_text(s)
        return ("%s is built for the %s exam. Who issues the license, the exam format, the passing score and the steps to apply are on the %s page; confirm them in your candidate bulletin before you order."
                % (prod, hub[1], hub[1]))
    def kill(m):
        nonlocal n
        q = text(m.group(2))
        if not any(r.search(q) for r in rx): return m.group(0)
        n += 1
        if not rewrite: names[q] = None; return ""
        a = ans(q); names[q] = a
        return m.group(1) + '<p>%s</p>' % esc(a).replace(esc(hub[1]) + " page", '<a href="%s">%s</a> page' % (hub[0], esc(hub[1])), 1) + "</details>"
    s = re.sub(r"(<details\b[^>]*>\s*<summary\b[^>]*>(.*?)</summary>).*?</details>", kill, s, flags=re.S)
    if names:
        for m, obj in reversed(lds(s)):
            if isinstance(obj, dict) and obj.get("@type") == "FAQPage":
                me = []
                for q in obj.get("mainEntity", []):
                    nm = re.sub(r"\s+", " ", q.get("name", "")).strip()
                    hit = nm in names or any(r.search(nm) for r in rx)
                    if not hit: me.append(q)
                    elif rewrite: q["acceptedAnswer"] = {"@type": "Answer", "text": names.get(nm) or ans(nm)}; me.append(q)
                obj["mainEntity"] = me
                rep = ('<script type="application/ld+json">%s</script>' % json.dumps(obj, ensure_ascii=False)) if me else ""
                s = s[:m.start()] + rep + s[m.end():]
    return s, n

def strip_md(md, patterns):
    if not patterns: return md
    rx = [re.compile(p, re.I) for p in patterns]
    parts = re.split(r"(?m)^(## .*)$", md)
    out = [parts[0]]
    for i in range(1, len(parts), 2):
        if any(r.search(parts[i][3:].strip()) for r in rx): continue
        out += [parts[i], parts[i + 1] if i + 1 < len(parts) else ""]
    return "".join(out)

# ---------- page shell (header and footer of the home page) ----------
def shell(rel_path, title, desc, main_html, ld_objs, extra_head=""):
    home = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    head, rest = home.split("</head>", 1)
    url = url_of(rel_path)
    head = re.sub(r"<title>.*?</title>", "<title>%s</title>" % esc(title), head, count=1, flags=re.S)
    head = re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m.group(1) + esc(desc), head, count=1)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*', lambda m: m.group(1) + url, head, count=1)
    head = re.sub(r'(<meta property="og:url" content=")[^"]*', lambda m: m.group(1) + url, head, count=1)
    head = re.sub(r'(<meta (?:property|name)="(?:og|twitter):title" content=")[^"]*', lambda m: m.group(1) + esc(title), head)
    head = re.sub(r'(<meta (?:property|name)="(?:og|twitter):description" content=")[^"]*', lambda m: m.group(1) + esc(desc), head)
    head = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", head, flags=re.S)
    head = re.sub(r'<link rel="alternate" type="text/markdown"[^>]*>\s*', "", head)
    head += "".join('<script type="application/ld+json">%s</script>\n' % json.dumps(o, ensure_ascii=False) for o in ld_objs) + extra_head
    body = rest
    m = re.search(r"<main\b[^>]*>.*?</main>", body, re.S)
    if m: body = body[:m.start()] + main_html + body[m.end():]
    body = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", body, flags=re.S)
    body = re.sub(r'<script>window\.ROUTE=.*?</script>', '<script>window.ROUTE={"depth":1};</script>', body)
    for pat in CFG.get("shell_drop_scripts", ["catalog.js", "store.js", "home.js", "app.js"]):  # home-page app scripts expect home-page elements
        body = re.sub(r'<script\b[^>]*src="[^"]*%s[^"]*"[^>]*>\s*</script>\s*' % re.escape(pat), "", body)
    out = head + "</head>" + body
    if not re.search(r'<link rel="canonical"', out):
        out = out.replace("</title>", '</title>\n<link rel="canonical" href="%s">' % url, 1)
    d = os.path.join(ROOT, rel_path); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(out)
    return url

def crumbs(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}

def org_ref():
    return {"@type": "Organization", "name": BRAND, "url": SITE, "parentOrganization": {"@type": "Organization", "name": OWNER, "url": OWNER_URL}}

def faq_html(pairs, hid="faq"):
    st = CFG.get("faq_style", "details")
    head = '<h2 id="%s">Frequently asked questions</h2>' % hid
    if st == "dl":
        return head + '<div class="faq"><dl>' + "".join("<dt>%s</dt><dd>%s</dd>" % (esc(q), a) for q, a in pairs) + "</dl></div>"
    cls = "qa" if st == "details.qa" else "faq-item"
    return head + "".join('<details class="%s"><summary>%s</summary><p>%s</p></details>' % (cls, esc(q), a) for q, a in pairs)

def sources_html(items):
    return '<h2 id="sources">Sources</h2><ul class="sources">%s</ul><p class="upd">Last updated <time datetime="%s">%s</time></p>' % (
        "".join('<li><a href="%s" rel="noopener">%s</a></li>' % (u, esc(l)) for l, u in items), TODAY, datetime.date.today().strftime("%B %-d, %Y"))

def takeaways_html(items):
    return '<aside class="takeaways" aria-labelledby="key-takeaways"><h2 id="key-takeaways">Key takeaways</h2><ul>%s</ul></aside>' % "".join("<li>%s</li>" % esc(i) for i in items)

def faq_ld(pairs):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": text(a)}} for q, a in pairs]}

STYLE = """<style id="integrity-css">.ix{max-width:860px;margin:0 auto;padding:1.5rem 1.1rem 3rem;line-height:1.6}.ix h1{line-height:1.15;margin:.4rem 0 1rem;font-size:clamp(1.9rem,4vw,2.6rem)}.ix h2{margin:2rem 0 .6rem;font-size:clamp(1.3rem,2.6vw,1.7rem);line-height:1.2}.ix p,.ix li,.ix td{opacity:1}.ix .lead{font-size:1.1rem}.ix .crumbs{font-size:.9rem;opacity:.85}.ix .crumbs a{color:inherit;text-decoration:underline}.ix table{border-collapse:collapse;width:100%;margin:.6rem 0}.ix th,.ix td{border:1px solid #ccc;padding:.45rem .6rem;text-align:left;vertical-align:top}.ix details{border:1px solid #ddd;border-radius:8px;padding:.6rem .8rem;margin:.5rem 0}.ix summary{font-weight:700;cursor:pointer}
.qz fieldset{border:1px solid #ccc;border-radius:10px;padding:.8rem 1rem;margin:0 0 1rem}.qz legend{font-weight:700;padding:0;float:left;width:100%;margin:0 0 .5rem}.qz legend+label{clear:both}.qz label{display:block;padding:.3rem .2rem;cursor:pointer}.qz .qz-exp{margin:.5rem 0 0;padding:.6rem .8rem;border-radius:8px;background:#f4f6f8;color:#111;opacity:1}.qz .ok{background:#e7f6ec}.qz .no{background:#fdecec}.qz-bar{position:sticky;bottom:0;background:#fff;border-top:1px solid #ddd;padding:.8rem 0;display:flex;gap:1rem;align-items:center;flex-wrap:wrap}.qz button,.calc button{font:inherit;font-weight:700;padding:.6rem 1.1rem;border-radius:8px;border:0;background:#111;color:#fff;cursor:pointer}
.calc{border:1px solid #ccc;border-radius:12px;padding:1rem 1.1rem;margin:1rem 0}.calc .row{display:flex;flex-wrap:wrap;gap:.8rem;margin:.5rem 0}.calc label{display:flex;flex-direction:column;font-size:.9rem;min-width:140px}.calc input,.calc select{font:inherit;padding:.4rem;border:1px solid #bbb;border-radius:6px}.calc output{display:block;font-weight:700;font-size:1.1rem;margin-top:.6rem}
</style>
"""
OWNER_CSS = '<style id="integrity-owner-css">.owner-note{font-size:.85rem;opacity:.85;margin:.6rem auto;max-width:900px;text-align:center;padding:0 1rem}.owner-note a{color:inherit;text-decoration:underline}.guide-facts table{width:100%;max-width:960px;margin:.8rem auto;border-collapse:collapse}.guide-facts caption{text-align:left;font-weight:700;padding:.3rem 0}.guide-facts th,.guide-facts td{text-align:left;vertical-align:top;padding:.5rem .7rem;border-bottom:1px solid #ddd}.guide-facts th{width:28%}</style>\n'

# ---------- 1-3: trimming and consolidation ----------
def pointer_html(hub_url, hub_name):
    return ('<h2 id="exam-facts">Where do I find the exam and license facts?</h2>'
            '<p>The %s page keeps the exam and license facts for this package in one place: who issues the license, the exam format and passing score, and the steps to apply. Read them on the <a href="%s">%s</a> page, then confirm the details in your candidate bulletin before you order.</p>'
            % (esc(hub_name), hub_url, esc(hub_name)))

def find_hub(rel, pages, up):
    parts = rel.split("/")
    for k in range(up, len(parts) + 1):
        cand = "/".join(parts[:-k])
        if cand in pages and cand != rel and cand != "": return cand
    return ""

def clean_hub_name(name):
    name = re.sub(r"\s*[:|].*$", "", name).strip(" .")
    name = re.sub(r"\s+(exam prep|exam prep packages|study packages|packages)$", "", name, flags=re.I)
    return name or BRAND

def consolidate_key(s):
    t = h1_text(s).lower()
    t = re.sub(r"\(based on the (19|20)\d\d [a-z]+\)", "", t)
    t = YEAR.sub("", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()

def year_of(rel, s):
    ys = [int(y.group(0)) for y in YEAR.finditer(h1_text(s) + " " + rel)]
    return max(ys) if ys else 0

def set_canonical(s, url):
    if re.search(r'<link rel="canonical"', s):
        s = re.sub(r'(<link rel="canonical" href=")[^"]*', lambda m: m.group(1) + url, s, count=1)
    else:
        s = s.replace("</title>", '</title>\n<link rel="canonical" href="%s">' % url, 1)
    return re.sub(r'(<meta property="og:url" content=")[^"]*', lambda m: m.group(1) + url, s, count=1)

def borrow_facts(pages):
    """Copy a facts section (e.g. the license guide's "at a glance" table) onto pages that only list packages,
    so each listing carries facts true of its own state and license and links to the guide that explains them."""
    n = 0
    for rule in CFG.get("borrow_rules", []):
        rx, hx, bx = re.compile(rule["path"]), re.compile(rule["heading"], re.I), re.compile(rule["insert_before"], re.I)
        for rel, p in pages.items():
            if not rx.search(rel): continue
            s = open(p, encoding="utf-8").read()
            if 'data-integrity="facts"' in s: continue
            hub = find_hub(rel, pages, rule.get("from_up", 1))
            if not hub: continue
            hs = open(pages[hub], encoding="utf-8").read()
            m = next((m for m in re.finditer(r"<h2\b[^>]*>(.*?)</h2>", hs, re.S) if hx.search(text(m.group(1)))), None)
            if not m: continue
            a, b, _ = section_span(hs, m.start())
            block = hs[a:b]
            inner = block[block.find("</h2>") + 5:] if block.startswith("<h2") else re.sub(r"^.*?</h2>", "", block, count=1, flags=re.S)
            tbl = re.search(r"<table\b.*?</table>", inner, re.S)
            if not tbl: continue
            title = text(m.group(1))
            body = ('<section class="guide-facts" data-integrity="facts" aria-labelledby="license-facts"><div class="wrap"><h2 id="license-facts">%s</h2>'
                    '<p>Each row below comes from the <a href="/%s/">%s</a>, which explains it in full and links to the board. Confirm each one in your candidate bulletin before you order.</p>%s</div></section>'
                    % (esc(title), hub, esc(clean_hub_name(h1_text(hs)) + " guide"), tbl.group(0)))
            tm = next((m for m in re.finditer(r"<h2\b[^>]*>(.*?)</h2>", s, re.S) if bx.search(text(m.group(1)))), None)
            if not tm: continue
            at, _, _ = section_span(s, tm.start())
            s = s[:at] + body + s[at:]
            open(p, "w", encoding="utf-8").write(s); n += 1
    return n

def trim_and_consolidate(pages):
    prod_rx, faq_rx, hub_up = CFG.get("strip_product_sections", []), CFG.get("strip_product_faq", []), CFG.get("hub_up", 1)
    rules = [(re.compile(r["path"]), r["strip"]) for r in CFG.get("page_rules", [])]
    stats = {"trimmed": 0, "sections": 0, "faq": 0, "canonicalized": 0, "rule_pages": 0}
    src = {rel: open(p, encoding="utf-8").read() for rel, p in pages.items()}
    products = [rel for rel, s in src.items() if not noindex(s) and is_product(s)]
    # consolidation groups
    groups = {}
    for rel in products:
        parent = rel.rsplit("/", 1)[0] if "/" in rel else ""
        groups.setdefault((parent, consolidate_key(src[rel])), []).append(rel)
    canon = {}
    for (parent, key), rels in groups.items():
        if len(rels) < 2 or not key: continue
        rels.sort(key=lambda r: (-year_of(r, src[r]), len(r), r))
        win = rels[0]
        for r in rels[1:]:
            # a code book's edition is the product itself, so only NEC-cycle study packages are merged across years;
            # listings with the same title and the same year are always merged
            if year_of(r, src[r]) != year_of(win, src[win]) and (not re.search(r"\bnec\b|electric", key) or re.search(r"code-book|reference", parent)): continue
            canon[r] = win
    for rel, s in src.items():
        orig = s
        if rel in products:
            hub = find_hub(rel, src, hub_up)
            hub_name = clean_hub_name(h1_text(src[hub])) if hub else ""
            ptr = pointer_html("/" + hub + "/", hub_name) if hub else None
            s, n = strip_sections(s, prod_rx, ptr)
            s, f = strip_faq(s, faq_rx, ("/" + hub + "/", hub_name) if hub else None)
            if n and 'id="package-faq"' not in s: s = demote_question_runs(s)
            if n or f: stats["trimmed"] += 1; stats["sections"] += n; stats["faq"] += f
            md = os.path.join(os.path.dirname(pages[rel]), "index.md")
            if n and os.path.exists(md):
                mt = open(md, encoding="utf-8").read(); mt2 = strip_md(mt, prod_rx)
                if mt2 != mt: open(md, "w", encoding="utf-8").write(mt2)
            if rel in canon:
                win = canon[rel]; wurl = url_of(win)
                s = set_canonical(s, wurl)
                if 'class="edition-note"' not in s:
                    yw, yl = year_of(win, src[win]), year_of(rel, s)
                    note = (('<p class="edition-note">You are looking at the %d edition of this package. The current %d edition is on <a href="/%s/">its own page</a>; check your candidate bulletin for the edition your exam uses before you order.</p>' % (yl, yw, win))
                            if yl and yw and yl != yw else
                            '<p class="edition-note">The same package is also listed on <a href="/%s/">this page</a>, which is the main listing.</p>' % win)
                    s = re.sub(r"(</h1>)", r"\1" + note, s, count=1)
                stats["canonicalized"] += 1
        for rx, heads in rules:
            if rx.search(rel or "/"):
                s, n = strip_sections(s, heads, None)
                if n: stats["rule_pages"] += 1
        if s != orig: open(pages[rel], "w", encoding="utf-8").write(s)
    return stats, {url_of(r) for r in canon}

# ---------- 4: ownership ----------
def owner_line(rel_depth=0):
    extra = ""
    if CFG.get("quiz"): extra += ' · <a href="/free-practice-test/">Free practice test</a>'
    if CFG.get("calculators"): extra += ' · <a href="/electrical-calculators/">Electrical calculators</a>'
    return ('<p class="owner-note" data-integrity="owner">%s is a %s website. %s publishes the study guides, processes every order and answers support calls at %s. '
            '<a href="/about/">About us</a>%s</p>' % (esc(BRAND), esc(OWNER), '<a href="%s">%s</a>' % (OWNER_URL, esc(OWNER)), esc(CFG.get("phone", "(877) 775-9400")), extra))

def add_owner_note(pages):
    n = 0
    for rel, p in pages.items():
        s = open(p, encoding="utf-8").read()
        if 'data-integrity="owner"' in s or "</footer>" not in s: continue
        i = s.rfind("</footer>")
        s = s[:i] + owner_line() + s[i:]
        if 'id="integrity-owner-css"' not in s: s = s.replace("</head>", OWNER_CSS + "</head>", 1)
        open(p, "w", encoding="utf-8").write(s); n += 1
    return n

def about_page():
    trade = CFG.get("tradeLabel", "licensing exam")
    scope = CFG.get("scope", "")
    pairs = [
        ("Who owns %s?" % BRAND, "%s is owned and run by %s, which publishes study guides, tabs, flash cards and online courses for licensing exams across the United States." % (esc(BRAND), esc(OWNER))),
        ("Is %s part of a state licensing board or testing company?" % BRAND, "No. %s is not affiliated with any licensing board or with PSI, Pearson VUE, Prometric, ICC or NASCLA. Boards approve applications and testing companies run the exams." % esc(BRAND)),
        ("Who ships the orders?", "%s does, through its secure checkout. Books ship from its warehouse; online courses arrive by email." % esc(OWNER)),
        ("Are the practice questions real exam questions?", "No. Testing companies keep exam questions confidential. All practice questions here are original, written to the same subjects."),
        ("Does buying a package make me eligible to test?", "No. Eligibility and approval to test come from the licensing board. A package prepares you for the exam itself."),
        ("How do I report a wrong fact?", "Email %s or call %s with the page address. Corrections are checked against the board or the candidate bulletin, and the page shows its new date." % (esc(CFG.get("email", "sales@1examprep.com")), esc(CFG.get("phone", "(877) 775-9400")))),
    ]
    main = """<main id="main" class="ix"><p class="crumbs"><a href="/">Home</a> / About</p>
<h1 id="h1">About %(brand)s</h1>
<p class="lead">%(brand)s is a %(owner)s website for people preparing for %(trade)s. %(owner)s publishes the study guides sold here, runs the checkout and ships the books, and the same team answers the phone. No state board or testing company runs the site.</p>
%(tk)s
<h2 id="what-we-do">What does %(brand)s do?</h2>
<p>%(scope)s The site lists the %(owner)s packages for each license, explains what is in each one and how it fits the exam, and sends you to the %(owner)s checkout when you are ready to buy. Prices on the site are checked against the %(owner)s store every time the pages are rebuilt.</p>
<h2 id="how-content-is-made">How are the license and exam facts checked?</h2>
<p>License facts come from the licensing board's own pages and the candidate information bulletins published by the testing companies. Each license page links to those sources so you can check them yourself, and shows the date it was last updated. To see which licenses your state requires for your trade, the U.S. Department of Labor's <a href="https://www.careeronestop.org/Toolkit/Training/find-licenses.aspx" rel="noopener">CareerOneStop license finder</a> lists every state's licensing agencies. Where a board does not publish a figure, the page says so and points you to the bulletin instead of guessing. Boards change fees, code editions and exam formats, so always confirm the details with your board before you apply.</p>
<h2 id="free-tools">What can I use for free?</h2>
<p>The license guides, the frequently asked questions and the %(tools)s are free to use without buying anything. The practice questions on the free test are original questions written for study; real exam questions are confidential and are never published by the testing companies.</p>
<h2 id="contact">How do I contact %(brand)s?</h2>
<p>Call %(phone)s or email <a href="mailto:%(email)s">%(email)s</a>. The same team handles questions before you buy, order tracking and help choosing the right books for your exam. The company website is <a href="%(owner_url)s">%(owner_url_short)s</a>.</p>
%(links)s
%(faq)s
%(src)s
</main>""" % {"src": sources_html([("CareerOneStop license finder, U.S. Department of Labor", "https://www.careeronestop.org/Toolkit/Training/find-licenses.aspx"), (OWNER + " company website", OWNER_URL)]), "tk": takeaways_html(["%s is owned and run by %s." % (BRAND, OWNER), "Orders go through the %s checkout and ship from its warehouse." % OWNER, "License facts come from board pages and candidate bulletins, with links and dates.", "The site is not affiliated with any licensing board or testing company."]), "links": links_html(), "brand": esc(BRAND), "owner": esc(OWNER), "trade": esc(trade), "phone": esc(CFG.get("phone", "(877) 775-9400")), "email": esc(CFG.get("email", "sales@1examprep.com")),
              "scope": esc(scope), "owner_url": OWNER_URL, "owner_url_short": re.sub(r"^https?://", "", OWNER_URL),
              "tools": "free practice test" + (" and the electrical calculators" if CFG.get("calculators") else "") if CFG.get("quiz") else "license guides", "faq": faq_html(pairs)}
    url = url_of("about")
    ld = [{"@context": "https://schema.org", "@type": "AboutPage", "@id": url, "url": url, "name": "About " + BRAND, "dateModified": TODAY, "inLanguage": "en-US",
           "isPartOf": {"@type": "WebSite", "url": SITE, "name": BRAND}, "about": org_ref(), "mainEntity": dict(org_ref(), **{"@context": "https://schema.org", "telephone": CFG.get("phoneTel", "+18777759400"), "email": CFG.get("email", "sales@1examprep.com")})},
          crumbs([("Home", SITE), ("About", url)]), faq_ld(pairs)]
    title = ("About %s" % BRAND) if len("About " + BRAND) >= 30 else "About %s | %s" % (BRAND, OWNER)
    return shell("about", title[:60], ("Who runs %s, how the license facts are checked, who ships the orders and how to reach the team. A %s website." % (BRAND, OWNER))[:158], main, ld, STYLE)

AUTO_LINKS = [("how-to-get-licensed", "How to get licensed, step by step"), ("licenses", "Every license the site covers"), ("faq", "Frequently asked questions"),
              ("code-books", "Code books and references"), ("reviews", "Customer reviews"), ("blog", "Study tips and exam guides on the blog")]

def links_html():
    ls = CFG.get("key_links") or [("All exam prep packages by license", "/")] + [(l, "/%s/" % d) for d, l in AUTO_LINKS if os.path.exists(os.path.join(ROOT, d, "index.html"))]
    if not ls: return ""
    return '<h2 id="where-next">Where should I go next on %s?</h2><p>Start with the guides below for the licenses, exams and packages in more depth:</p><ul>%s</ul>' % (esc(BRAND), "".join('<li><a href="%s">%s</a></li>' % (u, esc(l)) for l, u in ls))

# ---------- 5: practice test ----------
QUIZ_JS = """<script>document.addEventListener('DOMContentLoaded',function(){var f=document.getElementById('qz');if(!f)return;f.addEventListener('submit',function(e){e.preventDefault();var sets=f.querySelectorAll('fieldset'),ok=0,ans=0;sets.forEach(function(fs){var pick=fs.querySelector('input:checked'),exp=fs.querySelector('.qz-exp');exp.hidden=false;exp.classList.remove('ok','no');if(!pick){exp.classList.add('no');return;}ans++;if(pick.value===fs.dataset.a){ok++;exp.classList.add('ok');}else exp.classList.add('no');});var o=document.getElementById('qzScore');o.textContent='You got '+ok+' of '+sets.length+' right'+(ans<sets.length?' ('+(sets.length-ans)+' left blank)':'')+'. '+(ok/sets.length>=0.7?'That is a passing pace on most licensing exams.':'Most licensing exams need 70% to pass, so review the explanations below.');o.focus();if(window.gtag)gtag('event','practice_test_submit',{score:ok});});document.getElementById('qzReset').addEventListener('click',function(){f.reset();f.querySelectorAll('.qz-exp').forEach(function(x){x.hidden=true;});document.getElementById('qzScore').textContent='';});});</script>"""

def quiz_page():
    q = json.load(open(os.path.join(HERE, "quiz", CFG["quiz"] + ".json"), encoding="utf-8"))
    qs = q["questions"]
    fs, order = [], []
    for it in qs:
        if it["topic"] not in order: order.append(it["topic"])
    qs = [it for t in order for it in qs if it["topic"] == t]
    last = None
    for i, it in enumerate(qs):
        if it["topic"] != last:
            fs.append('<h2 id="q-%s">%s questions</h2>' % (re.sub(r"[^a-z0-9]+", "-", it["topic"].lower()).strip("-"), esc(it["topic"])))
            last = it["topic"]
        opts = "".join('<label><input type="radio" name="q%d" value="%s"> %s</label>' % (i, "abcd"[j], esc(o)) for j, o in enumerate(it["options"]))
        fs.append('<fieldset data-a="%s"><legend>%d. %s</legend>%s<p class="qz-exp" hidden><b>Answer: %s.</b> %s</p></fieldset>'
                  % ("abcd"[it["answer"]], i + 1, esc(it["q"]), opts, esc(it["options"][it["answer"]]), esc(it["why"])))
    topics = sorted({it["topic"] for it in qs})
    rows = "".join("<tr><td>%s</td><td>%d</td></tr>" % (esc(t), sum(1 for it in qs if it["topic"] == t)) for t in topics)
    pairs = [(a, b) for a, b in q.get("faq", [])]
    main = """<main id="main" class="ix"><p class="crumbs"><a href="/">Home</a> / Free practice test</p>
<h1 id="h1">%(title)s</h1>
<p class="lead">%(lead)s</p>
%(tk)s
<h2 id="how-it-works">How does the free practice test work?</h2>
<p>Answer all %(n)d questions, then press Check my answers. You get a score and an explanation for every question, including the code section or rule to look up. Nothing is saved and you do not need an account. The questions are original practice questions written for study, not real exam questions, which the testing companies keep confidential.</p>
<table><thead><tr><th>Topic</th><th>Questions</th></tr></thead><tbody>%(rows)s</tbody></table>
<form id="qz" class="qz" aria-label="%(qhead)s">%(fs)s<div class="qz-bar"><button type="submit">Check my answers</button><button type="button" id="qzReset">Start over</button><p id="qzScore" tabindex="-1" aria-live="polite"></p></div></form>
<h2 id="what-next">What should I study after the practice test?</h2>
<p>%(next)s Questions you missed point to the subjects worth a second look. The full practice exams in the <a href="/">%(brand)s packages</a> follow the same subjects at exam length and time limit, so you can practice pacing as well as knowledge. Read <a href="/about/">how the site's facts are checked</a> before relying on any figure, and confirm exam rules in your candidate bulletin. The rules behind these questions come from %(cite)s.</p>
%(links)s
%(faq)s
%(src)s
</main>""" % {"src": sources_html(q.get("cite", [])) if q.get("cite") else "", "title": esc(q["title"]), "lead": esc(q["lead"]), "n": len(qs), "rows": rows, "qhead": esc(q.get("questions_heading", "Practice questions")), "fs": "".join(fs),
                    "next": esc(q["next"]), "brand": esc(BRAND), "cite": " and ".join('<a href="%s" rel="noopener">%s</a>' % (u, esc(l)) for l, u in q.get("cite", [])) or "the code books named in your candidate bulletin", "links": links_html(), "faq": faq_html(pairs) if pairs else "", "tk": takeaways_html(q["takeaways"])}
    url = url_of("free-practice-test")
    quiz_ld = {"@context": "https://schema.org", "@type": "Quiz", "@id": url + "#quiz", "name": q["title"], "about": {"@type": "Thing", "name": q["about"]}, "educationalLevel": "Professional licensing exam",
               "inLanguage": "en-US", "provider": org_ref(), "isAccessibleForFree": True, "dateModified": TODAY,
               "hasPart": [{"@type": "Question", "eduQuestionType": "Multiple choice", "text": it["q"], "learningResourceType": "Practice problem",
                            "suggestedAnswer": [{"@type": "Answer", "position": j, "text": o} for j, o in enumerate(it["options"]) if j != it["answer"]],
                            "acceptedAnswer": {"@type": "Answer", "position": it["answer"], "text": it["options"][it["answer"]], "answerExplanation": {"@type": "Comment", "text": it["why"]}}} for it in qs]}
    page_ld = {"@context": "https://schema.org", "@type": "WebPage", "@id": url, "url": url, "name": q["title"], "dateModified": TODAY, "isPartOf": {"@type": "WebSite", "url": SITE, "name": BRAND}, "publisher": org_ref()}
    lds_ = [page_ld, quiz_ld, crumbs([("Home", SITE), ("Free practice test", url)])] + ([faq_ld(pairs)] if pairs else [])
    return shell("free-practice-test", q["seo_title"][:60], q["description"][:158], main, lds_, STYLE + QUIZ_JS)

# ---------- 6: electrical calculators ----------
def calculators_page():
    src = open(os.path.join(HERE, "calculators.html"), encoding="utf-8").read()
    meta = json.loads(re.search(r"<!--meta(.*?)-->", src, re.S).group(1))
    main = re.search(r"<main\b.*?</main>", src, re.S).group(0)
    js = re.search(r"<script>.*?</script>", src[src.find("</main>"):], re.S).group(0).replace("<script>(function(){", "<script>document.addEventListener('DOMContentLoaded',function(){", 1).replace("})();</script>", "});</script>")
    url = url_of("electrical-calculators")
    pairs = meta["faq"]
    lds_ = [{"@context": "https://schema.org", "@type": "WebApplication", "name": meta["title"], "url": url, "applicationCategory": "EducationalApplication", "operatingSystem": "Any",
             "isAccessibleForFree": True, "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "publisher": org_ref(), "dateModified": TODAY},
            crumbs([("Home", SITE), ("Electrical calculators", url)]), faq_ld(pairs)]
    main = main.replace("<!--faq-->", faq_html(pairs) + sources_html([("NFPA 70, National Electrical Code", "https://www.nfpa.org/codes-and-standards/nfpa-70-standard-development/70")]))
    main = main.replace("<!--takeaways-->", takeaways_html(meta["takeaways"]))
    return shell("electrical-calculators", meta["seo_title"][:60], meta["description"][:158], main, lds_, STYLE + js)

# ---------- sitemap ----------
def fix_sitemaps(drop, add):
    for fn in os.listdir(ROOT):
        if not (fn.startswith("sitemap") and fn.endswith(".xml")): continue
        p = os.path.join(ROOT, fn); s = open(p, encoding="utf-8").read()
        if "<urlset" not in s: continue
        o = s
        s = re.sub(r"\s*<url>\s*<loc>([^<]+)</loc>.*?</url>", lambda m: "" if H.unescape(m.group(1)) in drop else m.group(0), s, flags=re.S)
        if fn == "sitemap.xml" or len([f for f in os.listdir(ROOT) if f.startswith("sitemap")]) == 1:
            for u in add:
                if "<loc>%s</loc>" % u not in s:
                    s = s.replace("</urlset>", "  <url><loc>%s</loc><lastmod>%s</lastmod><changefreq>monthly</changefreq><priority>0.5</priority></url>\n</urlset>" % (u, TODAY))
        if s != o: open(p, "w", encoding="utf-8").write(s)

def main():
    pages = all_pages()
    stats, dropped = trim_and_consolidate(pages)
    stats["borrowed"] = borrow_facts(pages)
    added = [about_page()]
    if CFG.get("quiz"): added.append(quiz_page())
    if CFG.get("calculators"): added.append(calculators_page())
    pages = all_pages()
    for extra in ("about", "free-practice-test", "electrical-calculators"):
        p = os.path.join(ROOT, extra, "index.html")
        if os.path.exists(p): pages[extra] = p
    owners = add_owner_note(pages)
    fix_sitemaps(dropped, added)
    llms = os.path.join(ROOT, "llms.txt")
    if os.path.exists(llms):
        s = open(llms, encoding="utf-8").read()
        if "/about/" not in s:
            s = s.rstrip() + "\n\n## About and free tools\n- [About %s](%s): run by %s\n" % (BRAND, url_of("about"), OWNER)
            if CFG.get("quiz"): s += "- [Free practice test](%s)\n" % url_of("free-practice-test")
            if CFG.get("calculators"): s += "- [Electrical calculators](%s)\n" % url_of("electrical-calculators")
            open(llms, "w", encoding="utf-8").write(s)
    print("Integrity pass: %d package pages trimmed (%d sections, %d FAQ items), %d pages canonicalized to a current listing, %d boilerplate rule pages, %d listings given license facts, owner line on %d pages, added %s"
          % (stats["trimmed"], stats["sections"], stats["faq"], stats["canonicalized"], stats["rule_pages"], stats["borrowed"], owners, ", ".join(a.replace(SITE, "/") for a in added)))

if __name__ == "__main__":
    main()
