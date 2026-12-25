"""Is a bad patch limited to one machine? (25 Dec 2026, user: "yes, build the second-machine test")

When Amazon answers a scan with 503s or blank lists, the scan starts the workflow amazon-second-machine.yml once. That
runs this on another machine, with the same cookie, while the scan is still waiting: the home page once, then up to two
of the lists that came back blank, once each. No retries, no alerts, no database.

    products here, blank there  -> the limit is per machine: splitting the scan over workers would help
    503 or blank here too       -> Amazon or the account: it would not

Logs are public: only statuses and counts are printed, never the cookie or the store."""
import subprocess
import sys
import os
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


def check(store, nodes: list[str]) -> str:
    status, r = ask(store, "/tez/browse/home")
    ids = amazon.QCBRAND_RE.findall(r.text) if r is not None else []
    amazon.slog.info("az_second_home", status=status, store_found=bool(ids))
    if not ids:
        verdict = "unwell here too" if status == 0 or status >= 500 or status == 429 else "no store (sign-in or bot check?)"
        amazon.slog.info("az_second_result", verdict=verdict, lists_read=0)
        return verdict
    brand, good = max(set(ids), key=ids.count), 0
    nodes = nodes[:2] or [amazon.SEED_NODES[0]]
    for node in nodes:
        status, r = ask(store, "/tez/browse/category", {"nodeId": node, "brandId": brand, "offset": 0,
                                                        "subCatTree": "true", "percolateCatTree": "true"})
        try:
            n = len(amazon._products(r.json().get("data") or {})) if status == 200 else 0
        except (ValueError, AttributeError):
            n = 0
        good += bool(n)
        amazon.slog.info("az_second_list", node=node, status=status, products=n)
    verdict = "fine here" if good == len(nodes) else "partly fine here" if good else "unwell here too"
    amazon.slog.info("az_second_result", verdict=verdict, lists_read=good)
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
