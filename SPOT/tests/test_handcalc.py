"""손계산 예시와 건수 검증표를 서울 전체 배포 데이터로 다시 확인한다.

실행: SPOT 폴더에서 `python -m unittest discover tests`
"""
import shutil
import sys
import tempfile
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


class DayTypes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analysis = Analysis(SEOUL)
        cls.first, cls.last = cls.analysis.first_day, cls.analysis.last_day

    def one(self, day_type, hour=18, code=ICHWA):
        rows = self.analysis.compare(None, self.first, self.last, hour, hour, 0, day_type)
        return rows, next(r for r in rows if r["dong_code"] == code)

    def test_default_is_all_days(self):
        explicit = self.analysis.compare(None, self.first, self.last, 18, 18, 0, "all")
        default = self.analysis.compare(None, self.first, self.last, 18, 18, 0)
        self.assertEqual(explicit, default)

    def test_28_days_split_into_20_weekdays_and_8_weekend_days(self):
        _, all_days = self.one("all")
        _, weekday = self.one("weekday")
        _, weekend = self.one("weekend")
        self.assertEqual(all_days["valid_observations"], 28)
        self.assertEqual(weekday["valid_observations"], 20)
        self.assertEqual(weekend["valid_observations"], 8)

    def test_weekday_and_weekend_means_recombine_to_the_overall_mean(self):
        for hour in (3, 12, 18):
            _, all_days = self.one("all", hour)
            _, weekday = self.one("weekday", hour)
            _, weekend = self.one("weekend", hour)
            combined = (weekday["mean_population"] * 20 + weekend["mean_population"] * 8) / 28
            # 표시값이 소수 둘째 자리 반올림이라 0.01명 이내 차이는 허용한다.
            self.assertAlmostEqual(combined, all_days["mean_population"], delta=0.02)

    def test_ichwa_ranks_differ_by_day_type(self):
        full_day = {t: self.analysis.compare(None, self.first, self.last, 0, 23, 0, t) for t in ("weekday", "weekend")}
        rank = {t: next(r for r in rows if r["dong_code"] == ICHWA)["rank"] for t, rows in full_day.items()}
        self.assertEqual(rank, {"weekday": 17, "weekend": 49})

    def test_hourly_and_ranks_accept_day_type(self):
        rows = self.analysis.hourly([ICHWA], self.first, self.last, "weekend")
        self.assertTrue(all(r["valid_observations"] <= 8 for r in rows))
        ranks = self.analysis.hourly_ranks([ICHWA], "", self.first, self.last, "weekend")
        self.assertEqual(len(ranks), 24)

    def test_invalid_day_type_is_rejected(self):
        with self.assertRaises(ValueError):
            self.analysis.compare(None, self.first, self.last, 0, 23, 0, "holiday")
        with self.assertRaises(ValueError):
            self.analysis.hourly([ICHWA], self.first, self.last, "holiday")

    def test_period_without_that_day_type_returns_no_rows(self):
        # 2026-10-26은 월요일이라 주말이 없다.
        monday = self.first.replace(day=26)
        rows = self.analysis.compare(None, monday, monday, 0, 23, 0, "weekend")
        self.assertEqual(rows, [])


class DongPoints(unittest.TestCase):
    SAMPLE = ROOT / "data" / "sample" / "jongno"

    def test_every_seoul_dong_has_a_point_inside_seoul(self):
        analysis = Analysis(SEOUL)
        rows = analysis.compare(None, analysis.first_day, analysis.last_day, 0, 23, 0)
        self.assertEqual(len(rows), 427)
        self.assertTrue(all(r["longitude"] is not None and r["latitude"] is not None for r in rows))
        self.assertTrue(all(126.7 < r["longitude"] < 127.3 and 37.4 < r["latitude"] < 37.75 for r in rows))

    def test_known_point_is_in_the_right_district_area(self):
        analysis = Analysis(SEOUL)
        rows = analysis.compare("용산구", analysis.first_day, analysis.last_day, 0, 23, 0)
        hangang = next(r for r in rows if r["dong_name"] == "한강로동")
        self.assertAlmostEqual(hangang["longitude"], 126.96755, places=4)
        self.assertAlmostEqual(hangang["latitude"], 37.52925, places=4)

    def test_jongno_sample_has_all_17_points(self):
        analysis = Analysis(self.SAMPLE)
        rows = analysis.compare(None, analysis.first_day, analysis.last_day, 0, 23, 0)
        self.assertEqual(len(rows), 17)
        self.assertTrue(all(r["longitude"] is not None for r in rows))

    def _copy_sample(self, tmp, keep_points):
        for name in ("areas.csv", "population.csv"):
            shutil.copy(self.SAMPLE / name, tmp / name)
        if keep_points:
            shutil.copy(self.SAMPLE / "dong_points.csv", tmp / "dong_points.csv")

    def test_missing_points_file_means_no_pins_not_an_error(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            self._copy_sample(tmp, keep_points=False)
            analysis = Analysis(tmp)
            rows = analysis.compare(None, analysis.first_day, analysis.last_day, 0, 23, 0)
            self.assertEqual(len(rows), 17)
            self.assertTrue(all(r["longitude"] is None and r["latitude"] is None for r in rows))

    def test_bad_coordinates_are_rejected(self):
        for bad in ("abc", "10.0"):
            with tempfile.TemporaryDirectory() as folder:
                tmp = Path(folder)
                self._copy_sample(tmp, keep_points=True)
                lines = (tmp / "dong_points.csv").read_text(encoding="utf-8").splitlines()
                first = lines[1].split(",")
                first[3] = bad
                lines[1] = ",".join(first)
                (tmp / "dong_points.csv").write_text("\n".join(lines), encoding="utf-8")
                with self.assertRaises(ValueError):
                    Analysis(tmp)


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
