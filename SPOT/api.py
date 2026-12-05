import csv
from datetime import date
from functools import lru_cache
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query

from analysis import Analysis

load_dotenv()
DayType = Annotated[Literal["all", "weekday", "weekend"], Query(description="전체, 평일(월~금), 주말(토·일)")]
app = FastAPI(title="S.P.O.T. 조회 API", version="0.1.0")


@lru_cache(maxsize=1)
def load_analysis():
    return Analysis()


def get_analysis():
    try:
        return load_analysis()
    except (OSError, ValueError, csv.Error) as error:
        raise HTTPException(503, "분석 파일을 읽을 수 없습니다. 서버의 데이터 경로와 형식을 확인해 주세요.") from error


@app.get("/api/options")
def options():
    return get_analysis().options()


@app.get("/api/compare")
def compare(
    start_date: date,
    end_date: date,
    district: str | None = None,
    start_hour: Annotated[int, Query(ge=0, le=23)] = 0,
    end_hour: Annotated[int, Query(ge=0, le=23)] = 23,
    min_population: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
    day_type: DayType = "all",
):
    try:
        rows = get_analysis().compare(
            district, start_date, end_date, start_hour, end_hour, min_population, day_type,
        )
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return {"count": len(rows), "rows": rows}


@app.get("/api/hourly_ranks")
def hourly_ranks(
    start_date: date,
    end_date: date,
    dong_code: Annotated[list[str], Query(min_length=1, max_length=2)],
    district: str | None = None,
    day_type: DayType = "all",
):
    try:
        rows = get_analysis().hourly_ranks(dong_code, district, start_date, end_date, day_type)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return {"rows": rows}


@app.get("/api/hourly")
def hourly(
    start_date: date,
    end_date: date,
    dong_code: Annotated[list[str], Query(min_length=1, max_length=2)],
    day_type: DayType = "all",
):
    try:
        rows = get_analysis().hourly(dong_code, start_date, end_date, day_type)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return {"rows": rows}
