"""Collect Seoul Open API observations for the S.P.O.T. preparation command."""

import argparse
import csv
import json
import os
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import urlopen

from dotenv import load_dotenv

from prepare_data import AGE_FIELDS
from spot import dong_code, observation_time, population_value

API_BASE = "http://openapi.seoul.go.kr:8088"
SERVICE = "Spop250mLocalResdDong"
KEY_VARIABLE = "SEOUL_OPEN_DATA_API_KEY"
PAGE_SIZE = 1000
REQUIRED_FIELDS = ("YMD", "TT", "H_DNG_CD", *AGE_FIELDS)


def request_page(api_key, day, start, end):
    date_parameter = day.strftime("%Y%m%d")
    address = f"{API_BASE}/{quote(api_key, safe='')}/json/{SERVICE}/{start}/{end}/{date_parameter}"
    try:
        with urlopen(address, timeout=25) as response:
            payload = json.load(response)
    except HTTPError as error:
        raise ValueError(f"서울시 API의 HTTP 응답 코드 {error.code}를 확인해 주세요.") from None
    except (URLError, TimeoutError, OSError):
        raise ValueError("서울시 API에 연결할 수 없습니다. 인터넷 상태를 확인한 뒤 다시 실행해 주세요.") from None
    except (ValueError, UnicodeError):
        raise ValueError("서울시 API가 읽을 수 있는 JSON 응답을 반환하지 않았습니다.") from None

    if not isinstance(payload, dict):
        raise ValueError("서울시 API의 JSON 응답 형식이 예상과 다릅니다.")
    service = payload.get(SERVICE)
    status = service.get("RESULT") if isinstance(service, dict) else payload.get("RESULT")
    code = status.get("CODE") if isinstance(status, dict) else None
    if code == "INFO-200":
        raise ValueError("해당 날짜 자료가 없습니다. 서울 열린데이터광장의 제공 날짜를 확인해 주세요.")
    if code != "INFO-000" or not isinstance(service, dict):
        # The provider's raw message and request URL can contain the credential.
        raise ValueError("서울시 API 요청이 실패했습니다. 인증키와 서비스 이용 권한을 확인해 주세요.")

    total = service.get("list_total_count")
    rows = service.get("row")
    if type(total) is not int or total <= 0 or not isinstance(rows, list):
        raise ValueError("서울시 API가 전체 건수 또는 데이터 행을 반환하지 않았습니다.")
    return total, rows


def collect_day(api_key, day):
    expected, batch = request_page(api_key, day, 1, PAGE_SIZE)
    start = 1
    date_value = day.strftime("%Y%m%d")
    rows = []
    seen = set()
    while True:
        expected_on_page = min(PAGE_SIZE, expected - start + 1)
        if len(batch) != expected_on_page:
            raise ValueError("서울시 API가 반환한 행 수가 요청한 페이지 범위와 다릅니다.")
        for item in batch:
            if not isinstance(item, dict) or any(item.get(field) is None for field in REQUIRED_FIELDS):
                raise ValueError("서울시 API 응답에 날짜·시각·행정동 코드 또는 연령별 생활인구가 빠졌습니다.")
            row = {field: str(value).strip() if value is not None else "" for field, value in item.items()}
            if row["YMD"] != date_value:
                raise ValueError("요청 날짜와 서울시 API의 관측 날짜가 일치하지 않습니다.")
            source = "서울시 API 응답"
            _, hour = observation_time({"date": day.isoformat(), "hour": row["TT"]}, source)
            code = dong_code(row["H_DNG_CD"], source)
            for field in AGE_FIELDS:
                population_value(row[field], source)
            if (hour, code) in seen:
                raise ValueError("같은 날짜·시각·행정동의 생활인구가 중복 응답됐습니다.")
            seen.add((hour, code))
            rows.append(row)

        if len(rows) == expected:
            return rows
        start += PAGE_SIZE
        total, batch = request_page(api_key, day, start, min(start + PAGE_SIZE - 1, expected))
        if total != expected:
            raise ValueError("서울시 API의 전체 건수가 페이지 조회 중 바뀌었습니다. 다시 실행해 주세요.")


def save_rows(path, rows):
    with TemporaryDirectory(dir=path.parent) as staging:
        temporary = Path(staging) / path.name
        with temporary.open("w", encoding="utf-8-sig", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
        temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-date", type=date.fromisoformat, required=True, help="관측 시작일 YYYY-MM-DD")
    parser.add_argument("--end-date", type=date.fromisoformat, help="관측 종료일 YYYY-MM-DD. 기본값은 시작일")
    parser.add_argument("--output", type=Path, default=Path("input/raw"))
    args = parser.parse_args()
    last_day = args.end_date or args.start_date
    if last_day < args.start_date:
        parser.error("종료일은 시작일과 같거나 이후여야 합니다.")

    load_dotenv(Path(__file__).with_name(".env"))
    api_key = os.getenv(KEY_VARIABLE, "").strip()
    if not api_key:
        parser.exit(2, f"SPOT/.env의 {KEY_VARIABLE}에 서울시 발급 키를 설정해 주세요.\n")

    day = args.start_date
    try:
        args.output.mkdir(parents=True, exist_ok=True)
        while day <= last_day:
            path = args.output / f"seoul_population_{day:%Y%m%d}_raw.csv"
            if path.exists():
                print(f"{day} 기존 파일 사용 ({path.name})")
            else:
                rows = collect_day(api_key, day)
                save_rows(path, rows)
                print(f"{day} API 응답 {len(rows):,}행 저장 ({path.name})")
            day += timedelta(days=1)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"{day} 수집 중단: {error}\n")


if __name__ == "__main__":
    main()
