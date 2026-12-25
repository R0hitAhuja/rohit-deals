"""Temporary, read-only: read every Flipkart department to the end and save the products to a file."""
import json
import re
import time
import urllib.parse as up

import flipkart as fk

SIDS = ("bro eat g9b hlc jek arb tng upp zlw p3t kyh dgv reh clo osp r18 mcr rja h1m 7jv 2oq 1mt ckf tyy 4rr 6bo j9e "
        "0pm ajy jra qqm wwe all igc bks 4mr t06 73z hloc").split()
JS = """async ([url, bodies]) => Promise.all(bodies.map(async b => { try {
  const r = await fetch(url, {method:'POST', credentials:'include', headers:{'content-type':'application/json','accept':'*/*','flipkart_secure':'true','x-user-agent':'%s'}, body: JSON.stringify(b)});
  return {status: r.status, text: await r.text()}; } catch (e) { return {status: 0, text: ''}; } }))""" % fk.X_UA
CONC, BUDGET = 12, 960
lat, lon = fk.location()
c = fk.FlipkartBrowserClient(lat, lon, pin=fk.pincode())
c._ensure_browser()
t0, req, bad, mark = time.time(), 0, {}, 120
st = {s: {"pg": 0, "ctx": None, "ids": set(), "end": "", "fail": 0, "dup": 0} for s in SIDS}
allp, todo = {}, list(SIDS)
while todo and time.time() - t0 < BUDGET:
    batch, todo = todo[:CONC], todo[CONC:]
    bodies = [fk._make_body(f"/hyperlocal/pr?sid={up.quote(s)}&marketplace=HYPERLOCAL&sort=discount", c.pincode,
                            page_num=st[s]["pg"] + 1, pctx=st[s]["ctx"]) for s in batch]
    res = c._page.evaluate(JS, [c._rome_url, bodies])
    req += len(batch)
    for s, r in zip(batch, res):
        x = st[s]
        if r["status"] != 200:
            bad[r["status"]] = bad.get(r["status"], 0) + 1
            x["fail"] += 1
            if x["fail"] < 5:
                todo.append(s)
            else:
                x["end"] = "failed"
            continue
        d = json.loads(r["text"] or "{}")
        P = fk.parse_products(d, cat=s)
        fresh = [i for i in P if i["id"] not in x["ids"]]
        x["pg"] += 1
        x["ids"] |= {i["id"] for i in P}
        for i in fresh:
            allp.setdefault(i["id"], {**i, "sids": []})["sids"].append(s)
        pd = (d.get("RESPONSE") or {}).get("pageData") or {}
        x["ctx"] = pd.get("paginationContextMap") or x["ctx"]
        x["dup"] = 0 if fresh else x["dup"] + 1
        if not P or pd.get("hasMorePages") is False or x["dup"] >= 3:
            x["end"] = "end"
        else:
            todo.append(s)
    if time.time() - t0 > mark:
        print("AT", mark, "req", req, "products", len(allp), "open", len(todo), "bad", bad, flush=True)
        mark += 120
print("RESULT requests", req, "secs", round(time.time() - t0), "bad", bad, "products", len(allp), "unfinished", [(s, st[s]["pg"], len(st[s]["ids"])) for s in todo])
print("SIZES", {s: (x["pg"], len(x["ids"]), x["end"] or "more") for s, x in st.items()})
json.dump(list(allp.values()), open("products.json", "w"))
c.close()
