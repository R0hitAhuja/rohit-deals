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


mask = lambda x: re.sub(r"\d{5,}", lambda m: "<ours>" if m.group(0) == sid else "<num>", x)
WORDS = re.compile(r'\\?"((?:super|sub|parent|listing|l\d)?_?(?:category|taxonomy)\w*|podId|storeId|store_id|inStock|in_stock|storeType|'
                   r'fulfil\w*|slaString|productId|product_id|parentProductId)\\?"\s*:\s*\\?("?[^",}\\]{0,60})', re.I)
try:
    print("=== start: search, as the scanner's store")
    q = f"storeId={sid}&primaryStoreId={sid}&secondaryStoreId="
    for query in ("sukkhi necklace set", "sukkhi"):
        d = c.call("POST", f"{im.ORIGIN}/api/instamart/search/v2?offset=0&ageConsent=false&{q}",
                   {"facets": [], "sortAttribute": "", "query": query, "search_results_offset": "0",
                    "page_type": "INSTAMART_SEARCH_PAGE", "is_pre_search_tag": False})
        report(f"  search '{query}'", d)
        if d is None:
            break
    print("=== the item's own page")
    page.on("response", on_response)
    r = page.goto(f"{im.ORIGIN}/item/{PID}?share=true", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(5000)
    h = page.content()
    print("http", r.status, "still on the item address", PID in page.url, "api calls", sorted({u[len(im.ORIGIN):][:60] for u, _ in seen}))
    lines = [x.strip() for x in page.inner_text("body").splitlines() if x.strip()]
    at = [i for i, x in enumerate(lines) if "sukkhi" in x.lower()]
    print("visible text from the product name on:")
    for x in lines[at[0]:at[0] + 22] if at else []:
        print("   |", mask(x)[:110])
    found = collections.Counter()
    for m in re.finditer("sukkhi", h, re.I):
        for k, v in WORDS.findall(h[max(0, m.start() - 2500):m.start() + 2500]):
            found[(k, mask(v))] += 1
    print("page data near the name:")
    for (k, v), n in found.most_common(45):
        print("   ", k, "=", v, f"x{n}")
finally:
    c.close()
print("=== end", c.stats)
