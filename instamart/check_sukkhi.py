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
real_warn = im.slog.warn
im.slog.warn = lambda ev, **k: print("WARN", ev, k.get("status"), k.get("wait_s"))  # never the address: it holds the store
from collections import Counter
def api(m, path, params, body=None):
    url = f"{im.ORIGIN}/api/instamart/{path}?" + up.urlencode({**params}) + "&" + q
    return c.call(m, url, body)
def shape(d):
    dd = d.get("data") if isinstance(d, dict) else None
    return safe(json.dumps({"top": list(d)[:6] if isinstance(d, dict) else type(d).__name__, "data": list(dd)[:10] if isinstance(dd, dict) else type(dd).__name__, "msg": d.get("statusMessage") if isinstance(d, dict) else ""}))
page.goto(im.ORIGIN, wait_until="domcontentloaded"); page.wait_for_timeout(3000)
h = api("GET", "home/v2", {"offset": 0, "clientId": "INSTAMART-APP"}) or {}
t = up.unquote(json.dumps(h)); cids = list(dict.fromkeys(re.findall(r"collectionId=(\d+)", t))); lids = list(dict.fromkeys(re.findall(r"layoutId=(\d+)", t)))
print("HOMEIDS", cids, lids)
TOT, NEW = {}, {}
def crawl(tag, path, params, meth="GET", body=None, cap=6):
    off, got = 0, {}
    for n in range(cap):
        d = api(meth, path, {**params, "offset": off}, body)
        if not d: print("NONE", tag, "page", n); break
        if n == 0: print("SHAPE", tag, shape(d), "next", safe(json.dumps((d.get("data") or {}).get("pageOffset") if isinstance(d.get("data"), dict) else None))[:200])
        g = im.parse_items(d, sid); fresh = set(g) - set(got); got.update(g)
        po = (d.get("data") or {}).get("pageOffset") or {} if isinstance(d.get("data"), dict) else {}
        nx = im.next_page(d); no = nx[0] if nx else po.get("nextOffset")
        if not fresh or no in (None, "", str(off), off): break
        off = no
    new = {k: i for k, i in got.items() if k not in known and i["pid"] not in pids}; TOT.update(got); NEW.update(new)
    print("READ", tag, "products", len(got), "never seen", len(new), "| >=70 in stock:", [(i["name"][:44], i["price"], i["mrp"], i["pct"]) for i in new.values() if i["in"] and i["pct"] >= 70][:8]); return got
g = crawl("sukkhi brand", "collection/v2", {"collectionId": 428607, "brand": "SUKKHI"}); print("NAMES", [(i["name"][:44], i["price"], i["pct"], i["in"]) for i in g.values()][:25])
crawl("collection no brand", "collection/v2", {"collectionId": 428607}, cap=3)
crawl("bioderma brand", "collection/v2", {"collectionId": 428607, "brand": "Bioderma"}, cap=3)
for x in cids: crawl("home collection " + x, "collection/v2", {"collectionId": x}, cap=8)
for x in lids: crawl("home campaign " + x, "campaign/listing/v2", {"layoutId": x}, cap=6)
for w in ("sukkhi", "gifts for her", "jewellery set"):
    crawl("search " + w, "search/v2", {"ageConsent": "false"}, "POST", {"facets": [], "sortAttribute": "", "query": w, "search_results_offset": "0", "page_type": "INSTAMART_SEARCH_PAGE", "is_pre_search_tag": False}, cap=3)
print("TOTAL", len(TOT), "never seen", len(NEW), "in stock", sum(i["in"] for i in NEW.values()), ">=70", sum(i["in"] and i["pct"] >= 70 for i in NEW.values()), ">=85", sum(i["in"] and i["pct"] >= 85 for i in NEW.values()))
print("STATS", c.stats); c.close()
