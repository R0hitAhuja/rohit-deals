"""Run one Amazon Now catalogue pass, then exit.

Usage: python amazon/amazon_scan.py [204924530031 ...]   (category ids limit a test run to those categories)
"""
import faulthandler
import os
import shlex
import sys
import threading
import time

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "shared"))
import telegram_keys  # noqa: E402

telegram_keys.load_dotenv()

import amazon  # noqa: E402
import second_machine  # noqa: E402

RUN_S = float(os.getenv("AZ_RUN_S", "1620"))  # quick checks end this long after the start (the job's limit is 30 min)
STALL_S = float(os.getenv("AZ_STALL_S", "600"))


def _watchdog() -> None:
    while True:
        time.sleep(30)
        idle = time.time() - amazon.LAST_PROGRESS[0]
        if idle > STALL_S:
            amazon.slog.error("az_stuck", idle_s=round(idle), why="no category finished: exiting, see trace")
            faulthandler.dump_traceback(file=sys.stderr, all_threads=True)
            sys.stderr.flush()
            os._exit(3)


def quick_until(start: float) -> float:
    """When the quick checks must be over: 2.5 min before the next half hour (the next full scan), RUN_S at most."""
    now = time.time()
    return min((now // 1800 + 1) * 1800 - 150, start + RUN_S)


def _hard_stop(at: float) -> None:
    """The database must still be saved after the quick checks (or their alerts repeat): whatever hangs, end the
    script in time. Every alert is already committed, so this loses nothing."""
    time.sleep(max(0.0, at - time.time()))
    amazon.slog.warn("az_quick_cut", why="quick checks ran over their time")
    sys.stdout.flush()
    os._exit(0)


def main() -> None:
    start = time.time()
    only = sys.argv[1:] or shlex.split(os.getenv("ONLY", "")) or None
    if not amazon.COOKIE:
        amazon.slog.error("az_no_cookie", why="set AZ_COOKIE: Amazon Now shows nothing without a session")
        sys.exit(2)
    amazon.slog.info("start", worker="amazon", alert_pct=amazon.ALERT_PCT, inflated_pct=amazon.INFLATED_PCT,
                     max_price=amazon.MAX_PRICE, mode=amazon.MODE, rps=amazon.RPS, workers=amazon.WORKERS,
                     only=",".join(only) if only else "all")
    amazon.LAST_PROGRESS[0] = time.time()
    threading.Thread(target=_watchdog, daemon=True).start()
    if not only:
        amazon.BAD_PATCH[0] = second_machine.start
    store = amazon.AmazonNow()
    db = amazon.db_open(os.getenv("AZ_DB_PATH", amazon.DB_PATH))
    try:
        stats = amazon.run_once(db, store=store, only=only, until=quick_until(start) - 30)
        if not only and stats.get("items") and not stats.get("blocked") and amazon.seeded(db):
            until = quick_until(start)
            if until > time.time():
                threading.Thread(target=_hard_stop, args=(until + 45,), daemon=True).start()
                try:
                    amazon.quick_checks(db, store, until)
                except Exception as e:  # the full scan's results must still be saved
                    amazon.slog.error("az_quick_failed", error=f"{type(e).__name__}: {str(e)[:120]}")
    finally:
        store.close()
        db.close()
    print("worker=amazon " + " ".join(f"{k}={v}" for k, v in stats.items()))
    if not stats.get("items") or stats.get("blocked"):
        sys.exit(1)  # nothing scanned or blocked: show the run as failed (and keep the old database)


if __name__ == "__main__":
    main()
