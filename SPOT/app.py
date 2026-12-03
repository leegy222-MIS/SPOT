from datetime import date
from decimal import Decimal
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from map_view import DISTRICT_WIDGET_KEY, reset_map_selection, show_district_map

load_dotenv()
API_URL = os.getenv("SPOT_API_URL", "http://127.0.0.1:8765").rstrip("/")

PAGE_HEADER = """
<style>
.block-container { max-width: 1360px; padding-top: 3.9rem; }
.spot-masthead {
    border-top: 3px solid #233e3c;
    border-bottom: 1px solid #d4d0c2;
    padding: .55rem 0;
    font-weight: 750;
    color: #233e3c;
    letter-spacing: .14em;
    font-size: 1.06rem;
}
.spot-hero {
    padding: 1.25rem 0 .65rem;
}
.spot-hero h1 {
    margin: 0;
    padding: 0;
    color: #1d2c29;
    font-family: "Noto Serif KR", "Noto Serif CJK KR", "Nanum Myeongjo", AppleMyungjo, Batang, serif;
    font-weight: 700;
    font-size: clamp(1.9rem, 3.6vw, 3.05rem);
    line-height: 1.24;
    letter-spacing: -.045em;
    word-break: keep-all;
}
.spot-hero p {
    margin: .65rem 0 0;
    color: #45544e;
    font-size: 1rem;
    word-break: keep-all;
}
.st-key-spot_query [data-testid="stForm"] {
    background: #f1eee5;
    border: 1px solid #d9d4c6;
    padding: .9rem 1rem 1rem;
}
.st-key-spot_summary {
    border-block: 1px solid #d4d0c2;
    padding: .65rem 0 .75rem;
}
.st-key-spot_summary [data-testid="stColumn"] + [data-testid="stColumn"] {
    border-inline-start: 1px solid #d4d0c2;
    padding-inline-start: 1.25rem;
}
.st-key-spot_summary [data-testid="stMetricValue"] {
    font-family: Georgia, "Noto Serif KR", "Noto Serif CJK KR", Batang, serif;
    font-variant-numeric: tabular-nums;
    font-size: clamp(1.5rem, 3vw, 2.55rem);
    color: #233e3c;
}
.st-key-spot_detail {
    border-inline-start: 1px solid #d4d0c2;
    padding-inline-start: 1.2rem;
}
[data-testid="stTabs"] [role="tablist"] { gap: .8rem; }
[data-testid="stTabs"] [role="tab"] { min-height: 2.8rem; padding: .2rem .45rem; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] { font-weight: 700; }
@media (max-width: 760px) {
    .block-container { padding-inline: 1rem; }
    .spot-hero { padding-top: 1rem; }
    .st-key-spot_query [data-testid="stHorizontalBlock"],
    .st-key-spot_summary [data-testid="stHorizontalBlock"] {
        display: grid;
        gap: .7rem;
    }
    .st-key-spot_query [data-testid="stHorizontalBlock"] {
        grid-template-columns: repeat(2, minmax(0, 1fr));
        align-items: end;
    }
    .st-key-spot_summary [data-testid="stHorizontalBlock"] {
        grid-template-columns: repeat(3, minmax(0, 1fr));
    }
    .st-key-spot_query [data-testid="stColumn"],
    .st-key-spot_summary [data-testid="stColumn"] {
        min-width: 0;
        width: 100%;
    }
    .st-key-spot_summary [data-testid="stColumn"] + [data-testid="stColumn"] {
        padding-inline-start: .55rem;
    }
    .st-key-spot_detail { border: 0; padding-inline-start: 0; }
}
</style>
<header>
  <div class="spot-masthead">S.P.O.T.</div>
  <div class="spot-hero">
    <h1>스터디카페, 어느 동부터 살펴볼까?</h1>
    <p>서울의 행정동별 10~29세 생활인구와 독서실·스터디카페 수를 비교합니다.</p>
  </div>
</header>
"""

RESULT_COLUMNS = {
    "rank": "순위",
    "dong_name": "행정동",
    "district": "자치구",
    "mean_population": "평균 생활인구",
    "facility_count": "시설 수",
    "score": "초안 점수",
}


def request_api(path, params=None):
    suffix = "?" + urlencode(params, doseq=True) if params else ""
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


def candidate_card(row):
    with st.container(border=True):
        st.subheader(row["dong_name"])
        rank = f"{row['rank']}위" if row["rank"] is not None else "순위 미정"
        st.caption(f"{row['district']} · 현재 조회 조건에서 {rank}")
        people = row["mean_population"]
        score = row["score"]
        people_text = "—" if people is None else f"{people:,.2f}명"
        score_text = "—" if score is None else f"{score:,.2f}"
        left, right = st.columns(2)
        left.metric("평균 생활인구", people_text)
        right.metric("경쟁시설", f"{row['facility_count']:,}곳")
        st.metric("초안 점수", score_text, help="평균 생활인구 ÷ (시설 수 + 1)")
        st.caption(f"유효 관측 {row['valid_observations']:,}행 · 비식별 제외 {row['suppressed_observations']:,}행")


def population_chart(frame, district):
    st.subheader("상위 후보의 생활인구")
    st.caption("초안 순위 상위 10개 동의 생활인구 평균을 비교합니다.")
    chart_data = frame[frame["mean_population"].notna()].head(10).copy()
    if chart_data.empty:
        st.info("그래프로 표시할 숫자 관측값이 없습니다.")
        return
    chart_data["label"] = chart_data["dong_name"]
    if not district:
        chart_data["label"] += " (" + chart_data["district"] + ")"
    bars = alt.Chart(chart_data).mark_bar(size=14, color="#3e6561").encode(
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


def add_comparison_candidate(dong_code):
    codes = st.session_state.get("compare_codes", [])
    if dong_code not in codes and len(codes) < 2:
        st.session_state.compare_codes = [*codes, dong_code]


def explore_candidates(rows, filters, selected_codes):
    frame = pd.DataFrame(rows)
    csv_data = frame[["dong_code", *RESULT_COLUMNS]].rename(
        columns={"dong_code": "행정동 코드", **RESULT_COLUMNS},
    ).to_csv(index=False).encode("utf-8-sig")
    table, details = st.columns((1.6, 1), gap="large")
    with table:
        heading, download = st.columns((1.05, 1), vertical_alignment="center")
        heading.subheader("행정동 순위")
        download.download_button(
            "현재 결과 CSV 내려받기", csv_data, file_name="spot-results.csv",
            mime="text/csv", on_click="ignore", width="stretch",
        )
        st.caption("표 왼쪽에서 동을 선택하면 상세 수치를 볼 수 있습니다.")
        table_key = "rankings_" + "_".join(str(value) for value in filters.values())
        event = st.dataframe(
            frame[list(RESULT_COLUMNS)],
            hide_index=True,
            width="stretch",
            key=table_key,
            on_select="rerun",
            selection_mode="single-row",
            column_config={
                **RESULT_COLUMNS,
                "rank": st.column_config.NumberColumn("순위", format="%d"),
                "mean_population": st.column_config.NumberColumn("평균 생활인구", format="%.2f"),
                "facility_count": st.column_config.NumberColumn("시설 수", format="%d"),
                "score": st.column_config.NumberColumn("초안 점수", format="%.2f"),
            },
        )
    with details.container(key="spot_detail"):
        if event.selection.rows:
            row = rows[event.selection.rows[0]]
            candidate_card(row)
            in_comparison = row["dong_code"] in selected_codes
            st.button(
                "비교에 담은 동" if in_comparison else "비교 후보에 담기",
                type="primary", width="stretch", key="add_candidate",
                disabled=in_comparison or len(selected_codes) == 2,
                on_click=add_comparison_candidate, args=(row["dong_code"],),
            )
            if not in_comparison and len(selected_codes) == 2:
                st.caption("후보 비교에서 기존 후보를 빼면 다른 동을 담을 수 있습니다.")
        else:
            population_chart(frame, filters["district"])


def candidate_label(row):
    return f"{row['dong_name']} · {row['district']}"


def compare_summary(left, right):
    st.markdown("##### 순위가 갈린 이유")
    if left["score"] is None or right["score"] is None:
        st.write("한 곳 이상 숫자로 확인된 생활인구가 없어, 현재 조건에서 두 동의 점수를 비교할 수 없습니다.")
        return

    people_gap = Decimal(str(left["mean_population"])) - Decimal(str(right["mean_population"]))
    facility_gap = left["facility_count"] - right["facility_count"]
    if people_gap:
        more_people = left if people_gap > 0 else right
        people_text = f"{candidate_label(more_people)}의 평균 생활인구가 {abs(people_gap):,.2f}명 더 많습니다."
    else:
        people_text = "두 동의 표시된 평균 생활인구가 같습니다."
    if facility_gap:
        more_facilities = left if facility_gap > 0 else right
        facility_text = f"{candidate_label(more_facilities)}에 집계된 시설이 {abs(facility_gap):,}곳 더 많습니다."
    else:
        facility_text = "두 동의 집계 시설 수가 같습니다."
    st.write(f"{people_text} {facility_text}")
    if left["score"] == right["score"]:
        st.write("표시된 초안 점수는 같습니다. 순위는 반올림 전 점수와 행정동 코드를 기준으로 정합니다.")
    else:
        higher_score = left if left["score"] > right["score"] else right
        lower_score = right if higher_score is left else left
        winner_divisor = higher_score["facility_count"] + 1
        other_divisor = lower_score["facility_count"] + 1
        if winner_divisor < other_divisor:
            reason = f"시설 수가 더 적어 점수를 계산할 때 나누는 값이 {winner_divisor:,} 대 {other_divisor:,}입니다."
        elif winner_divisor == other_divisor:
            reason = "두 동의 시설 수가 같아 평균 생활인구 차이가 점수에 반영됩니다."
        else:
            reason = "시설 수에 따른 나눗셈을 적용한 뒤에도 더 큰 생활인구가 점수 차이로 이어집니다."
        st.write(
            f"**{candidate_label(higher_score)}의 초안 점수가 더 높습니다.** {reason}"
        )
    st.caption("초안 점수는 평균 생활인구 ÷ (시설 수 + 1)로 계산합니다.")


def show_hourly(codes, rows_by_code, filters, get_hourly):
    st.subheader("시간대별 생활인구")
    st.caption(
        f"{filters['start_date']} ~ {filters['end_date']}의 00~23시를 시간대별로 비교합니다. "
        "상단 시각 조건은 순위표에 적용됩니다."
    )
    try:
        hourly_rows = get_hourly(codes, filters)
    except ValueError as error:
        st.warning(str(error))
        return
    if not any(row["mean_population"] is not None for row in hourly_rows):
        st.info("선택한 기간에 그래프로 표시할 숫자 관측값이 없습니다.")
        return
    labels = {code: candidate_label(rows_by_code[code]) for code in codes}
    frame = pd.DataFrame(hourly_rows)
    frame["candidate"] = frame["dong_code"].map(labels)
    chart = alt.Chart(frame).mark_line(point=True, strokeWidth=2.5).encode(
        x=alt.X("hour:Q", title="시각", scale=alt.Scale(domain=[0, 23]),
                axis=alt.Axis(values=[0, 6, 12, 18, 23], labelExpr="datum.value + '시'")),
        y=alt.Y("mean_population:Q", title="평균 생활인구 (명)"),
        color=alt.Color("candidate:N", title="행정동",
                        scale=alt.Scale(domain=list(labels.values()), range=["#315a56", "#985b2f"])),
        tooltip=[
            alt.Tooltip("candidate:N", title="행정동"),
            alt.Tooltip("hour:Q", title="시각", format="02d"),
            alt.Tooltip("mean_population:Q", title="평균 생활인구", format=",.2f"),
            alt.Tooltip("valid_observations:Q", title="유효 관측일"),
            alt.Tooltip("suppressed_observations:Q", title="비식별 제외일"),
        ],
    ).properties(height=310)
    st.altair_chart(chart, width="stretch")


def compare_candidates(rows_by_code, filters, get_hourly):
    if not rows_by_code:
        st.info("현재 조회 조건에 비교할 동이 없습니다. 상단에서 조건을 변경해 주세요.")
        return

    st.subheader("비교할 행정동")
    selected = st.multiselect(
        "현재 결과에서 최대 두 동을 고르세요",
        options=list(rows_by_code),
        max_selections=2,
        key="compare_codes",
        format_func=lambda code: candidate_label(rows_by_code[code]),
        placeholder="행정동 이름 검색",
    )
    if not selected:
        st.info("여기서 동을 고르거나, 후보 탐색의 행정동 상세에서 비교 후보에 담아보세요.")
        return
    if len(selected) == 1:
        st.caption("한 동을 더 고르면 같은 조회 조건으로 나란히 볼 수 있습니다.")
        candidate_card(rows_by_code[selected[0]])
        return

    for column, code in zip(st.columns(2), selected):
        with column:
            candidate_card(rows_by_code[code])
    with st.container(border=True):
        compare_summary(*(rows_by_code[code] for code in selected))
    show_hourly(selected, rows_by_code, filters, get_hourly)


def show_data_notes():
    st.subheader("자료 기준 시점")
    left, right = st.columns(2)
    with left.container(border=True):
        st.markdown("**생활인구**")
        st.write("2026년 10월 24일~11월 20일 · 매일 00~23시 · 서울시 Open API")
        st.caption("출처: 서울특별시·KT, 서울시 통신데이터")
        st.markdown("[서울 열린데이터광장 자료 보기](https://data.seoul.go.kr/dataList/OA-23016/S/1/datasetView.do)")
    with right.container(border=True):
        st.markdown("**독서실·스터디카페**")
        st.write("2026년 9월 30일 기준 · 서울 상가 배포 CSV")
        st.caption("출처: 소상공인시장진흥공단 상가(상권)정보")
        st.markdown("[공공데이터포털 자료 보기](https://www.data.go.kr/data/15083033/fileData.do)")
    st.write("9월 말 시설 현황과 그 이후의 생활인구를 행정동 코드로 결합했습니다.")
    with st.expander("별표(*)와 시설 0곳 읽는 법", expanded=True):
        st.write(
            "10~29세 성별·연령별 항목 중 하나라도 비식별값(*)이면 그 동·일자·시각 관측행을 "
            "평균에서 제외합니다. 시설 0곳은 배포본에서 정제 후 해당 동에 집계된 시설이 0곳이라는 뜻입니다."
        )
    with st.expander("초안 순위 계산"):
        st.write(
            "평균 생활인구 ÷ (시설 수 + 1)을 큰 값부터 정렬합니다. "
            "동점이면 행정동 코드 순으로 표시합니다. 점수는 현장 조사 순서를 논의하는 참고이고, "
            "생활인구는 실제 매장 이용자 수와 다를 수 있습니다."
        )


def render_app(get_options, get_rows, get_hourly):
    st.set_page_config(page_title="S.P.O.T. | 서울 스터디카페 입지 비교", layout="wide")
    st.html(PAGE_HEADER)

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
        st.session_state[DISTRICT_WIDGET_KEY] = district_choices[0]

    with st.container(key="spot_query"):
        with st.form("filters"):
            st.markdown("**조회 조건**")
            location, from_date, to_date, times, population, action = st.columns(
                (1.05, 1.1, 1.1, 1.5, 1.35, .85), vertical_alignment="bottom",
            )
            district = location.selectbox("자치구", district_choices, key=DISTRICT_WIDGET_KEY)
            start = from_date.date_input(
                "관측 시작일", first_day, min_value=first_day, max_value=last_day, format="YYYY-MM-DD",
            )
            end = to_date.date_input(
                "관측 종료일", last_day, min_value=first_day, max_value=last_day, format="YYYY-MM-DD",
            )
            hours = times.slider("관측 시각", 0, 23, (0, 23), format="%d시")
            min_population = population.number_input(
                "최소 평균 생활인구 (명)", min_value=0, max_value=1_000_000, value=0,
                step=500, help="0이면 최소 인구 제한 없이 조회합니다.",
            )
            apply = action.form_submit_button("조건 적용", width="stretch", type="primary")
        if apply:
            if start is None or end is None:
                st.warning("시작일과 종료일을 모두 선택해 주세요.")
            else:
                selected_district = "" if district == "서울 전체" else district
                if selected_district != st.session_state.spot_filters["district"]:
                    reset_map_selection()
                st.session_state.spot_filters = {
                    "district": selected_district,
                    "start_date": start.isoformat(),
                    "end_date": end.isoformat(),
                    "start_hour": hours[0],
                    "end_hour": hours[1],
                    "min_population": min_population,
                }

    filters = st.session_state.spot_filters
    region = filters["district"] or "서울 전체"
    scope = f"{region} 샘플" if options["is_sample"] else region
    st.caption(
        f"{scope} · {filters['start_date']} ~ {filters['end_date']} · "
        f"{filters['start_hour']:02d}~{filters['end_hour']:02d}시"
    )
    try:
        rows = get_rows(filters)
    except ValueError as error:
        st.error(str(error))
        st.stop()

    if rows:
        with st.container(key="spot_summary"):
            metrics = st.columns(3)
            metrics[0].metric("조회 행정동", f"{len(rows):,}개")
            metrics[1].metric("집계된 경쟁시설", f"{sum(row['facility_count'] for row in rows):,}곳")
            metrics[2].metric("시설 0곳인 동", f"{sum(row['facility_count'] == 0 for row in rows):,}개")

    rows_by_code = {row["dong_code"]: row for row in rows}
    prior_codes = st.session_state.get("compare_codes", [])
    selected_codes = [code for code in prior_codes if code in rows_by_code]
    if selected_codes != prior_codes:
        st.session_state.compare_codes = selected_codes

    explore, map_tab, compare, notes = st.tabs(["후보 탐색", "서울 지도", "후보 비교", "데이터 기준"])
    with explore:
        if rows:
            explore_candidates(rows, filters, selected_codes)
        else:
            st.info("선택한 조건에 맞는 행정동이 0개입니다. 최소 평균 생활인구를 낮추거나 관측 기간·시각을 바꿔 보세요.")
    with compare:
        compare_candidates(rows_by_code, filters, get_hourly)
    with map_tab:
        show_district_map(rows, districts, filters["district"])
    with notes:
        show_data_notes()


if __name__ == "__main__":
    render_app(
        lambda: request_api("/api/options"),
        lambda filters: request_api("/api/compare", filters)["rows"],
        lambda codes, filters: request_api("/api/hourly", {
            "dong_code": codes,
            "start_date": filters["start_date"],
            "end_date": filters["end_date"],
        })["rows"],
    )
