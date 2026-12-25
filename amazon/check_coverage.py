"""Temporary, read-only: paging of Amazon Now's search and deal pages. Sends nothing; never prints the store or address."""
import re, json, sqlite3
import amazon
s = amazon.AmazonNow()
s.find_store()
def safe(t): return re.sub(r"(?i)(brandid|storeid|merchantid|qcbrand)\W+[\w-]+", "<id>", str(t).replace(s.brand_id, "<store>"))
db = sqlite3.connect("data/amazon.db")
known = {r[0] for r in db.execute("select id from items")}
def prods(o, out):
    if isinstance(o, dict):
        if o.get("asin") and o.get("title"): out[o["asin"]] = o
        for v in o.values(): prods(v, out)
    elif isinstance(o, list):
        for v in o: prods(v, out)
    return out
def go(tag, path, **kw):
    s._slot()
    r = s._get(amazon.ORIGIN + path, params={"brandId": s.brand_id, **kw})
    try: d = r.json()
    except ValueError: print("GO", tag, r.status_code, "not json"); return {}
    p = prods(d, {})
    dd = d.get("data") or {}
    md = (dd.get("searchResponse") or dd).get("metadata") or {} if isinstance(dd, dict) else {}
    md = {k: (v if isinstance(v, (int, bool, str)) and len(str(v)) < 40 else type(v).__name__) for k, v in md.items() if "store" not in k.lower() and "Id" not in k}
    new = [x for a, x in p.items() if a not in known]
    print("GO", tag, r.status_code, "n", len(p), "new", len(new), [x["title"][:34] for x in new[:3]], safe(md)[:300], "top", [amazon.parse_product(x)["discount"] for x in list(p.values())[:5] if amazon.parse_product(x)])
    return d
K = "/tez/browse/searchByKeyword"
for off in (0, 1, 2, 20, 40): go(f"choc off{off}", K, keyword="chocolate", offset=off)
d = go("hamper", K, keyword="gift hamper", offset=0)
sr = (d.get("data") or {}).get("searchResponse") or {}
print("KEYS", list(sr), "META", [k for k in (sr.get("metadata") or {})], "SORT", safe(json.dumps((sr.get("metadata") or {}).get("sortOptions") or (sr.get("metadata") or {}).get("filters")))[:900])
if sr.get("products"): print("FIELDS", list(sr["products"][0]), sr["products"][0].get("availability"))
for k in ("pooja thali", "spray can", "phone case", "yoga mat"): go(k, K, keyword=k, offset=0)
go("deals", "/tez/browse/deals", offset=0); go("merch", "/tez/browse/merch", offset=0); go("merchg", "/tez/browse/merch/g", offset=0)
for so in ("discount-desc-rank", "price-asc-rank"): go("sort " + so, K, keyword="chocolate", offset=0, sortOption=so)
s.close()
