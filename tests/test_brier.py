"""brier.py：S2 的停用條件不是 Brier（DESK_RULES），報表備註不得把 S2 寫成觸發停用規則；write_summary 寫檔。"""
import os
import shutil
import tempfile
import unittest
from unittest import mock

import brier
from common import DIRS


def row(strategy, bd, bm):
    return {"date_taipei": "2026-12-01", "strategy": strategy, "decision": "NO_EDGE",
            "result": "1", "brier_desk": str(bd), "brier_market": str(bm), "pnl": ""}


class BrierNoteTest(unittest.TestCase):
    def notes(self, rows):
        return {r["strategy"]: r["note"] for r in brier.summarize(rows)}

    def test_s2_note_does_not_claim_brier_disable(self):
        rows = [row("S2", 0.2, 0.1) for _ in range(30)]
        note = self.notes(rows)["S2"]
        self.assertNotIn("觸發停用規則", note)
        self.assertIn("S2 停用條件不是 Brier", note)

    def test_s1_s3_still_flag_brier_disable(self):
        rows = [row("S1", 0.2, 0.1) for _ in range(30)] + [row("S3", 0.05, 0.1) for _ in range(30)]
        n = self.notes(rows)
        self.assertIn("觸發停用規則（S1/S3）", n["S1"])
        self.assertEqual(n["S3"], "desk 優於市場")

    def test_small_sample(self):
        self.assertIn("樣本不足", self.notes([row("S2", 0.2, 0.1)])["S2"])

    def test_write_summary_writes_file(self):
        tmp = tempfile.mkdtemp()
        try:
            with mock.patch.dict(DIRS, {"journal": tmp}), \
                    mock.patch.object(brier.journal, "load", lambda: [row("S3", 0.1, 0.1)]):
                text = brier.write_summary()
            with open(os.path.join(tmp, "brier_all.md"), encoding="utf-8") as f:
                self.assertEqual(f.read(), text)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
