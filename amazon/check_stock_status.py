"""Read-only: how product pages and category lists show stock for a few known products. Sends no alerts, touches no
database. Logs are public: prints only counts, statuses and short stock phrases, never the store or address."""
import collections
import re

import amazon

ITEMS = {"B0HRZJM7QW": "Secret Santa (user: sold out)", "B0BP21BPYM": "Strawberry (blank, buyable)",
         "B07BG5GZP2": "Potato (IN_STOCK)", "B0GY91BGGZ": "Amul Mango Mania (blank)",
         "B09FTM6KKF": "Ooty Carrot (blank)", "B0D6Y9ZTQN": "Presto 5 L (blank)"}
PHRASES = ["out of stock", "currently unavailable", "sold out", "notify me", "add to cart", "add-to-cart", "addtocart",
           "in stock", "out_of_stock", "in_stock", "left in stock", "captcha", "ap/signin"]
store = amazon.AmazonNow()
store.find_store()
for asin, name in ITEMS.items():
    store._slot()
    r = store._get(f"{amazon.ORIGIN}/tez/browse/product/{asin}", params={"qcbrand": store.brand_id},
                   follow_redirects=True)
    t = r.text.replace("&quot;", '"').replace('\\"', '"')
    low = t.lower()
    print(f"\n=== {name} {asin}: http {r.status_code}, {len(t)} chars, asin on page {t.count(asin)}x")
    print("  phrases:", {p: low.count(p) for p in PHRASES if p in low})
    print("  availability values:", collections.Counter(re.findall(
        r'"availability"\s*:\s*(null|\{[^{}]{0,250}\})', t)).most_common(4))
    print("  other flags:", collections.Counter(re.findall(
        r'"((?:is|in|can|has|out)\w*(?:stock|avail|cart|buyable)\w*"\s*:\s*(?:true|false|null|"[A-Z_]{1,30}"))', t,
        re.I)).most_common(8))
hits = {}
for node in amazon.SEED_NODES[57:] + sorted(store.home_nodes - set(amazon.SEED_NODES))[:15]:
    d = store.get_json("/tez/browse/category", {"nodeId": node, "brandId": store.brand_id, "offset": 0})
    for p in amazon._products(d):
        if p.get("asin") == "B0HRZJM7QW":
            hits[node] = p.get("availability")
print("\nSecret Santa in category lists:", hits or "not listed")
store.close()
print("=== end")
