"""Temporary, read-only: where does Instamart file one necklace? No alerts, no database. Never prints store, place or ids of them."""
import json, os, re, time, urllib.parse as up
import instamart as im
PID = "51402OV3KP"; sid = im.store_id(); T0 = time.time()
secret = [x for x in (sid, os.getenv("IM_LAT"), os.getenv("IM_LNG"), os.getenv("IM_ADDRESS"), os.getenv("IM_PINCODE")) if x]
def safe(t):
    t = str(t)
    for x in secret: t = t.replace(x, "<x>").replace(up.quote(x), "<x>").replace(up.quote_plus(x), "<x>")
    t = re.sub(r"(?i)((?:lat|lng|longitude|latitude|address|podId|storeId|store_id|pincode)[A-Za-z]*[\"'=: %23AD]{1,6})[^&\",}]{1,80}", r"\1<x>", t)
    return re.sub(r"\d{1,2}\.\d{4,}", "<x>", t)
def walk(o, f, path=""):
    f(o, path)
    if isinstance(o, dict):
        for k, v in o.items(): walk(v, f, path + "." + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): walk(v, f, path + f"[{i}]")
c = im.BrowserClient(gap_s=1.2); c._ensure_browser(); page = c._page; seen = []
def on(r):
    if "/api/" in r.url:
        try: seen.append((re.sub(r"\?.*", "", r.url), r.request.method, r.request.post_data, r.url, r.json()))
        except Exception: pass
page.on("response", on)
page.goto(f"{im.ORIGIN}/item/{PID}?share=true", wait_until="domcontentloaded", timeout=30000); page.wait_for_timeout(6000)
st = page.evaluate("() => { try { return JSON.stringify(window.___INITIAL_STATE___ || window.__NEXT_DATA__ || null) } catch(e) { return null } }")
docs = [("STATE", json.loads(st))] if st and st != "null" else []
docs += [("API " + u, d) for u, _, _, _, d in seen]
print("DOCS", [n for n, _ in docs])
for n, d in docs:
    hits = []
    walk(d, lambda o, p: hits.append((p, o)) if isinstance(o, dict) and (o.get("productId") == PID or o.get("parentProductId") == PID) else None)
    for p, o in hits[:2]:
        flat = {}
        walk(o, lambda v, q: flat.__setitem__(q, v) if isinstance(v, (str, int, float, bool)) and re.search(r"categor|taxonom|brand|super|l1|l2|sub|type|collection|tag|stock|avail|price\.units|mrp\.units|offerPrice\.units|displayName", q, re.I) else None)
        print("PRODUCT", n, p, safe(json.dumps(flat, ensure_ascii=False))[:2600])
    links = set(re.findall(r'"([^"]{5,400}(?:brand|collection|category|listing|campaign)[^"]{0,400})"', json.dumps(d)))
    for l in sorted(links)[:25]: print("LINK", safe(up.unquote(l))[:260])
a = page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.innerText.trim().slice(0,40) + ' -> ' + a.getAttribute('href')).slice(0,60)")
print("ANCHORS", [safe(x) for x in a])
print("TEXT", safe(page.evaluate("() => document.body.innerText.slice(0,900)")).replace("\n", " | "))
q = f"storeId={sid}&primaryStoreId={sid}&secondaryStoreId="
d = c.call("GET", f"{im.ORIGIN}/api/instamart/category-listing/v2?categoryName=Fashion&taxonomyType=IM%20Meatsy&offset=0&{q}")
subs = im.subcategories(d) if d else []; print("TABS", [n for _, n in subs])
sorts = set(); walk(d, lambda o, p: sorts.add(json.dumps(o)[:160]) if isinstance(o, dict) and "sort" in json.dumps(list(o)).lower() and len(json.dumps(o)) < 400 else None); print("SORTS", [safe(x) for x in list(sorts)[:8]], "ours", im.SORT)
def read(fid, name, sort, cap=14):
    pg, off, got, n = 0, "0", {}, 0; raw = False
    while n < cap and time.time() - T0 < 780:
        d = c.call("POST", f"{im.ORIGIN}/api/instamart/category-listing/filter/v2?{q}&pageNo={pg}&offset={pg}&page_name=category_listing_filter",
            {"categoryName": "Fashion", "filterName": name, "filterId": fid, "taxonomyType": "IM Meatsy", "items_offset": off, "facets": [], "sortAttribute": sort})
        if not d: break
        n += 1; raw |= PID in json.dumps(d); g = im.parse_items(d, sid); got.update(g); nx = im.next_page(d)
        if not nx: break
        pg, off = nx
    return got, n, raw
base = None
for fid, name in [s for s in subs if s[1] == "Chains & Necklace"]:
    for sort in (im.SORT, "", "RELEVANCE", "PRICE_LOW_TO_HIGH"):
        got, n, raw = read(fid, name, sort); 
        if base is None: base = set(got)
        print("NECK", repr(sort), "pages", n, "products", len({i["pid"] for i in got.values()}), "not in discount list", len(set(got) - base), "necklace there", raw, "sukkhi", [i["name"][:40] for i in got.values() if "sukkhi" in i["name"].lower()], "in stock >=89", [(i["name"][:36], i["price"], i["pct"]) for i in got.values() if i["pct"] >= 89 and i["in"]][:8])
for fid, name in subs:
    if name == "Chains & Necklace" or time.time() - T0 > 700: continue
    got, n, raw = read(fid, name, im.SORT, 8); print("TAB", name, "pages", n, "products", len(got), "necklace there", raw, "sukkhi", [(i["name"][:40], i["pct"]) for i in got.values() if "sukkhi" in i["name"].lower()])
print("STATS", c.stats); c.close()
