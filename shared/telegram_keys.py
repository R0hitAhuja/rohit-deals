"""Telegram settings for instamart.py on GitHub Actions.

instamart.py calls telegram_target / env_file to find the bot. They read environment variables
set from the repo's encrypted Actions secrets, so no token is ever stored in the repo.
"""
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path | None = None) -> None:
    """Populate os.environ from repo .env without overriding already-set variables (CI secrets always win)."""
    p = path or (BASE / ".env")
    if not p.is_file():
        return
    try:
        for line in p.read_text(encoding="utf-8-sig").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k:
                os.environ.setdefault(k, v)
    except OSError:
        pass


def env_file(path=None) -> dict:
    load_dotenv(Path(path) if path else None)
    return {k: os.environ[k] for k in ("IN_TELEGRAM_BOT_TOKEN", "IN_TELEGRAM_CHAT_ID") if os.environ.get(k)}


def telegram_target(cfg: dict) -> tuple[str | None, str | None, str]:
    if cfg.get("IN_TELEGRAM_BOT_TOKEN") and cfg.get("IN_TELEGRAM_CHAT_ID"):
        return cfg["IN_TELEGRAM_BOT_TOKEN"], cfg["IN_TELEGRAM_CHAT_ID"], "in bot"
    return None, None, "none"
