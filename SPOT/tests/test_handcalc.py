"""손계산 예시와 건수 검증표를 서울 전체 배포 데이터로 다시 확인한다.

실행: SPOT 폴더에서 `python -m unittest discover tests`
"""
import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis import Analysis, zero_facility_candidates  # noqa: E402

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


class HourlyRanks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analysis = Analysis(SEOUL)
        cls.first, cls.last = cls.analysis.first_day, cls.analysis.last_day

    def test_ichwa_hourly_ranks_match_single_hour_queries(self):
        rows = self.analysis.hourly_ranks([ICHWA], "", self.first, self.last)
        by_hour = {row["hour"]: row for row in rows}
        self.assertEqual(len(by_hour), 24)
        self.assertEqual(by_hour[12]["rank"], 15)
        self.assertEqual(by_hour[18]["rank"], 9)
        self.assertEqual(by_hour[18]["ranked_total"], 392)
        self.assertEqual(by_hour[18]["score"], 5375.84)

    def test_two_codes_and_district_scope(self):
        rows = self.analysis.hourly_ranks([ICHWA, "11110530"], "종로구", self.first, self.last)
        self.assertEqual(len(rows), 48)
        self.assertTrue(all(row["ranked_total"] <= 17 for row in rows))

    def test_area_without_facility_has_no_rank(self):
        zero = next(c for c, a in self.analysis.areas.items() if a.facilities == 0)
        rows = self.analysis.hourly_ranks([zero], "", self.first, self.last)
        self.assertTrue(all(row["rank"] is None for row in rows))

    def test_invalid_codes_are_rejected(self):
        with self.assertRaises(ValueError):
            self.analysis.hourly_ranks(["99999999"], "", self.first, self.last)
        with self.assertRaises(ValueError):
            self.analysis.hourly_ranks([ICHWA, ICHWA], "", self.first, self.last)


class ZeroFacilityCandidates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analysis = Analysis(SEOUL)
        cls.rows = cls.analysis.compare(
            None, cls.analysis.first_day, cls.analysis.last_day, 0, 23, 0,
        )

    def test_lists_only_zero_facility_areas_by_population(self):
        found = zero_facility_candidates(self.rows, limit=35)
        self.assertEqual(len(found), 35)
        self.assertTrue(all(row["facility_count"] == 0 for row in found))
        people = [row["mean_population"] for row in found]
        self.assertEqual(people, sorted(people, reverse=True))
        self.assertEqual(found[0]["dong_name"], "잠실3동")
        self.assertEqual(found[0]["mean_population"], 11866.09)

    def test_limit_and_empty_input(self):
        self.assertEqual(len(zero_facility_candidates(self.rows)), 10)
        self.assertEqual(zero_facility_candidates([]), [])

    def test_district_scope(self):
        rows = self.analysis.compare(
            "종로구", self.analysis.first_day, self.analysis.last_day, 0, 23, 0,
        )
        found = zero_facility_candidates(rows)
        self.assertTrue(all(row["district"] == "종로구" for row in found))
        self.assertEqual(found[0]["dong_name"], "숭인2동")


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
