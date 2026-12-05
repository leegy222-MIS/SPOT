import os
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from spot import Population, csv_rows, dong_code, observation_time, population_value, scoped_code

DEFAULT_DATA = Path(__file__).resolve().parent / "data" / "sample" / "jongno"


DAY_TYPES = {"all": "전체", "weekday": "평일", "weekend": "주말"}


def check_day_type(day_type):
    if day_type not in DAY_TYPES:
        raise ValueError("요일 구분은 전체, 평일, 주말 중에서 선택해 주세요.")


def day_matches(day, day_type):
    """평일은 월~금, 주말은 토·일이다. 공휴일은 따로 구분하지 않는다."""
    if day_type == "weekday":
        return day.weekday() < 5
    if day_type == "weekend":
        return day.weekday() >= 5
    return True


def read_points(path, areas):
    """행정동별 지도 핀 좌표를 읽는다. 파일이 없으면 핀 없이 동작한다."""
    points = {}
    if not path.is_file():
        return points
    for source, row in csv_rows(path, "dong_code", "longitude", "latitude"):
        code = dong_code(row["dong_code"], source)
        try:
            longitude, latitude = float(row["longitude"]), float(row["latitude"])
        except ValueError as error:
            raise ValueError(f"{source} 좌표가 숫자가 아닙니다.") from error
        if not (124 <= longitude <= 132 and 33 <= latitude <= 39):
            raise ValueError(f"{source} 대한민국 범위를 벗어난 좌표입니다.")
        if code in areas:
            points[code] = (longitude, latitude)
    return points


def zero_facility_candidates(rows, limit=10):
    """경쟁시설이 0곳인 동을 평균 생활인구가 많은 순으로 돌려준다.

    시설 0곳인 동은 점수와 순위를 계산하지 않으므로, 인구 규모만으로 후보를 살펴보게 한다.
    숫자로 확인된 생활인구가 없는 동은 제외하고, 동점이면 행정동 코드 순이다.
    """
    found = [row for row in rows if row["facility_count"] == 0 and row["mean_population"] is not None]
    found.sort(key=lambda row: (-row["mean_population"], row["dong_code"]))
    return found[:limit]


@dataclass(frozen=True)
class Area:
    name: str
    district: str
    facilities: int


class Analysis:
    def __init__(self, folder=None):
        if folder is None:
            folder = Path(os.getenv("SPOT_DATA_DIR") or DEFAULT_DATA)
        self.areas = {}
        for source, row in csv_rows(
            folder / "areas.csv", "dong_code", "dong_name", "district", "facility_count",
        ):
            code = dong_code(row["dong_code"], source)
            count = int(row["facility_count"])
            if code in self.areas or count < 0 or not row["dong_name"] or not row["district"]:
                raise ValueError(f"{source} 행정동 입력값 오류")
            self.areas[code] = Area(row["dong_name"], row["district"], count)
        self.districts = sorted({area.district for area in self.areas.values()})
        self.points = read_points(folder / "dong_points.csv", self.areas)

        self.observations = defaultdict(dict)
        for source, row in csv_rows(folder / "population.csv", "date", "hour", "dong_code", "population"):
            code = scoped_code(row["dong_code"], self.areas, source)
            day, hour = observation_time(row, source)
            group = self.observations[(day, hour)]
            if code in group:
                raise ValueError(f"{source} 중복 생활인구 관측행")
            group[code] = population_value(row["population"], source)
        if not self.observations:
            raise ValueError("생활인구 관측행이 없습니다.")
        self.first_day = min(day for day, _ in self.observations)
        self.last_day = max(day for day, _ in self.observations)
        self.is_sample = folder.resolve() == DEFAULT_DATA.resolve()

    def options(self):
        return {
            "districts": self.districts,
            "start_date": self.first_day.isoformat(),
            "end_date": self.last_day.isoformat(),
            "is_sample": self.is_sample,
        }

    def validate_period(self, start, end):
        if not self.first_day <= start <= end <= self.last_day:
            raise ValueError("분석 기간이 데이터 날짜 범위를 벗어났거나 순서가 바뀌었습니다.")

    def compare(self, district, start, end, start_hour, end_hour, min_population, day_type="all"):
        if district and district not in self.districts:
            raise ValueError("제공되는 자치구를 선택해 주세요.")
        self.validate_period(start, end)
        check_day_type(day_type)
        if start_hour > end_hour:
            raise ValueError("시작 시각은 종료 시각보다 늦을 수 없습니다.")
        stats = {code: Population() for code, area in self.areas.items()
                 if not district or area.district == district}
        for (day, hour), group in self.observations.items():
            if start <= day <= end and start_hour <= hour <= end_hour and day_matches(day, day_type):
                for code in stats.keys() & group.keys():
                    stats[code].add(group[code])

        scores = []
        for code, population in stats.items():
            if not population.numeric and not population.suppressed:
                continue
            average = population.mean()
            if min_population and (average is None or average < min_population):
                continue
            area = self.areas[code]
            if average is None or area.facilities == 0:
                score = None
            else:
                score = average / area.facilities
            scores.append((score, code, average, area, population))
        scores.sort(key=lambda item: (item[0] is None, -(item[0] or Decimal(0)), item[1]))
        return [
            {
                "rank": rank if score is not None else None,
                "dong_code": code,
                "dong_name": area.name,
                "district": area.district,
                "longitude": self.points.get(code, (None, None))[0],
                "latitude": self.points.get(code, (None, None))[1],
                "mean_population": None if average is None else float(round(average, 2)),
                "facility_count": area.facilities,
                "score": None if score is None else float(round(score, 2)),
                "valid_observations": population.numeric,
                "suppressed_observations": population.suppressed,
            }
            for rank, (score, code, average, area, population) in enumerate(scores, 1)
        ]

    def hourly_ranks(self, codes, district, start, end, day_type="all"):
        """선택한 동의 순위를 00~23시 각 시각에 대해 계산한다.

        시각 하나(start_hour=end_hour)로 compare()를 호출한 결과와 같은 순위를 돌려준다.
        순위는 현재 조회 범위(district)에서 시설이 1곳 이상인 동끼리 매긴다.
        """
        if not 1 <= len(codes) <= 2 or len(set(codes)) != len(codes):
            raise ValueError("서로 다른 행정동을 한 곳 또는 두 곳 선택해 주세요.")
        if any(code not in self.areas for code in codes):
            raise ValueError("분석 데이터에 있는 행정동 코드를 선택해 주세요.")
        rows = []
        for hour in range(24):
            ranked = self.compare(district, start, end, hour, hour, 0, day_type)
            total = sum(1 for row in ranked if row["rank"] is not None)
            by_code = {row["dong_code"]: row for row in ranked}
            for code in codes:
                row = by_code.get(code)
                rows.append({
                    "dong_code": code,
                    "hour": hour,
                    "rank": None if row is None else row["rank"],
                    "ranked_total": total,
                    "mean_population": None if row is None else row["mean_population"],
                    "score": None if row is None else row["score"],
                })
        return rows

    def hourly(self, codes, start, end, day_type="all"):
        self.validate_period(start, end)
        check_day_type(day_type)
        if not 1 <= len(codes) <= 2 or len(set(codes)) != len(codes):
            raise ValueError("서로 다른 행정동을 한 곳 또는 두 곳 선택해 주세요.")
        if any(code not in self.areas for code in codes):
            raise ValueError("분석 데이터에 있는 행정동 코드를 선택해 주세요.")

        stats = {code: [Population() for _ in range(24)] for code in codes}
        for (day, hour), group in self.observations.items():
            if start <= day <= end and day_matches(day, day_type):
                for code in codes:
                    if code in group:
                        stats[code][hour].add(group[code])
        rows = []
        for code, hourly_stats in stats.items():
            for hour, population in enumerate(hourly_stats):
                average = population.mean()
                rows.append({
                    "dong_code": code,
                    "hour": hour,
                    "mean_population": None if average is None else float(round(average, 2)),
                    "valid_observations": population.numeric,
                    "suppressed_observations": population.suppressed,
                })
        return rows
