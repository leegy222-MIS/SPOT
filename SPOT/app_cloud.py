"""Streamlit Community Cloud entry point for the Seoul-wide dataset."""

import csv
import hashlib
from datetime import date
from pathlib import Path

import streamlit as st

from analysis import Analysis
from app import render_app

SEOUL_DATA = Path(__file__).resolve().parent / "data" / "deploy" / "seoul"


def code_version():
    """분석 코드가 바뀌면 달라지는 값. 배포 후에도 옛 코드로 만든 캐시를 쓰지 않게 한다."""
    digest = hashlib.sha1()
    for name in ("analysis.py", "spot.py"):
        digest.update((Path(__file__).resolve().parent / name).read_bytes())
    return digest.hexdigest()


@st.cache_resource
def load_seoul(version):
    """version은 캐시 키로만 쓴다. 코드가 바뀌면 분석 객체를 새로 만든다."""
    try:
        return Analysis(SEOUL_DATA)
    except (OSError, ValueError, csv.Error) as error:
        raise ValueError(
            "서울 전체 분석 데이터를 읽을 수 없습니다. 저장소의 "
            "SPOT/data/deploy/seoul 폴더에 areas.csv와 population.csv가 있는지 확인해 주세요."
        ) from error


def get_options():
    return load_seoul(code_version()).options()


def get_rows(filters):
    return load_seoul(code_version()).compare(
        filters["district"],
        date.fromisoformat(filters["start_date"]),
        date.fromisoformat(filters["end_date"]),
        filters["start_hour"],
        filters["end_hour"],
        filters["min_population"],
        filters["day_type"],
    )


def get_hourly(codes, filters):
    return load_seoul(code_version()).hourly(
        codes, date.fromisoformat(filters["start_date"]), date.fromisoformat(filters["end_date"]),
        filters["day_type"],
    )


def get_ranks(codes, filters):
    return load_seoul(code_version()).hourly_ranks(
        codes, filters["district"],
        date.fromisoformat(filters["start_date"]), date.fromisoformat(filters["end_date"]),
        filters["day_type"],
    )


if __name__ == "__main__":
    render_app(get_options, get_rows, get_hourly, get_ranks)
