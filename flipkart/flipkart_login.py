"""Save a Flipkart Minutes session cookie for the scanner. Run on your own PC.

Opens Chrome on flipkart.com. Set your delivery location (and open Flipkart Minutes once so the
hyperlocal store cookie is saved; sign in if Flipkart asks), then press Enter here. The cookies are
saved to ~/.flipkart/cookie.txt and tested live against the Rome API:
  python flipkart/flipkart_login.py                            -> saves to ~/.flipkart/cookie.txt
  python flipkart/flipkart_login.py --github OWNER/REPO        -> also uploads FLIPKART_COOKIE secret (gh CLI)
  python flipkart/flipkart_login.py --saved --github OWNER/REPO -> checks saved cookie & uploads it
Cookie values are never printed.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "shared"))
import telegram_keys  # noqa: E402

telegram_keys.load_dotenv()

import flipkart  # noqa: E402


def upload(repo: str, cookie: str) -> None:
    r = subprocess.run(["gh", "secret", "set", "FLIPKART_COOKIE", "-R", repo], input=cookie, text=True, capture_output=True)
    print("GitHub secret FLIPKART_COOKIE " + ("updated." if r.returncode == 0 else f"NOT updated: {r.stderr.strip()[:200]}"))


def check(cookie: str) -> bool:
    pin = flipkart.pincode()
    client = flipkart.FlipkartClient(pin=pin, cookie=cookie)
    try:
        sample = next((s for s in flipkart.SOURCES if "Ghee and Oils" in s["name"]), flipkart.SOURCES[0])
        prods, subs, pages = flipkart.fetch_source(client, sample, max_pages=1)
    except flipkart.Blocked as e:
        print(f"Check failed: {e}")
        return False
    finally:
        client.close()
    print(f"Check: {sample['name']} returned {len(prods)} products ({len(subs)} subcategories discovered, pincode={client.pincode or 'from-cookie'}).")
    if not prods:
        print("  No products returned. Make sure Flipkart Minutes delivers to your location and was opened once before pressing Enter.")
        return False
    return True


def main() -> None:
    repo = sys.argv[sys.argv.index("--github") + 1] if "--github" in sys.argv else None
    cf = flipkart.cookie_file()
    if "--saved" in sys.argv:
        if not (repo and cf.is_file()):
            sys.exit(f"Needs --github OWNER/REPO and a saved cookie at {cf}")
        cookie = cf.read_text(encoding="utf-8").strip()
        if check(cookie):
            upload(repo, cookie)
        else:
            print("Not sent to GitHub: check failed. Run without --saved to capture again.")
        return
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            tempfile.mkdtemp(prefix="flipkart_login_"), channel="chrome", headless=False,
            args=["--disable-blink-features=AutomationControlled"],
            user_agent=flipkart.UA, viewport={"width": 1280, "height": 900})
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://www.flipkart.com/flipkart-minutes-store?marketplace=HYPERLOCAL", wait_until="domcontentloaded", timeout=60000)
        input("Chrome is open on Flipkart Minutes.\n"
              "Set your delivery location (and sign in if asked) until Minutes products load.\n"
              "Then come back here and press Enter to save... ")
        cookies = [c for c in ctx.cookies() if (c.get("domain") or "").endswith("flipkart.com")]
        ctx.close()

    cookie = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
    cf.parent.mkdir(parents=True, exist_ok=True)
    cf.write_text(cookie, encoding="utf-8")
    print(f"Saved {len(cookies)} cookies to {cf}.")
    if not check(cookie):
        print("Not sent to GitHub: check failed.")
        return
    if repo:
        upload(repo, cookie)


if __name__ == "__main__":
    main()
