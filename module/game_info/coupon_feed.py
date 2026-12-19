"""Collect global-server coupon codes from the official STOVE announcements.

The community site (page.onstove.com/epicseven/global) is a single-page app. The text of
each post comes from the same public API the page uses, so no login is needed.
Records are cached in ``config/coupon_feed.json`` (user data, never overwritten by updates)
and merged with ``data/redeem_codes.json`` by :func:`module.game_info.redeem_codes.load_redeem_codes`.
"""

import html
import json
import os
import re
import tempfile
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FEED_PATH = ROOT / "config" / "coupon_feed.json"
API = "https://api.onstove.com/cwms/"
CHANNEL_SEQ = 126
VIEW_URL = "https://page.onstove.com/epicseven/global/view/"
# General News, Developer Notes, Events and Merurin's Mailbox (the developer mail with coupons).
BOARDS = (146440, 988, 985, 987)
MAILBOX = 146440
UNFILTERED = (988, MAILBOX)  # Events and the developer mail: look at every official post
CHECK_INTERVAL = 6 * 3600
MAX_AGE = timedelta(days=200)
MAX_ARTICLES = 12  # per board, newest first
HEADERS = {
    "User-Agent": "Mozilla/5.0 AutoEpicSeven-EN",
    "Origin": "https://page.onstove.com",
    "X-Nation": "EN",
    "X-Lang": "en",
    "X-Device-Type": "P01",
}
_CODE = re.compile(r"Coupon Code\s*[:：]?\s*([A-Za-z0-9][A-Za-z0-9_\-]{3,39})(?![A-Za-z0-9_\-])(.{0,500})", re.S)
_DATE = re.compile(r"(?<![\d/])(\d{1,2})\s*/\s*(\d{1,2})\s*(?:\([A-Za-z]+\))?\s*(\d{1,2}:\d{2})?")
_PERIOD = re.compile(r"Period\s*[:：]?\s*(.{0,160}?UTC)", re.S | re.I)
UTC = timezone.utc
_NOT_CODES = {"rewards", "reward", "period", "details", "information", "redemption", "registration"}


def article_text(content: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", content or ""))).strip()


def parse_codes(text: str, created: datetime) -> list[dict]:
    """Coupon codes with their UTC expiry, from the text of one announcement."""
    found = []
    for match in _CODE.finditer(text):
        code, tail = match.group(1), match.group(2)
        if code.lower() in _NOT_CODES:
            continue
        period = _PERIOD.search(tail)
        if not period:
            continue
        dates = _DATE.findall(period.group(1))
        if not dates:
            continue
        month, day, clock = dates[-1]
        hour, minute = (int(part) for part in (clock or "23:59").split(":"))
        try:
            expires = datetime(created.year, int(month), int(day), hour, minute, tzinfo=UTC)
            if expires < created - timedelta(days=2):
                expires = expires.replace(year=created.year + 1)
        except ValueError:
            continue
        found.append({"code": code, "expires_at": expires.isoformat()})
    return found


def _get(path: str, timeout: float) -> dict:
    request = urllib.request.Request(API + path, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.load(response)
    if data.get("code") != 0:
        raise ValueError(f"STOVE API: {data.get('message')}")
    return data["value"]


def _listing(board: int, timeout: float) -> list[dict]:
    value = _get(f"v3.0/article_group/BOARD/{board}/article/list?page=1&size=30", timeout)
    rows = value["list"] if isinstance(value, dict) else [a for group in value for a in group["list"]]
    return [row for row in rows if row.get("user_info", {}).get("manager_yn") == "Y"]


def read_state(path: Path | None = None) -> dict:
    path = path or FEED_PATH
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_state(state: dict, path: Path | None = None) -> None:
    path = path or FEED_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def feed_records(path: Path | None = None) -> list[dict]:
    """Cached records in the ``redeem_codes.json`` schema."""
    records = []
    for article_id, article in (read_state(path).get("articles") or {}).items():
        if not isinstance(article, dict):
            continue
        for entry in article.get("codes", []):
            if isinstance(entry, dict) and entry.get("code") and entry.get("expires_at"):
                records.append({
                    "code": entry["code"], "server": "OVERSEA", "source": VIEW_URL + str(article_id),
                    "published_at": article.get("published_at"), "expires_at": entry["expires_at"],
                })
    return records


def refresh(*, force=False, now=time.time, get=_get, listing=_listing, path: Path | None = None,
            timeout: float = 15, log=print) -> str:
    """Fetch new announcements. Returns ``skipped``, ``failed`` or ``ok``."""
    path = path or FEED_PATH
    state = read_state(path)
    if not force and now() - float(state.get("checked_at", 0) or 0) < CHECK_INTERVAL:
        return "skipped"
    articles = dict(state.get("articles") or {})
    try:
        for board in BOARDS:
            fetched = 0
            for row in listing(board, timeout):
                article_id = str(row["article_id"])
                created = datetime.fromtimestamp(row["create_datetime"] / 1000, UTC)
                if article_id in articles or datetime.now(UTC) - created > MAX_AGE:
                    continue
                title = str(row.get("title", ""))
                if board not in UNFILTERED and not re.search(r"coupon|code|gift|reward", title, re.I):
                    continue
                if fetched >= MAX_ARTICLES:
                    break
                fetched += 1
                content = get(f"v3.0/article?article_id={article_id}", timeout)["content"]
                articles[article_id] = {
                    "title": title[:120], "published_at": created.isoformat(),
                    "codes": parse_codes(article_text(content), created),
                }
    except Exception as exc:
        log(f"Could not read the STOVE announcements: {exc}")
        return "failed"
    cutoff = (datetime.now(UTC) - MAX_AGE).isoformat()
    articles = {key: value for key, value in articles.items() if str(value.get("published_at", "")) >= cutoff}
    write_state({"checked_at": now(), "articles": articles}, path)
    new = sum(len(value["codes"]) for key, value in articles.items() if key not in (state.get("articles") or {}))
    log(f"STOVE announcements checked: {new} new coupon code(s)")
    return "ok"
