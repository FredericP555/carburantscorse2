from datetime import date
import unittest
from scripts.weekly_cycle import cycle_start, select_cycle_release

class WeeklyCycleTests(unittest.TestCase):
    def item(self, stamp, num, draft=False, pre=False):
        tag = "a4c-v2-shared-" + stamp.replace("-", "").replace(":", "") + "-" + str(num)
        return dict(tagName=tag, publishedAt=stamp, isDraft=draft, isPrerelease=pre)

    def test_tuesday_watchdog_accepts_monday_release(self):
        old = self.item("2026-12-07T06:12:00Z", 1)
        monday = self.item("2026-12-14T21:48:20Z", 2)
        self.assertEqual(select_cycle_release([old, monday], date(2026,12,15)), monday["tagName"])
        self.assertEqual(select_cycle_release([old], date(2026,12,15)), "")

    def test_latest_valid_release_only(self):
        monday = self.item("2026-12-14T06:12:00Z", 1)
        late = self.item("2026-12-14T21:48:20Z", 2)
        draft = self.item("2026-12-15T05:00:00Z", 3, draft=True)
        pre = self.item("2026-12-15T05:01:00Z", 4, pre=True)
        future = self.item("2026-12-16T05:00:00Z", 5)
        self.assertEqual(select_cycle_release([future, draft, monday, pre, late], date(2026,12,15)), late["tagName"])

    def test_paris_midnight_and_year_boundary(self):
        monday_local = self.item("2026-12-27T23:10:00Z", 6)
        self.assertEqual(cycle_start(date(2027,1,1)), date(2026,12,28))
        self.assertEqual(select_cycle_release([monday_local], date(2027,1,1)), monday_local["tagName"])
        self.assertEqual(select_cycle_release([monday_local], date(2027,1,4)), "")

if __name__ == "__main__":
    unittest.main()
