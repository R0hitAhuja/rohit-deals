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


import sqlite3
import time

lat, lon = fk.location()
c = fk.FlipkartBrowserClient(lat, lon, pin=fk.pincode())
db = sqlite3.connect("file:data/flipkart.db?mode=ro", uri=True)
NAMES = ("Chocolates and Sweets", "Toys & Games", "Fashion & Accessories", "Biscuits & Cookies", "Hair Care",
         "Office and School", "Sports & Fitness", "Home Organisers", "Speakers", "Dry Fruits")
t0 = time.time()
try:
    for src in [s for s in fk.SOURCES if any(n in s["name"] for n in NAMES)]:
        if time.time() - t0 > 110:
            break
        bar, ctx, stop, tops, late, tot = fk.needed_pct({"cat": src["name"], "name": ""}), None, None, [], [], 0
        for n in range(1, 21):
            r = c.fetch_page(src["uri"], page_num=n, pagination_ctx=ctx) or {}
            P = fk.parse_products(r, cat=src["name"])
            if not P:
                break
            tot += len(P)
            tops.append(max(i["discount"] for i in P))
            if stop or n > 10:
                for i in P:
                    if not i["outOfStock"] and i["discount"] >= fk.needed_pct(i) and not fk.is_blacklisted(i):
                        k = db.execute("select 1 from items where id=? and last_seen>?", (i["id"], time.time() - 86400)).fetchone()
                        late.append((i["name"][:38], i["price"], i["mrp"], i["discount"], "seen today" if k else "NOT SEEN"))
            if not stop and tops[-1] < bar - fk.STOP_MARGIN:
                stop = n
            pd = (r.get("RESPONSE") or {}).get("pageData") or {}
            ctx = pd.get("paginationContextMap") or ctx
            if pd.get("hasMorePages") is False:
                break
        print("SEC", src["name"], "bar", bar, "scanner_stops_at", stop, "pages", len(tops), "products", tot, "tops", tops, "late_deals", len(late))
        for x in late[:6]:
            print("  LATE", x)
finally:
    c.close()
