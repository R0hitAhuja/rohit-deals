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
    for sid in ("bro,zwb,vvx", "bro,zwb", "bro"):
        for base in ("/hyperlocal/pr?", "/bro/zwb/vvx/pr?"):
            ctx, tot, fgb, deals = None, 0, 0, []
            for n in range(1, 13):
                r = c.fetch_page(f"{base}sid={up.quote(sid)}&marketplace=HYPERLOCAL&sort=discount", page_num=n, pagination_ctx=ctx) or {}
                P = fk.parse_products(r, cat="x")
                tot += len(P)
                fgb += sum("FGB" in i["id"] for i in P)
                deals += [(i["name"][:40], i["price"], i["mrp"], i["discount"], "OUT" if i["outOfStock"] else "in", i["id"][4:7]) for i in P if i["discount"] >= 65]
                print("PAGE", sid, base[:12], n, len(P), [i["discount"] for i in P], "has", PID in json.dumps(r))
                pd = (r.get("RESPONSE") or {}).get("pageData") or {}
                ctx = pd.get("paginationContextMap") or ctx
                if not P or pd.get("hasMorePages") is False:
                    break
            print("TOTAL", sid, base[:12], tot, "fgb", fgb)
            for x in deals:
                print("  DEAL", x)
finally:
    c.close()
