"""Temporary, read-only: the collection pages Amazon Now's home links to. Never prints the store or the address."""
import collections, html, json, re, sqlite3, urllib.parse as up
import amazon
s = amazon.AmazonNow(); s.find_store()
db = sqlite3.connect("data/amazon.db"); known = {r[0] for r in db.execute("select id from items")}
nodes = json.loads(db.execute("select v from meta where k='list_counts'").fetchone()[0])
miss = set(json.load(open("amazon/miss_ids.json")))
raw = s._get(amazon.ORIGIN + "/tez/browse/home", follow_redirects=True).text; off = 0
for _ in range(40):
    d = s.get_json("/tez/browse/storefront", {"brandId": s.brand_id, "offset": off}); raw += json.dumps(d); m = d.get("metadata") or {}
    if not m.get("hasMoreWidgets") or not m.get("nextOffset") or m["nextOffset"] <= off: break
    off = m["nextOffset"]
raw = html.unescape(raw.replace("\\\\u0026", "&").replace("\\u0026", "&"))
links = set(re.findall(r"/tez/browse/explore/(collection|category|)/?\?([^\"\\ <>]+)", raw))
ids = collections.defaultdict(set)
for kind, q in links:
    qs = {k: v[0] for k, v in up.parse_qsl(q) for v in [[v]]}
    for k, v in qs.items():
        if k not in ("qcbrand", "brandId"): ids[kind, k].add(v)
for k, v in ids.items(): print("PARAM", k, len(v), [x[:45] for x in sorted(v)][:40] if k[1] not in ("ref", "ref_") else "")
def find(o, out):
    if isinstance(o, dict):
        if o.get("asin") and o.get("title"): out[o["asin"]] = o
        for v in o.values(): find(v, out)
    elif isinstance(o, list):
        for v in o: find(v, out)
    return out
allp = {}
for kind, q in sorted(links):
    if kind != "collection": continue
    qs = {k: v for k, v in up.parse_qsl(q) if k not in ("qcbrand", "ref", "ref_")}
    got, pages = {}, 0
    for path in ("/tez/browse/merch",):
        o = 0
        while o < 12:
            d = s.get_json(path, {**qs, "brandId": s.brand_id, "offset": o}); p = find(d, {}); pages += 1
            if not set(p) - set(got): break
            got.update(p); o += 1
    allp.update(got)
    print("COLL", {k: v[:40] for k, v in qs.items()}, "n", len(got), "pages", pages, "never seen", len(set(got) - known), "in search misses", len(set(got) & miss))
print("COLLTOTAL", len(allp), "never seen", len(set(allp) - known), "of search misses", len(set(allp) & miss), "of", len(miss))
s.close()
