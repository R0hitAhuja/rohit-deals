"""Read-only: prints one product with a stock status and one without, as Amazon returns them. Sends no alerts, touches
no database. Logs are public: only the fields in SHOW are printed in full, the rest as <type>."""
import json

import amazon

SHOW = {"asin", "title", "packSize", "availability", "buyingPrice", "listPrice", "savings", "canAddToCart",
        "expiryDate", "deliveryInfo", "crazyDeal", "dealBadge"}
WANT = {"B07BG5GZP2": "Fresh Potato", "B0BP21BPYM": "Fresh Strawberry"}
store = amazon.AmazonNow()
store.find_store()
found = {}
for node in ("204869793031", "204869810031"):
    for off in range(6):
        d = store.get_json("/tez/browse/category", {"nodeId": node, "brandId": store.brand_id, "offset": off})
        page = amazon._products(d)
        found.update({p["asin"]: p for p in page if p.get("asin") in WANT})
        if not page or len(found) == len(WANT):
            break
store.close()
for asin, name in WANT.items():
    p = found.get(asin)
    print(f"\n=== {name}: {'not listed' if p is None else ''}")
    if p:
        print(json.dumps({k: v if k in SHOW or v is None else f"<{type(v).__name__}, {'filled' if v else 'empty'}>"
                          for k, v in sorted(p.items())}, ensure_ascii=False, indent=1))
print("=== end")
