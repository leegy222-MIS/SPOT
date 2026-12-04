import argparse
import csv
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory


SAMPLE = Path(__file__).resolve().parent / "data" / "sample"
RESULT_COLUMNS = (
    "dong_code", "dong_name", "mean_population", "numeric_observations",
    "suppressed_observations", "facility_count", "score", "rank",
)


@dataclass
class Population:
    total: Decimal = Decimal(0)
    numeric: int = 0
    suppressed: int = 0

    def add(self, value):
        if value is None:
            self.suppressed += 1
        else:
            self.total += value
            self.numeric += 1

    def mean(self):
        return self.total / self.numeric if self.numeric else None


def csv_rows(path, *columns):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        headers = reader.fieldnames or []
        missing = set(columns) - set(headers)
        if missing or len(headers) != len(set(headers)):
            raise ValueError(f"{path} 필수 헤더 확인: {', '.join(columns)}")
        for row in reader:
            source = f"{path}:{reader.line_num}"
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{source} 헤더와 열 개수가 일치하지 않습니다.")
            yield source, {key: row[key].strip() for key in columns}


def dong_code(value, source):
    if re.fullmatch(r"[0-9]{8}(00)?", value):
        return value[:8]
    raise ValueError(f"{source} 행정동 코드 형식 오류: {value!r}")


def read_dongs(path):
    dongs = {}
    for source, row in csv_rows(path, "dong_code", "dong_name"):
        code = dong_code(row["dong_code"], source)
        if code in dongs or not row["dong_name"]:
            raise ValueError(f"{source} 중복 행정동 코드 또는 빈 행정동 이름: {code}")
        dongs[code] = row["dong_name"]
    if not dongs:
        raise ValueError(f"{path} 분석 대상 행정동이 없습니다.")
    return dongs


def scoped_code(value, dongs, source):
    code = dong_code(value, source)
    if code not in dongs:
        raise ValueError(f"{source} 행정동 목록에 없는 코드: {code}")
    return code


def observation_time(row, source):
    try:
        day = date.fromisoformat(row["date"])
        hour = int(row["hour"])
        if not 0 <= hour <= 23:
            raise ValueError
    except ValueError as error:
        raise ValueError(f"{source} 관측일 또는 시간 오류: {row['date']} {row['hour']}") from error
    return day, hour


def population_value(value, source):
    if value == "*":
        return None
    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise ValueError(f"{source} 생활인구 형식 오류: {value!r}") from error
    if not number.is_finite() or number < 0:
        raise ValueError(f"{source} 생활인구는 0 이상의 유한한 수여야 합니다.")
    return number


def read_population(path, dongs):
    population = {code: Population() for code in dongs}
    seen = set()
    days = set()
    hours = set()
    for source, row in csv_rows(path, "date", "hour", "dong_code", "population"):
        code = scoped_code(row["dong_code"], dongs, source)
        day, hour = observation_time(row, source)
        key = (day, hour, code)
        if key in seen:
            raise ValueError(f"{source} 날짜·시간·행정동이 같은 중복 관측: {day} {hour:02d}시 {code}")
        seen.add(key)
        days.add(day)
        hours.add(hour)
        population[code].add(population_value(row["population"], source))
    if not seen:
        raise ValueError(f"{path} 생활인구 관측이 없습니다.")
    return population, {
        "rows": len(seen),
        "numeric": sum(stats.numeric for stats in population.values()),
        "suppressed": sum(stats.suppressed for stats in population.values()),
        "start_date": min(days).isoformat(),
        "end_date": max(days).isoformat(),
        "observed_days": len(days),
        "hours": sorted(hours),
    }


def read_facilities(path, dongs):
    counts = Counter()
    seen = {}
    excluded = duplicates = 0
    for source, row in csv_rows(path, "facility_id", "dong_code", "decision"):
        code = scoped_code(row["dong_code"], dongs, source)
        facility_id, decision = row["facility_id"], row["decision"]
        if not facility_id or decision not in {"include", "exclude"}:
            raise ValueError(f"{source} 시설 ID와 include/exclude 판정이 필요합니다.")
        record = (code, decision)
        if facility_id in seen:
            if seen[facility_id] != record:
                raise ValueError(f"{source} 동일 시설 ID의 행정동 또는 판정이 다릅니다: {facility_id}")
            duplicates += 1
            continue
        seen[facility_id] = record
        if decision == "exclude":
            excluded += 1
        else:
            counts[code] += 1
    return counts, {
        "candidate_rows": len(seen) + duplicates,
        "included": sum(counts.values()),
        "excluded": excluded,
        "duplicates": duplicates,
    }


def compare_dongs(dongs, population, facilities, sample):
    rows = []
    for code, name in sorted(dongs.items()):
        stats = population[code]
        mean = stats.mean()
        count = facilities[code]
        score = mean / count if sample and mean is not None and count > 0 else None
        rows.append({
            "dong_code": code, "dong_name": name, "mean_population": mean,
            "numeric_observations": stats.numeric,
            "suppressed_observations": stats.suppressed, "facility_count": count,
            "score": score, "rank": None,
        })
    if sample:
        ranked = sorted(
            (row for row in rows if row["score"] is not None),
            key=lambda row: (-row["score"], row["dong_code"]),
        )
        for rank, row in enumerate(ranked, start=1):
            row["rank"] = rank
        rows = ranked + [row for row in rows if row["rank"] is None]
    return rows


def write_outputs(output, rows, verification):
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as temp_dir:
        ranking_path = Path(temp_dir) / "ranking.csv"
        verification_path = Path(temp_dir) / "verification.json"
        with ranking_path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=RESULT_COLUMNS)
            writer.writeheader()
            for row in rows:
                writer.writerow({
                    key: format(value, ".4f") if isinstance(value, Decimal) else value
                    for key, value in row.items()
                })
        verification_path.write_text(
            json.dumps(verification, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )
        ranking_path.replace(output / ranking_path.name)
        verification_path.replace(output / verification_path.name)


def main(argv=None):
    parser = argparse.ArgumentParser(description="S.P.O.T. 행정동별 생활인구 및 경쟁시설 비교")
    commands = parser.add_subparsers(dest="command", required=True)
    sample_command = commands.add_parser("sample", help="동봉한 가상 데이터 시연")
    sample_command.add_argument("--output", type=Path, default=Path("results/sample"))
    analysis_command = commands.add_parser("analyze", help="지정한 CSV 집계 및 검증")
    for name in ("dongs", "population", "facilities", "output"):
        analysis_command.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args(argv)
    sample = args.command == "sample"
    if sample:
        args.dongs = SAMPLE / "dongs.csv"
        args.population = SAMPLE / "population.csv"
        args.facilities = SAMPLE / "facilities.csv"

    try:
        dongs = read_dongs(args.dongs)
        population, population_audit = read_population(args.population, dongs)
        facilities, facility_audit = read_facilities(args.facilities, dongs)
        rows = compare_dongs(dongs, population, facilities, sample)
        verification = {
            "mode": args.command,
            "ranking_formula": "mean_population / (facility_count + 1)" if sample else None,
            "population": population_audit,
            "facilities": facility_audit,
            "dongs": {
                "total": len(dongs),
                "with_facilities": len(facilities),
                "zero_facilities": len(dongs) - len(facilities),
                "without_numeric_population": sum(
                    stats.numeric == 0 for stats in population.values()
                ),
                "ranked": sum(row["rank"] is not None for row in rows),
            },
        }
        write_outputs(args.output, rows, verification)
    except (OSError, ValueError, csv.Error) as error:
        print(f"실행 오류: {error}", file=sys.stderr)
        return 1

    print("시연 데이터 집계" if sample else "파일 입력 집계")
    print(
        f"생활인구 {population_audit['rows']}행 "
        f"(수치 {population_audit['numeric']}, 별표 {population_audit['suppressed']})"
    )
    print(f"시설 후보 {facility_audit['candidate_rows']}행 → 정제 {facility_audit['included']}곳")
    print(
        f"행정동 {len(dongs)}개 "
        f"(시설 집계 {len(facilities)}, 시설 0곳 {len(dongs) - len(facilities)})"
    )
    print(f"결과: {args.output / 'ranking.csv'}, {args.output / 'verification.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
