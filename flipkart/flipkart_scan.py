"""Run one Flipkart Minutes scan pass, then exit.

Usage:
  python flipkart/flipkart_scan.py                # scan all 64 sources + discovered subcategories
  python flipkart/flipkart_scan.py "Ghee" "Milk"  # quick test for matching categories
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "shared"))
import telegram_keys  # noqa: E402

telegram_keys.load_dotenv()

import flipkart  # noqa: E402


def main() -> None:
    only = sys.argv[1:] or None
    ck = flipkart.load_cookie()
    lat, lon = flipkart.location()
    pin = flipkart.pincode()
    if not ck and not (lat and lon):
        flipkart.slog.error("fk_no_location", why="set FK_LAT/FK_LON (or BLINKIT_LAT/BLINKIT_LON) in .env, or FLIPKART_COOKIE")
        sys.exit(2)
    flipkart.slog.info("start", worker="flipkart", mode=flipkart.MODE, use_browser=flipkart.USE_BROWSER,
                       workers=flipkart.WORKERS, max_pages=flipkart.MAX_PAGES, discover_subs=flipkart.DISCOVER_SUBS,
                       location_set=bool(lat and lon), cookie_set=bool(ck), pincode_set=bool(pin),
                       only=",".join(only) if only else "all")
    db = flipkart.db_open(os.getenv("FK_DB_PATH", flipkart.DB_PATH))
    try:
        stats = flipkart.run_once(db, only=only)
    finally:
        db.close()
    print("worker=flipkart " + " ".join(f"{k}={v}" for k, v in stats.items()))
    if not stats.get("items") or stats.get("blocked"):
        sys.exit(1)


if __name__ == "__main__":
    main()
