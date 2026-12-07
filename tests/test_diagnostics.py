import os
import time
import unittest

from helpers import TempDirs
import common
import journal
import run_day


def ticket(tid, asset="ETH", status="open", shares=10.0, filled=0.0, limit=0.5, cancel_in=3600, **kw):
    t = {"id": tid, "strategy": "S3", "slug": tid, "asset": asset, "outcome": "YES", "status": status,
         "shares": shares, "filled_shares": filled, "fill_cost": filled * limit, "limit_price": limit,
         "cancel_at_epoch": time.time() + cancel_in}
    t.update(kw)
    return t


class Diagnostics(unittest.TestCase):
    def test_exposure_split_held_vs_pending_and_total_unchanged(self):
        with TempDirs():
            d = common.DIRS["tickets"]
            # 持有：全部成交
            common.write_json(os.path.join(d, "a.json"), ticket("a", "BTC", "filled", 10, 10, 0.4))
            # 未成交掛單
            common.write_json(os.path.join(d, "b.json"), ticket("b", "BTC", "open", 20, 0, 0.5))
            # 部分成交：持有 + 剩餘掛單
            common.write_json(os.path.join(d, "c.json"), ticket("c", "ETH", "partial", 10, 4, 0.5))
            exp, _ = run_day.exposure_and_pnl({})
            self.assertAlmostEqual(exp["held_by_asset"]["BTC"], 4.0)
            self.assertAlmostEqual(exp["pending_by_asset"]["BTC"], 10.0)
            self.assertAlmostEqual(exp["by_asset_barrier"]["BTC"], 14.0)
            self.assertAlmostEqual(exp["held_by_asset"]["ETH"], 2.0)
            self.assertAlmostEqual(exp["pending_by_asset"]["ETH"], 3.0)
            for a in ("BTC", "ETH"):
                self.assertAlmostEqual(exp["held_by_asset"][a] + exp["pending_by_asset"][a],
                                       exp["by_asset_barrier"][a])
            lines = run_day.exposure_breakdown_lines(exp)
            self.assertTrue(any("BTC：持有 4.00 + 未成交掛單 10.00 = 14.00" in x for x in lines), lines)

    def test_stale_pending_flagged(self):
        with TempDirs():
            common.write_json(os.path.join(common.DIRS["tickets"], "s.json"),
                              ticket("s", "ETH", "open", 10, 0, 0.5, cancel_in=-60))
            exp, _ = run_day.exposure_and_pnl({})
            self.assertEqual([x[0] for x in exp["stale_pending"]], ["s"])
            self.assertTrue(any("已過撤單時間" in x for x in run_day.exposure_breakdown_lines(exp)))

    def test_breakdown_handles_default_exposure(self):
        self.assertEqual(run_day.exposure_breakdown_lines({}), [])

    def _journal(self, days):
        rows = [{"date_taipei": d, "strategy": "S3", "market_slug": "m"} for d in days]
        journal.save(rows)

    def test_missing_prev_day_warns(self):
        with TempDirs():
            self._journal(["2026-11-22", "2026-11-23", "2026-11-25"])
            w = run_day.missing_prev_day_warning("2026-11-25")
            self.assertIsNotNone(w)
            self.assertIn("2026-11-24", w)
            self.assertIn("2026-11-23", w)

    def test_prev_day_present_no_warning(self):
        with TempDirs():
            self._journal(["2026-11-24", "2026-11-25"])
            self.assertIsNone(run_day.missing_prev_day_warning("2026-11-25"))

    def test_empty_journal_no_warning(self):
        with TempDirs():
            self.assertIsNone(run_day.missing_prev_day_warning("2026-11-25"))


if __name__ == "__main__":
    unittest.main()
