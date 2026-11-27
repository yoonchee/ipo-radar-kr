"""Following up a GO alert whose offering was later withdrawn.

The filing-list rule itself (newest 철회신고서 vs newest 신고서) is tested in
test_limits.WithdrawalTest. This covers what happens after: which alerted
deals get a follow-up, and how their calendar events are rewritten.

    python3 -m unittest discover tests
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from ipo_radar import calendar_sync, dart  # noqa: E402
import run  # noqa: E402

# The shape Google returns: folded lines, extra properties, a VALARM with its
# own DESCRIPTION that must not be touched.
EVENT = "\r\n".join([
    "BEGIN:VCALENDAR", "VERSION:2.0",
    "BEGIN:VEVENT",
    "UID:ipo-radar-9999-cheongyak",
    "DTSTAMP:20261120T000000Z",
    "SEQUENCE:1",
    "SUMMARY:공모주 청약 — 가나다",
    "DESCRIPTION:🟢 GO (score 6) — 공모주 레이더\\n\\n청약 마지막 날입니다.\\n확정공모가",
    "    20\\,000원",
    "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:This is an event reminder",
    "TRIGGER:-PT0M", "END:VALARM",
    "END:VEVENT", "END:VCALENDAR", ""])


def unfold(ics):
    return ics.replace("\r\n ", "").replace("\r\n", "\n")


class WithdrawnIcsTest(unittest.TestCase):
    def test_retitled_and_noted(self):
        out = unfold(calendar_sync.withdrawn_ics(EVENT, "2026-11-26"))
        self.assertIn("\nSUMMARY:[철회] 공모주 청약 — 가나다\n", out)
        self.assertIn("DESCRIPTION:⚫ 공모 철회 — DART 철회신고서 2026-11-26.", out)
        # The original description survives, its folded tail included.
        self.assertIn("청약 마지막 날입니다.\\n확정공모가   20\\,000원", out)
        self.assertIn("\nDESCRIPTION:This is an event reminder\n", out)
        self.assertIn("\nTRIGGER:-PT0M\n", out)
        self.assertIn("\nSEQUENCE:1\n", out)

    def test_lines_stay_folded(self):
        out = calendar_sync.withdrawn_ics(EVENT, "2026-11-26")
        self.assertTrue(all(len(l.encode("utf-8")) <= 75 for l in out.split("\r\n")))

    def test_idempotent(self):
        once = calendar_sync.withdrawn_ics(EVENT, "2026-11-26")
        twice = calendar_sync.withdrawn_ics(once, "2026-11-26")
        strip = lambda s: [l for l in unfold(s).split("\n") if not l.startswith("DTSTAMP")]
        self.assertEqual(strip(once), strip(twice))


class WithdrawnGosTest(unittest.TestCase):
    def setUp(self):
        self.asked = []
        self.saved = dart.withdrawal

        def fake(deal, key):
            self.asked.append(deal["name"])
            return ("2026-11-26", None) if deal["name"] == "철회됨" else (None, None)
        dart.withdrawal = fake

    def tearDown(self):
        dart.withdrawal = self.saved

    @staticmethod
    def go(name, end="2026-11-30", **kw):
        e = {"verdict": "GO", "name": name, "notified": "2026-11-20",
             "deal": {"name": name, "subscription_start": "2026-11-27", "subscription_end": end,
                      "listing_date": None}}
        e.update(kw)
        return e

    def test_on_screen_uses_this_runs_check(self):
        results = [{"rec": {"no": "1", "name": "가", "withdrawn": "2026-11-26"}}]
        out = run.withdrawn_gos(results, {"1": self.go("가")}, "2026-11-27", "k")
        self.assertEqual([(no, day) for no, _, day in out], [("1", "2026-11-26")])
        self.assertEqual(self.asked, [])

    def test_dropped_by_38_is_asked_on_dart(self):
        # 에이엔에이치스트럭쳐: off 38's schedule the day after its 철회신고서.
        seen = {"1": self.go("철회됨"), "2": self.go("멀쩡함")}
        out = run.withdrawn_gos([], seen, "2026-11-27", "k")
        self.assertEqual([no for no, _, _ in out], ["1"])
        self.assertEqual(out[0][1]["notified"], "2026-11-20")

    def test_past_and_unrecorded_deals_are_not_asked(self):
        seen = {"1": self.go("철회됨", end="2026-11-01"),
                "2": {"verdict": "GO", "name": "옛날"},          # alerted before "deal" was kept
                "3": {"verdict": "WATCH", "name": "철회됨"}}
        self.assertEqual(run.withdrawn_gos([], seen, "2026-11-27", "k"), [])
        self.assertEqual(self.asked, [])

    def test_already_followed_up_comes_back_without_a_request(self):
        # So a calendar write that failed after the email landed is retried.
        seen = {"1": self.go("철회됨", withdrawn="2026-11-26")}
        out = run.withdrawn_gos([], seen, "2026-11-27", "k")
        self.assertEqual([(no, day) for no, _, day in out], [("1", "2026-11-26")])
        self.assertEqual(self.asked, [])


if __name__ == "__main__":
    unittest.main()
