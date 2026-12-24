"""Read-only: Flipkart departments and list sizes compared with what the scanner has stored. Sends and saves nothing."""
import json
import re
import sqlite3
import time
import urllib.parse as up

import flipkart as fk

TOPS = ("bro eat g9b hlc jek arb tng upp zlw p3t kyh dgv reh clo osp r18 mcr rja h1m 7jv 2oq 1mt ckf tyy 4rr 6bo j9e "
        "0pm ajy jra qqm wwe all igc bks 4mr a2n haa hzg t06 bro,zwb,vvx").split()
JS = """async ([url, bodies]) => Promise.all(bodies.map(async b => { try {
  const r = await fetch(url, {method:'POST', credentials:'include', headers:{'content-type':'application/json','accept':'*/*','flipkart_secure':'true','x-user-agent':'%s'}, body: JSON.stringify(b)});
  return {status: r.status, text: await r.text()}; } catch (e) { return {status: 0, text: ''}; } }))""" % fk.X_UA
CONC = 8
lat, lon = fk.location()
c = fk.FlipkartBrowserClient(lat, lon, pin=fk.pincode())
db = sqlite3.connect("file:data/flipkart.db?mode=ro", uri=True)
known = {r[0] for r in db.execute("select id from items")}
c._ensure_browser()
t0, req, bad = time.time(), 0, {}
st = {s: {"pg": 0, "ctx": None, "ids": set(), "new": 0, "end": ""} for s in TOPS}
allids, deals = {}, {}
todo = list(TOPS)
while todo and time.time() - t0 < 270:
    batch, todo = todo[:CONC], todo[CONC:]
    bodies = [fk._make_body(fk.sanitize_page_uri(f"/hyperlocal/pr?sid={up.quote(s)}&marketplace=HYPERLOCAL&sort=discount"),
                            c.pincode, page_num=st[s]["pg"] + 1, pctx=st[s]["ctx"]) for s in batch]
    res = c._page.evaluate(JS, [c._rome_url, bodies])
    req += len(batch)
    for s, r in zip(batch, res):
        x = st[s]
        if r["status"] != 200:
            bad[r["status"]] = bad.get(r["status"], 0) + 1
            x["fail"] = x.get("fail", 0) + 1
            if x["fail"] < 4:
                todo.append(s)
            else:
                x["end"] = "failed"
            continue
        d = json.loads(r["text"] or "{}")
        P = fk.parse_products(d, cat="x")
        fresh = [i for i in P if i["id"] not in x["ids"]]
        x["pg"] += 1
        x["ids"] |= {i["id"] for i in P}
        for i in fresh:
            if i["id"] not in allids:
                allids[i["id"]] = 1
                if i["id"] not in known:
                    x["new"] += 1
                    if not i["outOfStock"] and not fk.is_blacklisted(i) and i["discount"] >= 70:
                        deals[i["id"]] = (s, i["name"][:42], i["price"], i["mrp"], i["discount"])
        pd = (d.get("RESPONSE") or {}).get("pageData") or {}
        x["ctx"] = pd.get("paginationContextMap") or x["ctx"]
        if not fresh or pd.get("hasMorePages") is False:
            x["end"] = "end"
        else:
            todo.append(s)
secs = time.time() - t0
print("RESULT requests", req, "secs", round(secs), "per_s", round(req / secs, 2), "bad", bad, "products", len(allids), "never_seen", sum(i not in known for i in allids), "lists_unfinished", len(todo))
print("SIZES", {s: (x["pg"], len(x["ids"]), x["new"], x["end"] or "more") for s, x in st.items()})
print("DEALS70", len(deals), "DEALS80", sum(v[4] >= 80 for v in deals.values()), "DEALS90", sum(v[4] >= 90 for v in deals.values()))
for v in sorted(deals.values(), key=lambda v: -v[4])[:45]:
    print("  DEAL", v)
c.close()
