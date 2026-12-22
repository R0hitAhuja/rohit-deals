"""Read-only: why is one product missing from the scan? Sends no alerts, touches no database. Logs are public: store ids
are printed only as 'ours', 'other1', ... and no location is printed."""
import collections
import json
import re

import instamart as im

PID, QUERY = "51402OV3KP", "sukkhi choker necklace set"
sid = im.store_id()
alias = {sid: "ours", "": "blank"}
name = lambda s: alias.setdefault(str(s or ""), f"other{len(alias) - 1}")
second = set()


def products(data):
    out = []

    def walk(o):
        if isinstance(o, dict):
            vs = o.get("variations")
            if isinstance(vs, list) and vs and isinstance(vs[0], dict) and "spinId" in vs[0]:
                out.append(o)
                return
            for x in o.values():
                walk(x)
        elif isinstance(o, list):
            for x in o:
                walk(x)

    walk(data)
    return out


def report(label, data):
    if not data:
        print(f"{label}: no reply")
        return
    t = json.dumps(data)
    second.update(x for x in re.findall(r'secondaryStoreId(?:=|"\s*:\s*"?)(\d+)', t) if x != sid)
    ps = products(data)
    pods = collections.Counter(name(v.get("podId")) for p in ps for v in p["variations"])
    print(f"{label}: {len(ps)} products, variations by store {dict(pods)}, kept by scanner {len(im.parse_items(data, sid))}, "
          f"id in reply {PID in t}, mentions a second store {bool(second)}")
    for p in ps:
        if p.get("productId") == PID or "sukkhi" in (p.get("displayName") or "").lower():
            for v in p["variations"][:3]:
                pr = v.get("price") or {}
                print("    ", p.get("productId"), (v.get("displayName") or p.get("displayName") or "")[:60],
                      im._units(pr.get("offerPrice")), "/", im._units(pr.get("mrp")), "store", name(v.get("podId")),
                      "inStock", (v.get("inventory") or {}).get("inStock"), "| category", v.get("category") or p.get("category"),
                      "|", v.get("subCategory") or v.get("subCategoryType") or "")


c = im.BrowserClient(gap_s=1.5)
c._ensure_browser()
page, seen = c._page, []


def on_response(r):
    if "/api/" in r.url:
        try:
            seen.append((re.sub(r"\?.*", "", r.url), r.json()))
        except Exception:
            pass


def section(sec):
    q = f"storeId={sid}&primaryStoreId={sid}&secondaryStoreId={sec}"
    d = c.call("GET", f"{im.ORIGIN}/api/instamart/category-listing/v2?categoryName=Fashion&taxonomyType=IM%20Meatsy&offset=0&{q}")
    subs = im.subcategories(d) if d else []
    print("Fashion tabs:", [n for _, n in subs])
    for fid, fname in subs:
        if fname != "Chains & Necklace":
            continue
        pg, off = 0, "0"
        for i in range(6):
            d = c.call("POST", f"{im.ORIGIN}/api/instamart/category-listing/filter/v2?{q}&pageNo={pg}&offset={pg}"
                               "&page_name=category_listing_filter",
                       {"categoryName": "Fashion", "filterName": fname, "filterId": fid, "taxonomyType": "IM Meatsy",
                        "items_offset": off, "facets": [], "sortAttribute": im.SORT})
            report(f"  necklaces page {i + 1}", d)
            nxt = im.next_page(d) if d else None
            if not nxt:
                break
            pg, off = nxt
    d = c.call("POST", f"{im.ORIGIN}/api/instamart/search/v2?offset=0&ageConsent=false&{q}",
               {"facets": [], "sortAttribute": "", "query": QUERY, "search_results_offset": "0",
                "page_type": "INSTAMART_SEARCH_PAGE", "is_pre_search_tag": False})
    report("  search", d)


page.on("response", on_response)


def open_page(path, wait=4500):
    seen.clear()
    r = page.goto(im.ORIGIN + path, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(wait)
    return r.status if r else None, [x.strip() for x in page.inner_text("body").splitlines() if x.strip()]


try:
    print("=== start: delivery time and buttons on item pages")
    for label, pid in (("MISSING Sukkhi set", PID), ("listed You Bella choker", "K7H9YUGCUI"),
                       ("listed Palmonas snake chain", "ML8HTNOR4Y"), ("listed Sukkhi bangles", "259JEBKWD8"),
                       ("listed Minutiae heart", "DTW4U7S28X")):
        st, lines = open_page(f"/item/{pid}?share=true", 3500)
        mins = [x for x in lines if re.fullmatch(r"\d+ ?MINS?", x, re.I)][:1]
        print(f"  {label}: http {st}, {mins}, off {[x for x in lines if re.fullmatch(r'[0-9]+% OFF', x)][:1]}, "
              f"ADD {'ADD' in [x.upper() for x in lines]}, sold out {any('sold out' in x.lower() or 'out of stock' in x.lower() for x in lines)}")
    print("=== Instamart's own search page")
    for path in ("/search?query=sukkhi%20necklace%20set", "/search?custom_back=true&query=sukkhi"):
        st, lines = open_page(path, 7000)
        hits = [x for x in lines if "sukkhi" in x.lower()]
        print(f"  http {st}, {len(hits)} lines naming Sukkhi: {hits[:6]}")
        print("  api:", sorted({u[len(im.ORIGIN):][:50] for u, _ in seen}))
        for u, d in seen:
            if "search" in u:
                report("   reply", d)
finally:
    c.close()
print("=== end")
