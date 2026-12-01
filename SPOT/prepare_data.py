"""Verify the team's CSVs and prepare inputs for the web service."""

import argparse
import csv
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from spot import csv_rows, dong_code, observation_time, population_value

AGE_FIELDS = tuple(f"{sex}{age}" for sex in ("M", "F") for age in (10, 15, 20, 25))


def read_areas(count_path, facility_path):
    counts = {}
    for source, row in csv_rows(count_path, "행정동코드_8", "행정동명", "시설수"):
        code = dong_code(row["행정동코드_8"], source)
        count = int(row["시설수"])
        if code in counts or count < 0 or not row["행정동명"]:
            raise ValueError(f"{source} 행정동 이름, 코드와 시설 수를 확인해 주세요.")
        counts[code] = (row["행정동명"], count)
    if not counts:
        raise ValueError("시설 집계표가 비어 있습니다.")

    found = Counter()
    ids = set()
    district_names = {}
    for source, row in csv_rows(facility_path, "상가업소번호", "행정동코드_8", "시군구명"):
        code = dong_code(row["행정동코드_8"], source)
        facility_id = row["상가업소번호"]
        district = row["시군구명"]
        if not facility_id or facility_id in ids or code not in counts or not district:
            raise ValueError(f"{source} 시설 ID 중복, 빈 값 또는 미매칭 동이 있습니다.")
        ids.add(facility_id)
        found[code] += 1
        if district_names.setdefault(code[:5], district) != district:
            raise ValueError(f"{source} 같은 코드에 자치구 이름이 여러 개 있습니다.")

    areas = {}
    for code, (name, count) in sorted(counts.items()):
        if count != found[code]:
            raise ValueError(f"{code} 최종 시설 목록과 동별 집계표의 시설 수가 다릅니다.")
        if code[:5] not in district_names:
            raise ValueError(f"{code} 자치구 이름을 확인할 수 없습니다.")
        areas[code] = (name, district_names[code[:5]], count)
    return areas


def write_population(raw_dir, known_areas, selected_areas, output):
    files = sorted(raw_dir.rglob("seoul_population_*_raw.csv"))
    if not files:
        raise ValueError(f"{raw_dir}에 생활인구 원본 CSV가 없습니다.")

    seen_dates = set()
    matched_codes = set()
    selected_rows = suppressed_rows = 0
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("date", "hour", "dong_code", "population"))
        for path in files:
            day = datetime.strptime(path.name.split("_")[2], "%Y%m%d").date()
            if day in seen_dates:
                raise ValueError(f"{path}과 관측일이 같은 원본 파일이 있습니다.")
            seen_dates.add(day)
            seen = set()
            for source, row in csv_rows(path, "YMD", "TT", "H_DNG_CD", *AGE_FIELDS):
                if row["YMD"] != day.strftime("%Y%m%d"):
                    raise ValueError(f"{source} 파일명과 관측일이 다릅니다.")
                code = dong_code(row["H_DNG_CD"], source)
                _, hour = observation_time({"date": day.isoformat(), "hour": row["TT"]}, source)
                key = (code, hour)
                if key in seen or code not in known_areas:
                    raise ValueError(f"{source} 동·시간 중복 또는 미매칭 동: {code}")
                seen.add(key)
                matched_codes.add(code)
                if code not in selected_areas:
                    continue
                ages = [population_value(row[field], source) for field in AGE_FIELDS]
                suppressed = None in ages
                writer.writerow((day.isoformat(), hour, code, "*" if suppressed else sum(ages)))
                selected_rows += 1
                suppressed_rows += suppressed
            if not seen:
                raise ValueError(f"{path}에 관측행이 없습니다.")

    if not selected_rows or selected_areas.keys() - matched_codes:
        raise ValueError("조회 범위에 생활인구 행과 매칭되지 않는 동이 있습니다.")
    return {
        "start_date": min(seen_dates).isoformat(),
        "end_date": max(seen_dates).isoformat(),
        "days": len(seen_dates),
        "observations": selected_rows,
        "suppressed_observations": suppressed_rows,
        "numeric_observations": selected_rows - suppressed_rows,
    }


def prepare(raw_dir, count_path, facility_path, output, district_prefix=None):
    areas = read_areas(count_path, facility_path)
    selected = {code: area for code, area in areas.items()
                if district_prefix is None or code.startswith(district_prefix)}
    if not selected:
        raise ValueError("선택한 자치구 코드의 행정동이 없습니다.")
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as staging:
        staging = Path(staging)
        report = write_population(raw_dir, areas, selected, staging / "population.csv")
        with (staging / "areas.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("dong_code", "dong_name", "district", "facility_count"))
            writer.writerows((code, *area) for code, area in selected.items())
        report.update({
            "matched_dongs": len(selected),
            "unmatched_dongs": 0,
            "facilities": sum(area[2] for area in selected.values()),
            "zero_facility_dongs": sum(area[2] == 0 for area in selected.values()),
        })
        (staging / "verification.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )
        for entry in staging.iterdir():
            entry.replace(output / entry.name)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--facility-counts", type=Path, required=True)
    parser.add_argument("--facility-list", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("data/full"))
    parser.add_argument("--district-prefix", help="서울 5자리 자치구 코드. 예: 종로구 11110")
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(
            args.raw_dir, args.facility_counts, args.facility_list,
            args.output, args.district_prefix,
        ), ensure_ascii=False, indent=2))
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"입력 오류: {error}\n")
