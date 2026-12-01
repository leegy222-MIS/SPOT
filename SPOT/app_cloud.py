"""Streamlit Community Cloud entry point using the included sample CSVs."""

import csv
from datetime import date

import streamlit as st

from analysis import Analysis, DEFAULT_DATA
from app import render_app


@st.cache_resource
def load_sample():
    try:
        return Analysis(DEFAULT_DATA)
    except (OSError, ValueError, csv.Error) as error:
        raise ValueError("종로구 샘플 CSV를 읽을 수 없습니다. 저장소의 data/sample/jongno 폴더를 확인해 주세요.") from error


def get_options():
    return load_sample().options()


def get_rows(filters):
    return load_sample().compare(
        filters["district"],
        date.fromisoformat(filters["start_date"]),
        date.fromisoformat(filters["end_date"]),
        filters["start_hour"],
        filters["end_hour"],
        filters["min_population"],
    )


if __name__ == "__main__":
    render_app(get_options, get_rows)
