"""Read-only: where Flipkart lists one product the scanner has never seen. Sends nothing, saves nothing."""
import json
import re
import urllib.parse as up

import flipkart as fk

PID = "FGBHQZXMMGZCVFZD"
URL = f"/phool-diwali-lantern-paper-gift-box/p/itm434e1aee079ad?pid={PID}&lid=LSTFGBHQZXMMGZCVFZDELMJCM&marketplace=HYPERLOCAL"
QUERIES = ["phool diwali lantern paper gift box", "gift box", "diwali lantern", "phool"]


def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, f"{path}[{i}]")
    else:
        yield path, o


def show_list(c, label, uri, pages=3):
    ctx, total = None, 0
    for n in range(1, pages + 1):
        d = c.fetch_page(uri, page_num=n, pagination_ctx=ctx)
        if not d:
            print(f"LIST {label} page={n} no reply")
            return
        p = fk.parse_products(d, cat="x")
        total += len(p)
        fgb = [(i["name"][:45], i["price"], i["mrp"], i["discount"], i["outOfStock"]) for i in p if "FGB" in i["id"]]
        print(f"LIST {label} page={n} products={len(p)} top={max([i['discount'] for i in p], default=None)}"
              f" low={min([i['discount'] for i in p], default=None)} has_product={PID in json.dumps(d)} fgb={fgb[:6]}")
        if n == 1:
            print("   first", [(i["name"][:35], i["price"], i["mrp"]) for i in p[:4]])
        pd = (d.get("RESPONSE") or {}).get("pageData") or {}
        ctx = pd.get("paginationContextMap") or ctx
        if not p or pd.get("hasMorePages") is False:
            return


lat, lon = fk.location()
c = fk.FlipkartBrowserClient(lat, lon, pin=fk.pincode())
BAD = re.compile(r"address|pincode|latitude|longitude|user|account|phone|token|seller|location|deviceId|session", re.I)
try:
    d = c.fetch_page(URL) or {}
    ctx = ((d.get("RESPONSE") or {}).get("pageData") or {}).get("pageContext") or {}
    print("CTXKEYS", sorted(ctx))
    n = 0
    for p, v in walk(ctx):
        if re.search(r"pric|mrp|fsp|discount|avail|stock|categ|vertical|title|store|path|sid|service", p, re.I) and not BAD.search(p) and v not in (None, "") and n < 70:
            n += 1
            print("  C", p[-80:], "=", str(v)[:90])
    out = set()
    for p, v in walk(d):
        if isinstance(v, str) and not BAD.search(p) and len(v) < 70 and re.search(r"\u20b9|sold out|out of stock|unavailable|% off|coming soon|notify", v, re.I) and v not in out and len(out) < 30:
            out.add(v)
            print("  T", v)
    sids = {}
    for q in ("gift box", "festive gift box", "diwali gift hamper"):
        for sort in ("", "&sort=discount_desc", "&sort=price_asc"):
            r = c.fetch_page(f"/search?q={up.quote(q)}&marketplace=HYPERLOCAL{sort}") or {}
            P = fk.parse_products(r, cat="x")
            print("SEARCH", q, sort, len(P), "has", PID in json.dumps(r), [(i["name"][:28], i["price"], i["discount"]) for i in P[:5]])
            for m in re.finditer(r"sid=([\w%,/]+)", json.dumps(r)):
                k = up.unquote(m.group(1))
                if k.startswith("eat") or "g" == k[:1]:
                    sids[k] = sids.get(k, 0) + 1
    print("SEARCHSIDS", sorted(sids.items(), key=lambda x: -x[1])[:25])
    ids = {}
    for sid in ["eat", "eat,xn7", "eat,yzk", "eat,8o2", "eat,mne"] + [k for k in sids if k.count(",") + k.count("/")][:6]:
        r = c.fetch_page(f"/hyperlocal/pr?sid={up.quote(sid)}&marketplace=HYPERLOCAL&sort=discount") or {}
        P = fk.parse_products(r, cat="x")
        print("SID", sid, len(P), "fgb", sum("FGB" in i["id"] for i in P), [(i["name"][:28], i["discount"]) for i in P[:3]])
finally:
    c.close()
