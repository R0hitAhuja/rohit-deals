"""Read-only: are products listed with no stock status really in stock? Reads the lists, then the product pages of a
random sample of them. Sends no alerts, touches no database. Prints only counts, ids, titles and statuses."""
import collections
import random
import re
from concurrent.futures import ThreadPoolExecutor

import amazon

store = amazon.AmazonNow()
store.find_store()
nodes = random.sample(amazon.SEED_NODES, 45)


def listing(node):
    return amazon._products(store.get_json("/tez/browse/category", {"nodeId": node, "brandId": store.brand_id,
                                                                    "offset": 0}))


def page_status(p):
    store._slot()
    r = store._get(f"{amazon.ORIGIN}/tez/browse/product/{p['asin']}", params={"qcbrand": store.brand_id},
                   follow_redirects=True)
    if r.status_code != 200:
        return f"http {r.status_code}"
    t = r.text.replace("&quot;", '"').replace('\\"', '"')
    m = re.search(r'"availability"\s*:\s*(null|\{[^{}]{0,250}\})', t)
    kind = re.search(r'"type"\s*:\s*"(\w+)"', m.group(1)) if m else None
    return kind.group(1) if kind else "null" if m else "no field"


with ThreadPoolExecutor(4) as ex:
    prods = {p["asin"]: p for page in ex.map(listing, nodes) for p in page if p.get("asin")}
    listed = collections.Counter(str((p.get("availability") or {}).get("type")) for p in prods.values())
    blank = [p for p in prods.values() if not p.get("availability")]
    sample = random.sample(blank, min(80, len(blank)))
    got = list(ex.map(page_status, sample))
store.close()
print("=== lists:", dict(listed))
print(f"product pages of {len(sample)} blank ones:", dict(collections.Counter(got)))
for p, s in zip(sample, got):
    if s != "IN_STOCK":
        print("  ", s, p["asin"], (p.get("title") or "")[:60])
print("=== end")
