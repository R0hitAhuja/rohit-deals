"""Temporary, read-only: how the Amazon Now web app searches. Sends nothing; never prints the store or the address."""
import re, json
import httpx, amazon
s = amazon.AmazonNow()
s.find_store()
def safe(t): return re.sub(r"\d{6}(?!\d*031)\d*", "#", str(t).replace(s.brand_id, "<store>")).replace("\n", " ")
html = s._get(amazon.ORIGIN + "/tez/browse/home", follow_redirects=True).text
print("COLLECTION", sorted({safe(x) for x in re.findall(r"/tez/browse/explore/collection[^\"\\ <]{0,160}", html)})[:15])
js = [u for u in re.findall(r'(?:src|href)="([^"]+\.js[^"]*)"', html)]
for u in js:
    u = u if u.startswith("http") else "https:" + u if u.startswith("//") else amazon.ORIGIN + u
    try: t = httpx.get(u, timeout=20).text
    except Exception: continue
    for word in (r"\.SEARCH_PAGE\b(?!_)", r"\.SEARCH_BY_KEYWORD", r"\.DEALS\w*", r"\.COLLECTION\w*", r"\.LIST_SEARCH", r":\"/tez/browse/(?:deals|collection|getOverlay)[^\"]*\""):
        for m in list(re.finditer(word, t))[:3]: print("  CODE", word[:20], safe(t[max(0, m.start()-420):m.end()+420]))
def shape(d, depth=0):
    if isinstance(d, dict): return {k: shape(v, depth+1) if depth < 2 else type(v).__name__ for k, v in list(d.items())[:14]}
    if isinstance(d, list): return [len(d), shape(d[0], depth+1) if d and depth < 3 else ""]
    return type(d).__name__
for path in ("/tez/browse/searchPage", "/tez/browse/searchByKeyword"):
    for key in ("searchKeyword", "keyword", "query"):
        for extra in ({"offset": 0}, {"offset": 1}):
            s._slot()
            r = s._get(amazon.ORIGIN + path, params={"brandId": s.brand_id, key: "gift hamper", **extra})
            try: d = r.json()
            except ValueError: print("TRY", path, key, extra, r.status_code, "not json", len(r.text)); continue
            p = amazon._products(d.get("data") or {}) if isinstance(d.get("data"), dict) else []
            print("TRY", path, key, extra, r.status_code, len(p), [x.get("title", "")[:30] for x in p[:3]], safe(json.dumps(shape(d)))[:600])
s.close()
