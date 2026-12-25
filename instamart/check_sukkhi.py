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
scripts = set()
page.on("request", lambda r: scripts.add(r.url) if r.url.split("?")[0].endswith(".js") else None)
page.goto(im.ORIGIN + "/", wait_until="domcontentloaded"); page.wait_for_timeout(5000)
page.goto(im.ORIGIN + "/collection-listing?collectionId=428607&custom_back=true&brand=SUKKHI", wait_until="domcontentloaded"); page.wait_for_timeout(5000)
print("JS", len(scripts)); paths = set(); code = []
for u in scripts:
    try: t = page.context.request.get(u, timeout=20000).text()
    except Exception as e: print("JSERR", type(e).__name__); continue
    paths |= set(re.findall(r"/?api/instamart/[A-Za-z0-9/_-]+", t)) | set(re.findall(r"[\"'`](/instamart/[A-Za-z0-9/_-]+|/[a-z-]*(?:collection|campaign|search)[A-Za-z0-9/_-]*)[\"'`]", t))
    for w in (r"collection-listing", r"collectionId", r"search/v2", r"campaign-collection"):
        for m in list(re.finditer(w, t))[:4]: code.append((w, t[max(0, m.start()-330):m.end()+330].replace("\n", " ")))
print("PATHS", sorted(paths))
done = set()
for w, x in code:
    if x[200:400] not in done: done.add(x[200:400]); print("CODE", w, safe(x))
page.goto(im.ORIGIN, wait_until="domcontentloaded"); page.wait_for_timeout(3000)
off = 0; allg = {}
for n in range(8):
    d = c.call("GET", f"{im.ORIGIN}/api/instamart/home/v2?offset={off}&{q}&clientId=INSTAMART-APP")
    if not d: print("HOME none"); break
    t = up.unquote(json.dumps(d)); g = tell(f"home {off}", d); allg.update(g)
    print("HLINKS", sorted({safe(x)[:200] for x in re.findall(r"(?:collection|listing|campaign|category)[a-z_-]*\?[^\"\\ ]{5,220}", t)})[:45])
    print("HNEXT", safe(json.dumps((d.get("data") or {}).get("pageOffset")))[:200])
    nx = im.next_page(d)
    if not nx or nx[0] == off: break
    off = nx[0]
print("STATS", c.stats); c.close()
