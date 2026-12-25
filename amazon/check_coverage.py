"""Temporary, read-only: how the Amazon Now web app searches. Sends nothing; never prints the store or the address."""
import re, json
import httpx, amazon
s = amazon.AmazonNow()
s.find_store()
def safe(t): return re.sub(r"\d{6,}", "#", str(t).replace(s.brand_id, "<store>"))
r = s._get(amazon.ORIGIN + "/tez/browse/home", follow_redirects=True)
html = r.text
paths = lambda t: set(re.findall(r"/tez/[A-Za-z][A-Za-z/_-]*", t))
print("HOME", len(html), sorted(paths(html)))
js = [u for u in re.findall(r'(?:src|href)="([^"]+\.js[^"]*)"', html)]
print("JS", len(js))
found = {}
for u in js[:40]:
    u = u if u.startswith("http") else "https:" + u if u.startswith("//") else amazon.ORIGIN + u
    try: t = httpx.get(u, timeout=20).text
    except Exception as e: print("  js error", type(e).__name__); continue
    for p in paths(t): found.setdefault(p, 0); found[p] += 1
    for m in list(re.finditer(r"(?:browse|tez|api)/[a-z/-]*search", t, re.I))[:4]: print("  CODE", safe(t[max(0, m.start()-160):m.end()+260]).replace("\n", " "))
print("JSPATHS", sorted(found))
for path in ("/tez/browse/search", "/tez/search", "/tez/browse/searchResults", "/tez/browse/autocomplete"):
    for key in ("query", "keywords", "k", "searchTerm"):
        s._slot()
        r = s._get(amazon.ORIGIN + path, params={"brandId": s.brand_id, key: "gift hamper", "offset": 0})
        try: d = r.json(); n = len(amazon._products(d.get("data") or {})); shape = list((d.get("data") or d).keys())[:8]
        except ValueError: n, shape = len(set(re.findall(r"/dp/|asin", r.text))), "html %d" % len(r.text)
        print("TRY", path, key, r.status_code, n, safe(shape))
s.close()
