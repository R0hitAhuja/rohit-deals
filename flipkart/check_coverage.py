"""Read-only: Flipkart departments and list sizes compared with what the scanner has stored. Sends and saves nothing."""
import json
import re
import sqlite3
import time
import urllib.parse as up

import flipkart as fk

TOPS = ("bro eat g9b hlc jek arb tng upp zlw p3t kyh dgv reh clo osp r18 mcr rja h1m 7jv amz 2oq 1mt abx ckf tyy 4rr 6bo j9e "
        "0pm ajy jra qqm wwe all sir igc bks jbo 6zn 1xb 4mr a2n haa hzg t06 73z hloc").split()
lat, lon = fk.location()
c = fk.FlipkartBrowserClient(lat, lon, pin=fk.pincode())
db = sqlite3.connect("file:data/flipkart.db?mode=ro", uri=True)
known = {r[0] for r in db.execute("select id from items")}


def leaves(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from leaves(v, p + "." + k)
    elif isinstance(o, list):
        for v in o:
            yield from leaves(v, p + "[]")
    else:
        yield p, o


t0, sids = time.time(), {}
try:
    for n, sid in enumerate(TOPS):
        if time.time() - t0 > 170:
            print("STOPPED at", sid)
            break
        new, tot, kinds, ctx, count, deals = 0, 0, {}, None, "", []
        for pg in (1, 2):
            r = c.fetch_page(f"/hyperlocal/pr?sid={sid}&marketplace=HYPERLOCAL&sort=discount", page_num=pg, pagination_ctx=ctx) or {}
            P = fk.parse_products(r, cat="x")
            for i in P:
                tot += 1
                if i["id"] not in known:
                    new += 1
                    kinds[i["id"][4:7]] = i["name"][:28]
                    if i["discount"] >= 85 and not fk.is_blacklisted(i) and not i["outOfStock"]:
                        deals.append((i["name"][:30], i["price"], i["discount"]))
            for p, v in leaves(r):
                if isinstance(v, str):
                    for m in re.finditer(r"sid=([^&\"\\s]+)", v):
                        s = up.unquote(m.group(1))
                        if len(s) < 40:
                            sids.setdefault(s, sid)
                if re.search(r"total(Products|Count|Results|Pages)|numFound|resultCount|productCount", p, re.I) and isinstance(v, (int, str)) and len(str(v)) < 30:
                    count = count or f"{p[-45:]}={v}"
            pd = (r.get("RESPONSE") or {}).get("pageData") or {}
            ctx = pd.get("paginationContextMap") or ctx
            if n == 0 and pg == 1:
                print("PAGEDATA", sorted(pd), "CTX", json.dumps(ctx)[:300] if ctx else None)
            if not P or pd.get("hasMorePages") is False:
                break
        print("TOP", sid, "read", tot, "never_seen", new, "count", count, "kinds", dict(list(kinds.items())[:7]), "deals", deals[:3])
finally:
    c.close()
print("REQ", c.requests, "throttled", c.throttled, "secs", round(time.time() - t0))
print("SIDS", sorted(sids)[:200])
