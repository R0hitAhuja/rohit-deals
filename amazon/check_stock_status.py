"""Read-only: counts the raw stock statuses Amazon Now returns. Sends no alerts, touches no database.
Prints only ids, titles, statuses and field names (logs are public).
Run from the repo folder:  python amazon/check_stock_status.py"""
import collections

import amazon

store = amazon.AmazonNow()
store.find_store()
types, sample, seen, by_cat, keys = collections.Counter(), {}, set(), {}, {}
for node in amazon.SEED_NODES:  # first page of each top-level category, ~85 requests, about a minute
    d = store.get_json("/tez/browse/category", {"nodeId": node, "brandId": store.brand_id, "offset": 0,
                                                  "subCatTree": "true", "percolateCatTree": "true"})
    title = ((d.get("categoryTree") or [{}])[0].get("title") or node).strip()
    for p in amazon._products(d):
        if p.get("asin") in seen:
            continue
        seen.add(p.get("asin"))
        a = p.get("availability") or {}
        t = str(a.get("type"))
        types[t] += 1
        by_cat.setdefault(title, collections.Counter())[t] += 1
        keys.setdefault(t, collections.Counter()).update(p.keys())
        sample.setdefault(t, []).append((p.get("asin"), (p.get("title") or "")[:60], a))
store.close()
for t, n in types.most_common():
    print(f"\n{t}: {n} products")
    for asin, title, a in sample[t][:5]:
        print("  ", asin, "|", title, "|", "fields:", ",".join(sorted(a)))
    print("   product fields:", ", ".join(f"{k}:{c}" for k, c in sorted(keys[t].items())))
print()
for title, c in sorted(by_cat.items()):
    print(title, dict(c))
