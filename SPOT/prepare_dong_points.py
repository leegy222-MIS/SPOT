"""Make the map-pin coordinates (one point per 행정동) from a boundary file.

Only needed to regenerate ``dong_points.csv``; the web service just reads the CSV,
so shapely is NOT in requirements.txt. Install it first: ``pip install shapely``.

Example (boundary file: vuski/admdongkor ver20261001, see README for the link):

    python prepare_dong_points.py --boundaries HangJeongDong_ver20261001.geojson \
        --areas data/deploy/seoul/areas.csv --output data/deploy/seoul/dong_points.csv
"""

import argparse
import csv
import json
from pathlib import Path

from spot import csv_rows, dong_code

# 경계 파일의 adm_cd2는 10자리 행정동 코드이고, 앞 8자리가 이 프로젝트의 dong_code와 같다.
BOUNDARY_CODE_FIELD = "adm_cd2"


def read_areas(path):
    areas = {}
    for source, row in csv_rows(path, "dong_code", "dong_name", "district", "facility_count"):
        code = dong_code(row["dong_code"], source)
        if code in areas:
            raise ValueError(f"{source} 행정동 코드가 중복되었습니다.")
        areas[code] = row
    if not areas:
        raise ValueError(f"{path}에 행정동이 없습니다.")
    return areas


def read_points(boundaries, wanted):
    try:
        from shapely.geometry import shape
    except ImportError as error:
        raise SystemExit("shapely가 필요합니다. `pip install shapely`를 먼저 실행해 주세요.") from error

    document = json.loads(boundaries.read_text(encoding="utf-8"))
    points = {}
    for feature in document["features"]:
        code = feature["properties"][BOUNDARY_CODE_FIELD][:8]
        if code in wanted:
            if code in points:
                raise ValueError(f"경계 파일에 행정동 코드 {code}가 두 번 나옵니다.")
            # 단순 중심점은 길쭉하거나 휜 동에서 동 밖에 찍힐 수 있어, 항상 안쪽인 대표점을 쓴다.
            points[code] = shape(feature["geometry"]).representative_point()
    return points


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--boundaries", type=Path, required=True, help="행정동 경계 GeoJSON")
    parser.add_argument("--areas", type=Path, required=True, help="areas.csv (dong_code, dong_name, district, facility_count)")
    parser.add_argument("--output", type=Path, required=True, help="만들 dong_points.csv")
    args = parser.parse_args()

    areas = read_areas(args.areas)
    points = read_points(args.boundaries, set(areas))
    missing = sorted(set(areas) - set(points))
    print(f"행정동 {len(areas)}개 = 좌표 확인 {len(points)}개 + 경계 파일에 없음 {len(missing)}개")
    if missing:
        names = ", ".join(f"{code} {areas[code]['dong_name']}" for code in missing[:10])
        raise SystemExit(f"경계 파일에서 찾지 못한 행정동이 있습니다: {names}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["dong_code", "dong_name", "district", "longitude", "latitude"])
        for code in sorted(areas):
            writer.writerow([
                code, areas[code]["dong_name"], areas[code]["district"],
                f"{points[code].x:.5f}", f"{points[code].y:.5f}",
            ])
    print(f"{args.output} 저장 완료")


if __name__ == "__main__":
    main()
