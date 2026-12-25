"""The sale pages Instamart's home screen links to (25 Dec 2026, user: "yes add home screen sale pages").

Some products are in no category list, so the nine category workers never see them. This worker reads the home screen,
opens each sale page (campaign) and product collection it links to, and handles only products that the category lists do
not already give. The links are read afresh every pass, so new sales are picked up by themselves."""
import re
import time
import urllib.parse as up

import instamart
import rules
from instamart import ORIGIN, Throttled, slog

WORKER = "sales"
SALE_CAT = "Sale pages"
SALE_PCT = 85.0            # for a product whose own type has no bar in thresholds.json
EVERYDAY_PCT = 70.0        # food, drinks and personal care: Instamart's type names differ from its section names
EVERYDAY = re.compile(r"chip|namkeen|snack|biscuit|cookie|cake|chocolate|sweet|ice cream|noodle|pasta|soda|mixer|drink|juice|"
                      r"tea\b|coffee|milk|dairy|bread|egg|vegetable|fruit|rice|atta|flour|dal|pulse|oil|ghee|masala|spice|sauce|"
                      r"spread|cereal|dry ?fruit|nuts|shampoo|conditioner|hair (?:care|oil|removal)|soap|shower|body wash|"
                      r"face|skin|shav|oral|tooth|deodorant|detergent|cleaner", re.I)
LISTED_S = 3 * 24 * 3600   # a category list gave it this recently: that worker alerts on it, so it is left alone here
HOME_PAGES = 6
PAGE_CAP = 8
MAX_S = 9 * 60
RETRY_WAIT_S = 30


def links(data) -> list[tuple[str, str]]:
    """[("campaign", layoutId) | ("collection", collectionId)] in a reply, campaigns first."""
    out: dict = {}

    def walk(o):
        if isinstance(o, dict):
            for x in o.values():
                walk(x)
        elif isinstance(o, list):
            for x in o:
                walk(x)
        elif isinstance(o, str) and ("layoutId" in o or "collectionId" in o):  # some links are URL-encoded
            for kind, key in (("campaign", "layoutId"), ("collection", "collectionId")):
                for i in re.findall(rf"\b{key}=(\d+)", up.unquote(o)):
                    out[(kind, i)] = None

    walk(data)
    return sorted(out, key=lambda k: k[0] != "campaign")


def _bars() -> tuple[dict, dict]:
    """({(cat, sub): bar}, {sub: strictest bar of that name})."""
    exact, by_sub = {}, {}
    for wd in rules.DATA["workers"].values():
        for cat, subs in wd["categories"].items():
            for s, t in subs.items():
                exact[rules.norm(cat), rules.norm(s)] = float(t)
                by_sub[rules.norm(s)] = max(float(t), by_sub.get(rules.norm(s), 0))
    return exact, by_sub


EXACT, BY_SUB = _bars()


def bar(it: dict, row=None) -> float:
    """Its bar in the category list it was last in, else the bar for its own type, else 70 (everyday) or 85."""
    if row and (rules.norm(row[0]), rules.norm(row[1])) in EXACT:
        return EXACT[rules.norm(row[0]), rules.norm(row[1])]
    for t in (it.get("kind"), it.get("kind2")):
        if rules.norm(t or "") in BY_SUB:
            return BY_SUB[rules.norm(t)]
    return EVERYDAY_PCT if EVERYDAY.search(it.get("kind") or "") else SALE_PCT


def fetch_sales(db, client, sid: str, on_item=None, report: dict | None = None, clock=time.time) -> dict:
    start, items, found, listed = clock(), {}, {}, set()
    q = f"&storeId={sid}&primaryStoreId={sid}&secondaryStoreId="

    def take(data) -> int:
        got = instamart.parse_items(data, sid)
        fresh = 0
        for k, it in got.items():
            if k in items or k in listed:
                continue
            fresh += 1
            row = db.execute("SELECT cat, sub, last_seen FROM items WHERE spin=?", (k,)).fetchone()
            if row and row[0] != SALE_CAT and start - (row[2] or 0) < LISTED_S:
                listed.add(k)
                continue
            it["thr"] = bar(it, row if row and row[0] != SALE_CAT else None)
            it["cat"], it["sub"] = SALE_CAT, it.get("kind") or ""
            items[k] = it
            if on_item:
                on_item(it)
        return fresh

    def after(data, off) -> str | None:
        """Where the next page starts, or None."""
        nxt = instamart.next_page(data)
        po = (data.get("data") or {}).get("pageOffset") if isinstance(data.get("data"), dict) else None
        no = nxt[0] if nxt else (po or {}).get("nextOffset")
        return None if no in (None, "") or str(no) == str(off) else str(no)

    def read(kind, i) -> bool:
        path, key = ("campaign/listing/v2", "layoutId") if kind == "campaign" else ("collection/v2", "collectionId")
        off = "0"
        for n in range(PAGE_CAP):
            d = client.call("GET", f"{ORIGIN}/api/instamart/{path}?{key}={i}&offset={off}{q}")
            if not d:
                return False
            for link in links(d):
                found.setdefault(link, None)
            fresh = take(d)
            off = after(d, off)
            if not fresh or off is None:
                break
        return True

    missed, done, home_ok = [], set(), 0
    try:
        off = "0"
        for _ in range(HOME_PAGES):
            d = client.call("GET", f"{ORIGIN}/api/instamart/home/v2?offset={off}&clientId=INSTAMART-APP{q}")
            if not d:
                break
            home_ok += 1
            for link in links(d):
                found.setdefault(link, None)
            take(d)
            off = after(d, off)
            if off is None:
                break
        todo = sorted(found, key=lambda k: k[0] != "campaign")  # links on sale pages themselves are only counted
        if report is not None:
            report["categories_total"] = len(todo)
        for link in todo:
            if clock() - start > MAX_S:
                break
            if report is not None:
                report["category_no"] = report.get("category_no", 0) + 1
            done.add(link)
            if not read(*link):
                missed.append(link)
        if missed and clock() - start < MAX_S - RETRY_WAIT_S:
            client.sleep(RETRY_WAIT_S)
            again, missed = missed, []
            for link in again:
                if clock() - start > MAX_S or not read(*link):
                    missed.append(link)
    except Throttled as e:  # keep what was read; the next pass is half an hour away
        slog.warn("im_sales_stopped", reason=str(e))
        todo = list(found)
    left = len(missed) + sum(1 for x in todo if x not in done)
    slog.info("im_sales_done", home_pages=home_ok, sale_pages=len(todo), unread=left, only_here=len(items),
              already_listed=len(listed), linked_deeper=len(found) - len(todo), secs=round(clock() - start))
    if not home_ok:
        slog.warn("im_sales_no_home", why="the home screen gave no reply: no sale pages this pass")
    if report is not None:
        report.update(sale_pages=len(todo), sale_pages_unread=left, already_listed=len(listed))
    return items
