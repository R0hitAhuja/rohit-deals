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
try:
    d = c.fetch_page(URL)
    print("PRODUCT reply", bool(d))
    crumbs = {}
    WANT = re.compile(r"(breadcrumb.*(title|text|url|uri)|\.(mrp|fsp|finalPrice|value|totalDiscount|availabilityStatus|vertical|"
                      r"category|subCategory|superCategory|categoryId|storeId|sid|stockStatus|decimalValue|discountPercentage))$", re.I)
    SAFE = re.compile(r"address|pincode|lat|lon|user|account|phone|token|seller|location", re.I)
    seen = set()
    for p, v in walk(d or {}):
        if WANT.search(p) and not SAFE.search(p.rsplit("slots", 1)[-1]) and v not in (None, "", False):
            k = re.sub(r"\[\d+\]", "[]", p)[-70:], str(v)[:140]
            if k not in seen and len(seen) < 90:
                seen.add(k)
                print("  P", *k)
        if isinstance(v, str) and "/pr?" in v and "sid=" in v:
            crumbs.setdefault(up.parse_qs(up.urlparse(v).query).get("sid", [""])[0], v)
    print("SIDS", {k: re.sub(r"(pincode|pin)=\d+", "", v)[:150] for k, v in list(crumbs.items())[:15]})
    for q in QUERIES:
        for s in ("", "&sort=discount"):
            show_list(c, f"search:{q}{s}", f"/search?q={up.quote(q)}&marketplace=HYPERLOCAL{s}", pages=2)
    for sid, v in list(crumbs.items())[:6]:
        show_list(c, f"sid:{sid}", fk._ensure_sort(f"{up.urlparse(v).path}?sid={up.quote(sid)}&marketplace=HYPERLOCAL"))
finally:
    c.close()
