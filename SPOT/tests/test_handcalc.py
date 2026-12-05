"""손계산 예시와 건수 검증표를 서울 전체 배포 데이터로 다시 확인한다.

실행: SPOT 폴더에서 `python -m unittest discover tests`
"""
import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis import Analysis  # noqa: E402

SEOUL = ROOT / "data" / "deploy" / "seoul"
ICHWA = "11110640"


class HandCalculation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analysis = Analysis(SEOUL)
        cls.first, cls.last = cls.analysis.first_day, cls.analysis.last_day

    def row(self, hour, code=ICHWA):
        rows = self.analysis.compare(None, self.first, self.last, hour, hour, 0)
        return rows, next(r for r in rows if r["dong_code"] == code)

    def test_ichwa_18h_matches_hand_calculation(self):
        rows, row = self.row(18)
        self.assertEqual(row["dong_name"], "이화동")
        self.assertEqual(row["mean_population"], 16127.52)
        self.assertEqual(row["facility_count"], 3)
        # 16,127.52 ÷ 3 = 5,375.84
        self.assertEqual(round(Decimal("16127.52") / 3, 2), Decimal("5375.84"))
        self.assertEqual(row["score"], 5375.84)
        self.assertEqual(row["rank"], 9)

    def test_ichwa_rank_rises_from_12h_to_18h(self):
        _, noon = self.row(12)
        _, evening = self.row(18)
        self.assertEqual(noon["rank"], 15)
        self.assertEqual(evening["rank"], 9)

    def test_only_areas_with_facilities_are_ranked(self):
        rows, _ = self.row(18)
        ranked = [r for r in rows if r["rank"] is not None]
        unranked = [r for r in rows if r["rank"] is None]
        self.assertEqual(len(ranked), 392)
        self.assertEqual(len(unranked), 35)
        self.assertTrue(all(r["facility_count"] == 0 for r in unranked))


class CountVerification(unittest.TestCase):
    def test_counts_match_verification_table(self):
        analysis = Analysis(SEOUL)
        facilities = sum(a.facilities for a in analysis.areas.values())
        with_facility = sum(1 for a in analysis.areas.values() if a.facilities)
        self.assertEqual(len(analysis.areas), 427)
        self.assertEqual(facilities, 2589)
        self.assertEqual(with_facility, 392)
        self.assertEqual(len(analysis.areas) - with_facility, 35)


if __name__ == "__main__":
    unittest.main()
