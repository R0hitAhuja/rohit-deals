"""Is a bad patch limited to one machine? (25 Dec 2026, user: "yes, build the second-machine test")

When Amazon answers a scan with 503s or blank lists, the scan starts the workflow amazon-second-machine.yml once. That
runs this on another machine, with the same cookie, while the scan is still waiting: the home page, then up to two of the
lists that came back blank, as the scanner asks, in real Chrome, and as the scanner asks again. No alerts, no database.

    fine here            -> the limit is per machine: splitting the scan over workers would help
    only chrome works    -> Amazon turns the plain client away: the scan should use Chrome
    unwell here too      -> Amazon or the account: neither would help
    recovered meanwhile  -> no answer this time

Logs are public: only statuses and counts are printed, never the cookie or the store."""
import json
import os
import subprocess
import sys
import urllib.parse as up
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "shared"))
import telegram_keys  # noqa: E402

telegram_keys.load_dotenv()

import amazon  # noqa: E402

WORKFLOW = "amazon-second-machine.yml"


def ask(store, path: str, params: dict | None = None):
    """(status, reply) of one request; status 0 = no answer."""
    store._slot()
    try:
        r = store._get(amazon.ORIGIN + path, params=params, follow_redirects=params is None)
        return r.status_code, r
    except amazon.httpx.HTTPError:
        return 0, None


def params_for(node: str, brand: str) -> dict:
    return {"nodeId": node, "brandId": brand, "offset": 0, "subCatTree": "true", "percolateCatTree": "true"}


def count(text: str) -> int:
    try:
        return len(amazon._products(json.loads(text).get("data") or {}))
    except (ValueError, AttributeError):
        return 0


def by_plain(store, nodes, brand) -> list[tuple[int, int]]:
    """[(status, products)] as the scanner asks."""
    out = []
    for n in nodes:
        status, r = ask(store, "/tez/browse/category", params_for(n, brand))
        out.append((status, count(r.text) if status == 200 else 0))
    return out


def by_chrome(store, nodes, brand) -> list[tuple[int, int]]:
    """The same from inside a real Chrome page with the same cookie."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True,
                              args=["--no-sandbox", "--disable-blink-features=AutomationControlled"])
        try:
            ctx = b.new_context(locale="en-IN", timezone_id="Asia/Kolkata", user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
                f"Chrome/{b.version.split('.')[0]}.0.0.0 Safari/537.36"))
            ctx.add_cookies([{"name": k, "value": v, "domain": ".amazon.in", "path": "/", "secure": True}
                             for k, v in store.jar.items()])
            page = ctx.new_page()
            page.goto(amazon.ORIGIN + "/tez/browse/home", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(2000)
            out = []
            for n in nodes:
                status, text = page.evaluate(
                    "async u => { try { const r = await fetch(u, {credentials: 'include'}); return [r.status, await r.text()] }"
                    " catch (e) { return [0, ''] } }", "/tez/browse/category?" + up.urlencode(params_for(n, brand)))
                out.append((status, count(text) if status == 200 else 0))
                page.wait_for_timeout(600)
            return out
        finally:
            b.close()


def check(store, nodes: list[str], chrome=by_chrome) -> str:
    """The lists as the scanner asks, then in Chrome, then as the scanner asks again (Amazon may recover meanwhile)."""
    status, r = ask(store, "/tez/browse/home")
    ids = amazon.QCBRAND_RE.findall(r.text) if r is not None else []
    amazon.slog.info("az_second_home", status=status, store_found=bool(ids))
    if not ids:
        verdict = "unwell here too" if status == 0 or status >= 500 or status == 429 else "no store (sign-in or bot check?)"
        amazon.slog.info("az_second_result", verdict=verdict)
        return verdict
    brand = max(set(ids), key=ids.count)
    nodes = nodes[:2] or [amazon.SEED_NODES[0]]
    good = {}
    for way, read in (("plain", by_plain), ("chrome", chrome), ("plain_again", by_plain)):
        try:
            got = read(store, nodes, brand)
        except Exception as e:  # the type only: a message could hold an address
            amazon.slog.warn("az_second_failed", way=way, error=type(e).__name__)
            continue
        good[way] = all(n for _, n in got)
        for node, (status, n) in zip(nodes, got):
            amazon.slog.info("az_second_list", way=way, node=node, status=status, products=n)
    if good.get("plain"):
        verdict = "fine here"  # per machine
    elif good.get("plain_again"):
        verdict = "recovered meanwhile"
    elif good.get("chrome"):
        verdict = "only chrome works"
    else:
        verdict = "unwell here too"
    amazon.slog.info("az_second_result", verdict=verdict)
    return verdict


def start(nodes: list[str]) -> bool:
    """Called by a scan in a bad patch: start the check on another machine. Never gets in the scan's way."""
    if os.getenv("AZ_SECOND_MACHINE") != "on":
        return False
    try:
        r = subprocess.run(["gh", "workflow", "run", WORKFLOW, "--ref", "main", "-f", "nodes=" + " ".join(nodes[:2])],
                           capture_output=True, timeout=20)
        ok = r.returncode == 0
    except Exception:
        ok = False
    (amazon.slog.info if ok else amazon.slog.warn)("az_second_started", ok=ok, nodes=",".join(nodes[:2]) or "none")
    return ok


if __name__ == "__main__":
    if not amazon.COOKIE:
        sys.exit("AZ_COOKIE is not set")
    s = amazon.AmazonNow()
    try:
        check(s, [n for n in os.getenv("NODES", "").split() if n.isdigit()])
    finally:
        s.close()
