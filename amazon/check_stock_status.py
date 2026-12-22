"""Read-only: compares the fields of products with and without a stock status. Sends no alerts, touches no database.
Prints only counts, field names and true/false values (logs are public)."""
import collections

import amazon

store = amazon.AmazonNow()
store.find_store()
n, filled, cart, seen = collections.Counter(), {}, {}, set()
for node in amazon.SEED_NODES[:45]:  # first page of each, about 25 s
    d = store.get_json("/tez/browse/category", {"nodeId": node, "brandId": store.brand_id, "offset": 0})
    for p in amazon._products(d):
        if p.get("asin") in seen:
            continue
        seen.add(p.get("asin"))
        t = str((p.get("availability") or {}).get("type"))
        n[t] += 1
        filled.setdefault(t, collections.Counter()).update(k for k, v in p.items() if v not in (None, "", [], {}))
        c = p.get("canAddToCart")
        if isinstance(c, dict):
            c = ",".join(f"{k}={v if isinstance(v, bool) else type(v).__name__}" for k, v in sorted(c.items()))
        elif not isinstance(c, (bool, type(None))):
            c = type(c).__name__
        cart.setdefault(t, collections.Counter())[str(c)] += 1
store.close()
for t in n:
    print(f"\n{t}: {n[t]} products | canAddToCart: {dict(cart[t])}")
fields = sorted({k for c in filled.values() for k in c})
print("\nshare of products with the field filled:")
for k in fields:
    print(f"  {k}: " + " | ".join(f"{t} {filled[t][k] / n[t]:.0%}" for t in n))
