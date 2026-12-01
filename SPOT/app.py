from datetime import date
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
API_URL = os.getenv("SPOT_API_URL", "http://127.0.0.1:8765").rstrip("/")

HERO_HTML = """
<style>
.block-container { max-width: 1450px; padding-top: 4.5rem; }
.spot-hero {
    padding: 1.7rem 2rem 1.8rem; margin-bottom: 1rem;
    background: linear-gradient(110deg, #122d2b 0%, #16463e 100%);
    border: 1px solid #31564e; border-radius: 18px; color: #fff;
}
.spot-hero .spot-title {
    margin: 0 0 .5rem; font-size: 1rem; font-weight: 700;
    letter-spacing: .13em; color: #b1e7cd;
}
.spot-hero h1 { margin: 0; padding: 0; color: #fff; font-size: clamp(1.6rem, 4vw, 2.4rem); }
.spot-hero .spot-summary { margin: .65rem 0 0; color: #e0f1e8; font-size: 1rem; }
div[data-testid="stMetric"] { background-color: #fff; }
@media (max-width: 700px) { .spot-hero { padding: 1.3rem; } }
</style>
<div class="spot-hero">
  <p class="spot-title">S.P.O.T.</p>
  <h1>스터디카페, 어느 동부터 살펴볼까?</h1>
  <p class="spot-summary">서울의 행정동별 10~29세 생활인구와 독서실·스터디카페 수를 비교합니다.</p>
</div>
"""


def request_api(path, params=None):
    suffix = "?" + urlencode(params) if params else ""
    try:
        with urlopen(API_URL + path + suffix, timeout=8) as response:
            return json.load(response)
    except HTTPError as error:
        if error.code in {400, 503}:
            try:
                detail = json.load(error).get("detail")
            except (ValueError, OSError):
                detail = None
            if isinstance(detail, str):
                raise ValueError(detail) from error
        raise ValueError("조회 조건을 확인해 주세요. 문제가 계속되면 API 서버 상태를 확인하세요.") from error
    except (URLError, TimeoutError, ValueError, OSError) as error:
        raise ValueError("조회 API에 연결할 수 없습니다. README의 API 서버 실행 명령을 확인해 주세요.") from error



def render_app(get_options, get_rows):
    st.set_page_config(page_title="S.P.O.T. | 서울 스터디카페 입지 비교", layout="wide")
    st.html(HERO_HTML)

    try:
        options = get_options()
    except ValueError as error:
        st.error(str(error))
        st.button("다시 시도")
        st.stop()

    first_day = date.fromisoformat(options["start_date"])
    last_day = date.fromisoformat(options["end_date"])
    districts = options["districts"]
    district_choices = districts if len(districts) == 1 else ["서울 전체", *districts]
    default = {
        "district": districts[0] if len(districts) == 1 else "",
        "start_date": first_day.isoformat(),
        "end_date": last_day.isoformat(),
        "start_hour": 0,
        "end_hour": 23,
        "min_population": 0,
    }
    if st.session_state.get("spot_defaults") != default:
        st.session_state.spot_defaults = default
        st.session_state.spot_filters = default

    with st.sidebar:
        st.header("분석 조건")
        with st.form("filters"):
            district = st.selectbox("자치구", district_choices)
            start = st.date_input(
                "관측 시작일", first_day, min_value=first_day, max_value=last_day, format="YYYY-MM-DD",
            )
            end = st.date_input(
                "관측 종료일", last_day, min_value=first_day, max_value=last_day, format="YYYY-MM-DD",
            )
            hours = st.slider("관측 시각", 0, 23, (0, 23), format="%d시")
            min_population = st.number_input(
                "최소 평균 생활인구 (명)", min_value=0, max_value=1_000_000, value=0,
                step=500, help="0이면 최소 인구 제한 없이 조회합니다.",
            )
            apply = st.form_submit_button("조건 적용", width="stretch", type="primary")
        if apply:
            if start is None or end is None:
                st.warning("시작일과 종료일을 모두 선택해 주세요.")
            else:
                st.session_state.spot_filters = {
                    "district": "" if district == "서울 전체" else district,
                    "start_date": start.isoformat(),
                    "end_date": end.isoformat(),
                    "start_hour": hours[0],
                    "end_hour": hours[1],
                    "min_population": min_population,
                }
        st.caption("선택한 관측 기간과 시각에 대해 숫자로 확인된 10~29세 생활인구의 평균을 계산합니다.")

    filters = st.session_state.spot_filters
    region = filters["district"] or "서울 전체"
    mode = "실데이터 샘플" if options["is_sample"] else "분석 데이터"
    st.caption(
        f"{mode} · {region} · {filters['start_date']} ~ {filters['end_date']} · "
        f"{filters['start_hour']:02d}~{filters['end_hour']:02d}시"
    )
    try:
        rows = get_rows(filters)
    except ValueError as error:
        st.error(str(error))
        st.stop()

    if rows:
        metrics = st.columns(3)
        metrics[0].metric("조회 행정동", f"{len(rows):,}개", border=True)
        metrics[1].metric("집계된 경쟁시설", f"{sum(row['facility_count'] for row in rows):,}곳", border=True)
        metrics[2].metric("시설 0곳인 동", f"{sum(row['facility_count'] == 0 for row in rows):,}개", border=True)

        table, chart = st.columns((1.33, 1), gap="large")
        with table:
            st.subheader("행정동 비교")
            st.caption("초안 순위는 평균 생활인구 ÷ (시설 수 + 1) 기준입니다.")
            frame = pd.DataFrame(rows)
            st.dataframe(
                frame[["rank", "dong_name", "district", "mean_population", "facility_count", "score"]],
                hide_index=True,
                width="stretch",
                column_config={
                    "rank": st.column_config.NumberColumn("순위", format="%d"),
                    "dong_name": "행정동",
                    "district": "자치구",
                    "mean_population": st.column_config.NumberColumn("평균 생활인구", format="%.2f"),
                    "facility_count": st.column_config.NumberColumn("시설 수", format="%d"),
                    "score": st.column_config.NumberColumn("초안 점수", format="%.2f"),
                },
            )
        with chart:
            st.subheader("상위 후보의 생활인구")
            st.caption("초안 순위 상위 10개 동의 생활인구 평균을 비교합니다.")
            chart_data = frame[frame["mean_population"].notna()].head(10).copy()
            if chart_data.empty:
                st.info("그래프로 표시할 숫자 관측값이 없습니다.")
            else:
                chart_data["label"] = chart_data["dong_name"]
                if not filters["district"]:
                    chart_data["label"] += " (" + chart_data["district"] + ")"
                bars = alt.Chart(chart_data).mark_bar(cornerRadiusEnd=5, size=16, color="#247660").encode(
                    x=alt.X("mean_population:Q", title="평균 생활인구 (명)"),
                    y=alt.Y("label:N", sort=chart_data["label"].tolist(), title=None, axis=alt.Axis(labelLimit=150)),
                    tooltip=[
                        alt.Tooltip("dong_name:N", title="행정동"),
                        alt.Tooltip("district:N", title="자치구"),
                        alt.Tooltip("mean_population:Q", title="평균 생활인구", format=",.2f"),
                        alt.Tooltip("facility_count:Q", title="경쟁시설 수"),
                    ],
                ).properties(height=310)
                st.altair_chart(bars, width="stretch")
    else:
        st.info("선택한 조건에 맞는 행정동이 0개입니다. 최소 평균 생활인구를 낮추거나 관측 기간·시각을 바꿔 보세요.")

    with st.expander("데이터 기준과 해석"):
        st.write(
            "생활인구는 2026년 10월 24일~11월 20일 서울시 Open API 수집본입니다. "
            "경쟁시설은 2026년 9월 30일 기준 서울 상가 배포 CSV에서 정제한 시설입니다. "
            "9월 말 시설 현황과 그 이후의 생활인구를 결합했습니다."
        )
        st.write(
            "10~29세 성별·연령별 항목 중 하나라도 비식별값(*)이면 그 동·일자·시각 관측행을 "
            "평균에서 제외합니다. 시설 0곳은 배포본에서 정제 후 해당 동에 집계된 시설이 0곳이라는 뜻입니다."
        )
        st.write("초안 점수는 현장 조사 순서를 논의하기 위한 참고입니다. 생활인구는 실제 매장 이용자 수와 다를 수 있습니다.")
        st.caption("출처: 서울특별시·KT, 서울시 통신데이터 / 소상공인시장진흥공단 상가(상권)정보")


if __name__ == "__main__":
    render_app(
        lambda: request_api("/api/options"),
        lambda filters: request_api("/api/compare", filters)["rows"],
    )
