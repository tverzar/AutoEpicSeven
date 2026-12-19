"""Offline checks for reading global coupon codes from the official announcements."""

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from module.game_info import coupon_feed as feed
from module.game_info import redeem_codes

MAIL = ("Developer's Special Mail Coupon 1. Coupon Code: E7_12PSYKE10 2. Period: 12/2 (Wed) 10:30 - "
        "2/11 (Thu) 02:59 UTC * Delivered to your in-game mailbox 3. Eligible target: All Heirs.")
EVENT = ("Coupon Code: EPICWITHCZN Coupon Redemption Period: 9/17 (Thu) after the maintenance - "
         "10/29 (Thu) 02:59 UTC Rewards - Covenant Bookmark x 15")
CREATED = datetime(2026, 12, 2, 11, 0, tzinfo=timezone.utc)


class ParseTests(unittest.TestCase):
    def test_developer_mail_and_event_formats(self):
        self.assertEqual(
            [{"code": "E7_12PSYKE10", "expires_at": "2027-02-11T02:59:00+00:00"}], feed.parse_codes(MAIL, CREATED))
        sept = datetime(2026, 9, 17, tzinfo=timezone.utc)
        self.assertEqual(
            [{"code": "EPICWITHCZN", "expires_at": "2026-10-29T02:59:00+00:00"}], feed.parse_codes(EVENT, sept))

    def test_text_without_a_code_or_period_is_ignored(self):
        self.assertEqual([], feed.parse_codes("Coupon Code: Rewards Period: 1/2 10:00 UTC", CREATED))
        self.assertEqual([], feed.parse_codes("Coupon Code: ABCDEF1 no dates here", CREATED))
        self.assertEqual([], feed.parse_codes("Welcome back Heirs", CREATED))

    def test_html_is_reduced_to_text(self):
        self.assertEqual("a b & c", feed.article_text("<p>a</p><p>b&nbsp;&amp;<br> c</p>").replace("\xa0", " "))


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "feed.json"
        self.created = int(datetime.now(timezone.utc).timestamp() * 1000)
        self.calls = []

    def listing(self, board, timeout):
        row = {"article_id": "77", "create_datetime": self.created, "title": "Mail", "user_info": {"manager_yn": "Y"}}
        return [row] if board == feed.MAILBOX else []

    def get(self, url, timeout):
        self.calls.append(url)
        return {"content": f"<p>{MAIL}</p>"}

    def run_refresh(self, **kwargs):
        return feed.refresh(get=self.get, listing=self.listing, path=self.path, log=lambda text: None, **kwargs)

    def test_new_codes_are_cached_and_not_fetched_twice(self):
        self.assertEqual("ok", self.run_refresh(force=True))
        records = feed.feed_records(self.path)
        self.assertEqual(["E7_12PSYKE10"], [r["code"] for r in records])
        self.assertEqual(feed.VIEW_URL + "77", records[0]["source"])
        self.assertEqual("OVERSEA", records[0]["server"])
        self.assertEqual("ok", self.run_refresh(force=True))
        self.assertEqual(1, len(self.calls))

    def test_check_is_throttled(self):
        self.run_refresh(force=True)
        self.assertEqual("skipped", self.run_refresh())

    def test_network_failure_keeps_the_cache(self):
        self.run_refresh(force=True)

        def broken(*args):
            raise OSError("offline")

        self.assertEqual("failed", feed.refresh(force=True, listing=broken, path=self.path, log=lambda text: None))
        self.assertEqual(1, len(feed.feed_records(self.path)))

    def test_cached_codes_appear_in_the_public_list(self):
        self.run_refresh(force=True)
        empty = Path(tempfile.mkdtemp()) / "codes.json"
        empty.write_text(json.dumps({"codes": []}), encoding="utf-8")
        now = datetime(2026, 12, 20, tzinfo=timezone.utc)
        with patch.object(redeem_codes, "REDEEM_CODES_PATH", empty), patch.object(feed, "FEED_PATH", self.path):
            codes = redeem_codes.load_redeem_codes(empty, now=now)
            expired = redeem_codes.load_redeem_codes(empty, now=datetime(2027, 3, 1, tzinfo=timezone.utc))
        self.assertEqual([("E7_12PSYKE10", "OVERSEA")], [(c.code, c.server) for c in codes])
        self.assertEqual((), expired)
        # An explicit file never merges the live cache.
        with patch.object(feed, "FEED_PATH", self.path):
            self.assertEqual((), redeem_codes.load_redeem_codes(empty, now=now))


if __name__ == "__main__":
    unittest.main()
