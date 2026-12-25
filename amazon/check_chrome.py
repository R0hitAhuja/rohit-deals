"""Temporary, read-only: the same Amazon lists asked by the scanner's plain client and by real Chrome. Prints statuses and counts only."""
import sys, time, json, urllib.parse as up
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "shared"))
import telegram_keys; telegram_keys.load_dotenv()
import amazon as a
from playwright.sync_api import sync_playwright
NODES = ["204869793031", "204869810031", "204869992031"]
s = a.AmazonNow()
def count(t):
    try: return len(a._products(json.loads(t).get("data") or {}))
    except Exception: return "not json"
def plain(tag, brand):
    for n in NODES:
        s._slot()
        r = s._get(a.ORIGIN + "/tez/browse/category", params={"nodeId": n, "brandId": brand, "offset": 0, "subCatTree": "true", "percolateCatTree": "true"})
        print("CHECK", tag, "plain ", n, r.status_code, count(r.text), r.http_version, flush=True)
r = s._get(a.ORIGIN + "/tez/browse/home", follow_redirects=True); ids = a.QCBRAND_RE.findall(r.text)
print("CHECK plain home", r.status_code, bool(ids), flush=True); brand = max(set(ids), key=ids.count) if ids else ""
if brand: plain("1st", brand)
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True, args=["--no-sandbox", "--disable-blink-features=AutomationControlled"])
    ver = b.version
    ctx = b.new_context(locale="en-IN", timezone_id="Asia/Kolkata", viewport={"width": 1280, "height": 900},
        user_agent=f"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{ver.split('.')[0]}.0.0.0 Safari/537.36")
    ctx.add_cookies([{"name": k, "value": v, "domain": ".amazon.in", "path": "/", "secure": True} for k, v in s.jar.items()])
    pg = ctx.new_page(); q = pg.goto(a.ORIGIN + "/tez/browse/home", wait_until="domcontentloaded", timeout=30000); pg.wait_for_timeout(3000)
    cid = a.QCBRAND_RE.findall(pg.content()); cb = max(set(cid), key=cid.count) if cid else brand
    print("CHECK chrome home", q.status, bool(cid), "sign-in page" if "/ap/signin" in pg.url else "", flush=True)
    for n in NODES:
        u = "/tez/browse/category?" + up.urlencode({"nodeId": n, "brandId": cb, "offset": 0, "subCatTree": "true", "percolateCatTree": "true"})
        x = pg.evaluate("async u => { try { const r = await fetch(u, {credentials: 'include'}); return [r.status, await r.text()] } catch (e) { return [0, ''] } }", u)
        print("CHECK chrome", n, x[0], count(x[1]), flush=True); time.sleep(0.6)
    b.close()
if brand: plain("2nd", brand)
s.close()
