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
import sqlite3
db = sqlite3.connect("data/instamart.db"); known = {r[0] for r in db.execute("select spin from items")}; pids = {r[0] for r in db.execute("select pid from items")}
q = f"storeId={sid}&primaryStoreId={sid}&secondaryStoreId="
def items(d):
    out = im.parse_items(d, sid); return out
def tell(tag, d):
    g = items(d); new = {k: i for k, i in g.items() if k not in known and i["pid"] not in pids}
    print("GOT", tag, "products", len(g), "never seen", len(new), "in stock", sum(i["in"] for i in new.values()), "| new >=70:", [(i["name"][:44], i["price"], i["mrp"], i["pct"]) for i in sorted(new.values(), key=lambda i: -i["pct"]) if i["in"] and i["pct"] >= 70][:12])
    return g
# 1. every category the footer and the home page know
foot = im.footer_categories(c.call("GET", f"{im.ORIGIN}/api/instamart/im-footer") or {}); print("FOOTER", foot)
def visit(url, wait=6000):
    seen.clear()
    try: page.goto(url, wait_until="domcontentloaded", timeout=30000); page.wait_for_timeout(wait)
    except Exception as e: print("VISITERR", type(e).__name__)
    st = page.evaluate("() => { try { return JSON.stringify(window.___INITIAL_STATE___ || null) } catch(e) { return null } }")
    docs = [json.loads(st)] if st and st != "null" else []
    for u, m, b, full, d in seen: print("  XHR", m, safe(full)[:330], "BODY", safe(b)[:300]); docs.append(d)
    return docs
def colls(docs):
    t = up.unquote(json.dumps(docs)); return set(re.findall(r"(?:collection-listing|collection_listing|category-listing|campaign-collection)[^\"\\ ]{0,260}", t))
home = visit(im.ORIGIN + "/", 8000); links = colls(home); print("HOMELINKS", len(links)); [print("LINK", safe(l)[:240]) for l in sorted(links)[:60]]
if home: tell("home", home)
# 2. the brand collection
for path in ("/collection-listing?collectionId=428607&custom_back=true&brand=SUKKHI", "/instamart/collection-listing?collectionId=428607&custom_back=true&brand=SUKKHI"):
    docs = visit(im.ORIGIN + path); g = tell("page " + path, docs); print("NAMES", [(i["name"][:40], i["pct"], i["in"]) for i in list(g.values())[:12]]); print("TEXT", safe(page.evaluate("() => document.body.innerText.slice(0,300)")).replace("\n", " | "))
page.goto(im.ORIGIN, wait_until="domcontentloaded"); page.wait_for_timeout(3000)
for m, path, body in (("GET", f"/api/instamart/collection-listing?collectionId=428607&brand=SUKKHI&offset=0&{q}", None), ("GET", f"/api/instamart/collection-listing/v2?collectionId=428607&brand=SUKKHI&offset=0&{q}", None),
        ("GET", f"/api/instamart/collection?collectionId=428607&brand=SUKKHI&offset=0&{q}", None), ("POST", f"/api/instamart/collection-listing?collectionId=428607&brand=SUKKHI&offset=0&{q}", {}),
        ("GET", f"/api/instamart/collection-listing?collectionId=428607&offset=0&{q}", None)):
    d = c.call(m, im.ORIGIN + path, body); print("API", m, path.split("?")[0], "brand" in path, "reply", bool(d), list(d)[:6] if isinstance(d, dict) else "")
    if d: tell("api", d); print("NEXT", im.next_page(d), safe(json.dumps(d))[:300])
# 3. guesses for the gifts section
for name in ("Gifting", "Gifts", "Gift Store", "Gifts For Her", "Jewellery", "Jewelry Sets", "Fashion Jewellery"):
    for tt in ("IM Meatsy", "taxonomy 10"):
        d = c.call("GET", f"{im.ORIGIN}/api/instamart/category-listing/v2?categoryName={up.quote(name)}&taxonomyType={up.quote(tt)}&offset=0&{q}")
        subs = im.subcategories(d) if d else []; print("CAT", name, tt, [n for _, n in subs][:25])
print("STATS", c.stats); c.close()
