from base64 import b64encode
from datetime import date
from decimal import Decimal
from html import escape
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from analysis import DAY_TYPES, zero_facility_candidates
from map_view import DISTRICT_WIDGET_KEY, reset_map_selection, show_district_map, show_map_credit

load_dotenv()
API_URL = os.getenv("SPOT_API_URL", "http://127.0.0.1:8765").rstrip("/")

REPORT_STYLE = Path(__file__).with_name("report.css")
ARTWORK_DIR = Path(__file__).with_name("static")
PAGE_HEADER = """
<header class="spot-header{illustration_class}">
  <div>
    {wordmark}
    <h1>서울 스터디카페 입지 리포트</h1>
    <p>자치구를 골라 10~29세 생활인구와 스터디카페·독서실을 살펴보고, 먼저 조사할 동을 정하세요.</p>
  </div>
  {logo}
</header>
"""
CANDIDATE_COLORS = ["#a54b34", "#4657a4"]
DATA_NOTE_TITLE = "별표(*)와 스터디카페·독서실 0곳"
DATA_NOTE = (
    "10~29세 성별·연령별 항목 중 하나라도 비식별값(*)이면 그 동·일자·시각 관측행을 "
    "평균에서 제외합니다. 스터디카페·독서실 0곳은 배포본에서 정제 후 해당 동에 집계된 업소가 0곳이라는 뜻입니다."
)
FACILITY_DATE_TEXT = "2026년 9월 30일"
HOURS_KEY = "spot_hours"
PRESET_KEY = "spot_preset"
SCORE_NAME = "스카 수요점수"
SCORE_FORMULA = "스카 수요점수(생활인구 ÷ 시설 수)"
SCORE_HELP = (
    "스카 = 스터디카페·독서실, 시설 수 = 그 동의 스터디카페·독서실(곳). "
    "생활인구는 실제 이용자 수가 아닌 추정치입니다."
)
HOUR_PRESETS = {
    "직접 선택": None,
    "심야 00~05시": (0, 5),
    "오전 06~11시": (6, 11),
    "오후 12~17시": (12, 17),
    "저녁 18~23시": (18, 23),
}
RESULT_COLUMNS = {
    "rank": "순위",
    "dong_name": "행정동",
    "district": "자치구",
    "mean_population": "평균 생활인구(명)",
    "facility_count": "스터디카페·독서실(곳)",
    "score": SCORE_FORMULA,
}


def sync_time_preset():
    """'조건 적용'을 누를 때, 시간대 묶음을 골랐다면 시각 슬라이더도 그 시간대로 맞춘다."""
    hours = HOUR_PRESETS.get(st.session_state.get(PRESET_KEY, "직접 선택"))
    if hours:
        st.session_state[HOURS_KEY] = hours
    st.session_state[PRESET_KEY] = "직접 선택"


def artwork_url(stem):
    for extension, subtype in (("webp", "webp"), ("png", "png"), ("jpg", "jpeg"), ("jpeg", "jpeg")):
        path = ARTWORK_DIR / f"{stem}.{extension}"
        if path.is_file():
            encoded = b64encode(path.read_bytes()).decode("ascii")
            return f"data:image/{subtype};base64,{encoded}"
    return ""


def show_header(logo_url, poses_url, status_url):
    if logo_url or poses_url or status_url:
        st.html(
            f'<style>:root {{ --spot-logo-image: url("{logo_url}");'
            f'--spot-poses-image: url("{poses_url}");'
            f'--spot-status-image: url("{status_url}"); }}</style>'
        )
    illustration_class = ""
    wordmark = '<div class="spot-brand">S.P.O.T.</div>'
    logo = ""
    if logo_url:
        illustration_class = " spot-header--illustrated"
        wordmark = ""
        logo = '<span class="spot-brand-art" role="img" aria-label="S.P.O.T. 부엉이 로고"></span>'
    st.html(PAGE_HEADER.format(illustration_class=illustration_class, wordmark=wordmark, logo=logo))


def show_mascot_message(pose, message):
    st.html(
        f'<div class="spot-mascot-message" role="status"><span class="spot-pose spot-pose--{pose}" '
        f'aria-hidden="true"></span><p>{escape(message)}</p></div>'
    )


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


def format_metric(value, suffix=""):
    return "—" if value is None else f"{value:,.2f}{suffix}"


def update_shortlist():
    st.session_state.compare_codes = st.session_state.spot_candidate_picker


def add_candidate(code):
    selected = st.session_state.get("compare_codes", [])
    if code not in selected and len(selected) < 2:
        st.session_state.compare_codes = [*selected, code]


def show_scope(filters, is_sample):
    region = filters["district"] or "서울 전체"
    scope = f"{region} 샘플" if is_sample else region
    day_label = DAY_TYPES[filters.get("day_type", "all")]
    st.caption(
        f"{scope} | {filters['start_date']} ~ {filters['end_date']} | "
        f"{filters['start_hour']:02d}~{filters['end_hour']:02d}시 | {day_label}"
    )


def basis_note(filters):
    """시설과 생활인구의 기준 시점이 다르다는 사실을 조회 조건에 맞춰 한 줄로 알려 준다."""
    return (
        f"스터디카페·독서실은 {FACILITY_DATE_TEXT} 기준, 생활인구는 {filters['start_date']} ~ "
        f"{filters['end_date']} 관측이라 두 자료의 시점이 다릅니다."
    )


def show_counts(rows):
    counts = (
        ("조회 행정동", f"{len(rows):,}개"),
        ("스터디카페·독서실", f"{sum(row['facility_count'] for row in rows):,}곳"),
        ("스터디카페·독서실 0곳인 동", f"{sum(row['facility_count'] == 0 for row in rows):,}개"),
    )
    items = "".join(f"<div><dt>{label}</dt><dd>{value}</dd></div>" for label, value in counts)
    st.html(f'<dl class="spot-counts">{items}</dl>')


def show_zero_facility(rows):
    candidates = zero_facility_candidates(rows)
    total = sum(row["facility_count"] == 0 for row in rows)
    if not candidates:
        return
    with st.expander(f"스터디카페·독서실이 없는 동, 인구 순 (전체 {total:,}개 중 상위 {len(candidates):,}개)"):
        st.dataframe(
            pd.DataFrame(candidates)[["dong_name", "district", "mean_population"]],
            hide_index=True, width="stretch",
            column_config={
                "dong_name": st.column_config.TextColumn("행정동"),
                "district": st.column_config.TextColumn("자치구"),
                "mean_population": st.column_config.NumberColumn("평균 생활인구(명)", format="localized", step=0.01),
            },
        )
        st.caption(
            "스터디카페·독서실이 0곳이라 스카 수요점수와 순위는 계산하지 않습니다. "
            "인구가 많은데 스터디카페·독서실이 없다면 기회일 수 있지만, 학습 수요가 없는 지역이거나 "
            "9월 말 이후 변화가 있을 수도 있어 현장 확인이 필요합니다. "
            "비교 후보 검색에서 이 동을 골라 다른 동과 나란히 볼 수 있습니다."
        )


def table_key_for(filters):
    return "rankings_" + "_".join(str(value) for value in filters.values())


def selected_pin(rows, filters):
    """순위표에서 고른 행의 지도 핀 정보. 고른 행이 없거나 좌표가 없으면 None."""
    state = st.session_state.get(table_key_for(filters))
    try:
        index = state["selection"]["rows"][0]
    except (KeyError, IndexError, TypeError):
        return None
    if not 0 <= index < len(rows):
        return None
    row = rows[index]
    if row.get("longitude") is None or row.get("latitude") is None:
        return None
    return {
        "name": row["dong_name"], "district": row["district"],
        "longitude": row["longitude"], "latitude": row["latitude"],
    }


def show_rankings(rows, filters, rows_by_code, selected, compare_page, has_poses, has_status_poses):
    if not rows:
        message = "조회 결과가 0건입니다. 최소 평균 생활인구를 낮추거나 조회 기간·시각을 바꿔 보세요."
        if has_status_poses:
            show_mascot_message("empty", message)
        else:
            st.info(message)
        return

    frame = pd.DataFrame(rows)
    csv_data = frame[["dong_code", *RESULT_COLUMNS]].rename(
        columns={"dong_code": "행정동 코드", **RESULT_COLUMNS},
    ).to_csv(index=False).encode("utf-8-sig")
    columns = ["rank", "dong_name", "mean_population", "facility_count", "score"]
    if not filters["district"]:
        columns.append("district")
    st.caption(
        f"행을 골라 후보에 담으세요. {SCORE_FORMULA}, 스카 = 스터디카페·독서실 "
        "(시설 수 = 표의 '스터디카페·독서실(곳)')"
    )
    table_key = table_key_for(filters)
    event = st.dataframe(
        frame[columns],
        hide_index=True,
        width="stretch",
        height=256,
        key=table_key,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "rank": st.column_config.NumberColumn("순위", width=44, format="%d"),
            "dong_name": st.column_config.TextColumn("행정동", width=88),
            "mean_population": st.column_config.NumberColumn("평균 생활인구(명)", width=132, format="localized", step=0.01,
                                                    help="선택한 기간·시각의 평균 10~29세 생활인구"),
            "facility_count": st.column_config.NumberColumn("스터디카페·독서실(곳)", width=158, format="%d",
                                                       help="그 동에 있는 스터디카페·독서실 수 (2026년 9월 30일 기준)"),
            "score": st.column_config.NumberColumn(SCORE_NAME, width=110, format="localized", step=0.01,
                                                 help=f"{SCORE_FORMULA}. 클수록 시설 1곳이 맡을 인구가 많습니다. {SCORE_HELP}"),
            "district": st.column_config.TextColumn("자치구", width=75),
        },
    )
    if event.selection.rows:
        row = rows[event.selection.rows[0]]
        code = row["dong_code"]
        st.caption(
            f"{candidate_label(row)} | 유효 관측 {row['valid_observations']:,}행 | "
            f"비식별 제외 {row['suppressed_observations']:,}행"
        )
        in_shortlist = code in selected
        st.button(
            "비교에 담은 동" if in_shortlist else "선택한 동 담기",
            disabled=in_shortlist or len(selected) == 2,
            on_click=add_candidate, args=(code,),
        )

    with st.container(key="spot_shortlist"):
        st.session_state.spot_candidate_picker = selected
        st.multiselect(
            "비교할 동 고르기 (2곳까지)", options=list(rows_by_code), max_selections=2, key="spot_candidate_picker",
            format_func=lambda code: candidate_label(rows_by_code[code]),
            placeholder="행정동 이름으로 검색", on_change=update_shortlist,
        )
        if len(selected) == 2:
            with st.container(key="spot_compare_action"):
                button_area = st
                if has_poses:
                    mascot, button_area = st.columns((1, 3), gap="small", vertical_alignment="center")
                    mascot.html('<span class="spot-pose spot-pose--bingo" aria-hidden="true"></span>')
                if button_area.button("후보 2곳 비교", type="primary", width="stretch"):
                    st.switch_page(compare_page)
        elif len(selected) == 1 and has_status_poses:
            show_mascot_message("choice", "비교할 동을 한 곳 더 골라 주세요.")

    show_zero_facility(rows)

    with st.expander(DATA_NOTE_TITLE):
        if has_status_poses:
            show_mascot_message("tip", "같은 날짜와 시각에 조회된 생활인구와 스터디카페·독서실 수를 함께 살펴보세요.")
        st.write(DATA_NOTE)
        st.caption(f"{SCORE_FORMULA}. 스카 = 스터디카페·독서실")
    st.download_button(
        "현재 결과 CSV 내려받기", csv_data, file_name="spot-results.csv",
        mime="text/csv", on_click="ignore",
    )


def candidate_label(row):
    return f"{row['dong_name']} ({row['district']})"


def compare_summary(left, right):
    st.markdown("### 점수가 왜 다른가")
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
        facility_text = f"{candidate_label(more_facilities)}에 집계된 스터디카페·독서실이 {abs(facility_gap):,}곳 더 많습니다."
    else:
        facility_text = "두 동의 스터디카페·독서실 수가 같습니다."
    st.write(f"{people_text} {facility_text}")
    if left["score"] == right["score"]:
        st.write("표시된 스카 수요점수는 같습니다. 순위는 반올림 전 값과 행정동 코드를 기준으로 정합니다.")
    else:
        higher_score = left if left["score"] > right["score"] else right
        lower_score = right if higher_score is left else left
        winner_divisor = higher_score["facility_count"]
        other_divisor = lower_score["facility_count"]
        if winner_divisor < other_divisor:
            reason = f"스터디카페·독서실 수가 더 적어 나누는 값이 {winner_divisor:,} 대 {other_divisor:,}입니다."
        elif winner_divisor == other_divisor:
            reason = "두 동의 스터디카페·독서실 수가 같아 평균 생활인구 차이가 그대로 반영됩니다."
        else:
            reason = "스터디카페·독서실 수로 나눈 뒤에도 평균 생활인구가 더 커서 앞섭니다."
        st.write(
            f"**{candidate_label(higher_score)}의 스카 수요점수가 더 높습니다.** {reason}"
        )
    st.caption(f"{SCORE_FORMULA}. 스카 = 스터디카페·독서실")


def calculation_text(row):
    """스카 수요점수를 손으로 다시 계산할 수 있도록 식을 문장으로 만든다."""
    if row["mean_population"] is None:
        return "숫자로 확인된 생활인구가 없어 스카 수요점수를 계산하지 않습니다."
    if row["facility_count"] == 0:
        return (f"평균 생활인구 {row['mean_population']:,.2f}명, 스터디카페·독서실이 "
                "0곳이라 나눌 수 없어 스카 수요점수와 순위를 계산하지 않습니다.")
    return (f"{row['mean_population']:,.2f}명 ÷ {row['facility_count']:,}곳 = "
            f"**{row['score']:,.2f}** (현재 순위 {row['rank']}위)")


def show_calculation(left, right):
    with st.expander("계산 과정 (손계산으로 확인하기)"):
        for mark, row in zip("AB", (left, right)):
            st.markdown(f"**{mark} {candidate_label(row)}**: {calculation_text(row)}")
        st.caption(
            "스카 수요점수 = 선택한 날짜·시각의 평균 10~29세 생활인구 ÷ 시설 수(스카 = 스터디카페·독서실). "
            "표시값은 소수 둘째 자리 반올림이며 순위는 반올림 전 값으로 정합니다."
        )


def show_hourly(codes, rows_by_code, filters, get_hourly):
    st.markdown("### 시간대별 생활인구")
    st.caption(
        f"{filters['start_date']} ~ {filters['end_date']}({DAY_TYPES[filters['day_type']]})의 00~23시를 시간대별로 비교합니다. "
        "시각 필터는 순위와 스카 수요점수에 적용됩니다."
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
                        scale=alt.Scale(domain=list(labels.values()), range=CANDIDATE_COLORS),
                        legend=None),
        strokeDash=alt.StrokeDash("candidate:N", legend=None,
                                  scale=alt.Scale(domain=list(labels.values()), range=[[1, 0], [5, 3]])),
        tooltip=[
            alt.Tooltip("candidate:N", title="행정동"),
            alt.Tooltip("hour:Q", title="시각", format="02d"),
            alt.Tooltip("mean_population:Q", title="평균 생활인구", format=",.2f"),
            alt.Tooltip("valid_observations:Q", title="유효 관측일"),
            alt.Tooltip("suppressed_observations:Q", title="비식별 제외일"),
        ],
    ).properties(height=285).configure_axis(gridColor="#dce0d5", labelColor="#4d6058", titleColor="#172d28")
    show_series_legend(labels)
    st.altair_chart(chart, width="stretch", theme=None)


def show_series_legend(labels):
    first, second = labels.values()
    st.html(
        '<div class="spot-series" aria-label="그래프 범례">'
        f'<span class="spot-series-item spot-candidate-a"><b>A</b> {escape(first)}</span>'
        f'<span class="spot-series-item spot-candidate-b"><b>B</b> {escape(second)}</span></div>'
    )


def rank_extremes(frame):
    """가장 높은 순위와 가장 낮은 순위, 그 순위를 기록한 시각 목록을 돌려준다."""
    ranked = frame.dropna(subset=["rank"])
    if ranked.empty:
        return None
    best, worst = int(ranked["rank"].min()), int(ranked["rank"].max())
    hours = lambda value: sorted(int(hour) for hour in ranked.loc[ranked["rank"] == value, "hour"])
    return (best, hours(best)), (worst, hours(worst))


def hours_text(hours):
    shown = "·".join(f"{hour:02d}" for hour in hours[:4])
    return f"{shown}시" + (" 등" if len(hours) > 4 else "")


def show_hourly_ranks(codes, rows_by_code, filters, get_ranks):
    st.markdown("### 시간대별 순위 변화")
    scope = filters["district"] or "서울 전체"
    st.caption(
        f"{scope}에서 스터디카페·독서실이 1곳 이상인 동끼리 00~23시 각 시각의 스카 수요점수로 순위를 매겼습니다"
        f"({DAY_TYPES[filters['day_type']]}). "
        "위쪽일수록 순위가 높고, 스터디카페·독서실이 없는 동은 순위가 없습니다."
    )
    try:
        rank_rows = get_ranks(codes, filters)
    except ValueError as error:
        st.warning(str(error))
        return
    labels = {code: candidate_label(rows_by_code[code]) for code in codes}
    frame = pd.DataFrame(rank_rows)
    if frame["rank"].isna().all():
        st.info("선택한 동은 순위가 없습니다. 스터디카페·독서실이 0곳이거나 숫자로 확인된 생활인구가 없습니다.")
        return
    frame["candidate"] = frame["dong_code"].map(labels)
    total = int(frame["ranked_total"].max())
    chart = alt.Chart(frame).mark_line(point=True, strokeWidth=2.5).encode(
        x=alt.X("hour:Q", title="시각", scale=alt.Scale(domain=[0, 23]),
                axis=alt.Axis(values=[0, 6, 12, 18, 23], labelExpr="datum.value + '시'")),
        y=alt.Y("rank:Q", title=f"순위 (전체 {total:,}개 동)",
                scale=alt.Scale(reverse=True, zero=False, nice=True), axis=alt.Axis(format="d")),
        color=alt.Color("candidate:N", legend=None,
                        scale=alt.Scale(domain=list(labels.values()), range=CANDIDATE_COLORS)),
        strokeDash=alt.StrokeDash("candidate:N", legend=None,
                                  scale=alt.Scale(domain=list(labels.values()), range=[[1, 0], [5, 3]])),
        tooltip=[
            alt.Tooltip("candidate:N", title="행정동"),
            alt.Tooltip("hour:Q", title="시각", format="02d"),
            alt.Tooltip("rank:Q", title="순위", format="d"),
            alt.Tooltip("mean_population:Q", title="평균 생활인구", format=",.2f"),
            alt.Tooltip("score:Q", title=SCORE_NAME, format=",.2f"),
        ],
    ).properties(height=285).configure_axis(gridColor="#dce0d5", labelColor="#4d6058", titleColor="#172d28")
    if len(labels) == 2:
        show_series_legend(labels)
    st.altair_chart(chart, width="stretch", theme=None)
    for mark, code in zip("AB", codes):
        extremes = rank_extremes(frame[frame["dong_code"] == code])
        if extremes is None:
            st.write(f"**{mark} {labels[code]}**: 순위가 없습니다.")
            continue
        (best, best_hours), (worst, worst_hours) = extremes
        st.write(
            f"**{mark} {labels[code]}**: {hours_text(best_hours)}에 {best}위로 가장 높고, "
            f"{hours_text(worst_hours)}에 {worst}위로 가장 낮습니다."
        )


def compare_candidates(rows_by_code, selected, filters, is_sample, get_hourly, get_ranks, explore_page, has_poses):
    if st.button("지도·순위로 돌아가기"):
        st.switch_page(explore_page)
    analysis_pose = '<span class="spot-pose spot-pose--analysis" aria-hidden="true"></span>' if has_poses else ""
    st.html(
        '<div class="spot-mascot-heading"><h2 class="spot-section-title">후보 비교</h2>'
        f'{analysis_pose}</div>'
    )
    show_scope(filters, is_sample)
    st.caption(basis_note(filters))
    left, right = (rows_by_code[code] for code in selected)
    with st.container(key="spot_comparison_reason"):
        compare_summary(left, right)

    st.markdown("### 두 후보의 주요 수치")
    values = (
        ("현재 순위", *(f"{row['rank']}위" if row["rank"] is not None else "—" for row in (left, right))),
        ("평균 생활인구", *(format_metric(row["mean_population"], "명") for row in (left, right))),
        ("스터디카페·독서실", *(f"{row['facility_count']:,}곳" for row in (left, right))),
        (SCORE_FORMULA, *(format_metric(row["score"]) for row in (left, right))),
        ("유효 관측", *(f"{row['valid_observations']:,}행" for row in (left, right))),
        ("비식별 제외", *(f"{row['suppressed_observations']:,}행" for row in (left, right))),
    )
    header = "".join(
        f'<th scope="col" class="spot-candidate-{mark.lower()}">'
        f'<b class="spot-candidate-mark">{mark}</b> {escape(row["dong_name"])}'
        f'<small>{escape(row["district"])}</small></th>'
        for mark, row in zip("AB", (left, right))
    )
    body = "".join(
        f'<tr><th scope="row">{name}</th><td>{a}</td><td>{b}</td></tr>' for name, a, b in values
    )
    st.html(
        '<table class="spot-comparison-values" aria-label="두 후보의 주요 수치">'
        f'<thead><tr><th scope="col">지표</th>{header}</tr></thead><tbody>{body}</tbody></table>'
    )
    show_calculation(left, right)
    with st.container(key="spot_hourly"):
        show_hourly(selected, rows_by_code, filters, get_hourly)
    with st.container(key="spot_hourly_ranks"):
        show_hourly_ranks(selected, rows_by_code, filters, get_ranks)
    with st.expander(DATA_NOTE_TITLE):
        st.write(DATA_NOTE)


def show_data_notes():
    left, right = st.columns(2)
    with left:
        st.markdown("**생활인구**")
        st.write("2026년 10월 24일~11월 20일 · 매일 00~23시 · 서울시 Open API")
        st.caption("출처: 서울특별시·KT, 서울시 통신데이터")
        st.markdown("[서울 열린데이터광장 자료 보기](https://data.seoul.go.kr/dataList/OA-23016/S/1/datasetView.do)")
    with right:
        st.markdown("**독서실·스터디카페**")
        st.write("2026년 9월 30일 기준 · 서울 상가 배포 CSV")
        st.caption("출처: 소상공인시장진흥공단 상가(상권)정보")
        st.markdown("[공공데이터포털 자료 보기](https://www.data.go.kr/data/15083033/fileData.do)")
    st.write("9월 말 스터디카페·독서실 현황과 그 이후의 생활인구를 행정동 코드로 결합했습니다.")
    with st.expander("순위 계산 방법"):
        st.write(
            f"{SCORE_FORMULA}를 큰 값부터 정렬합니다. "
            "동점이면 행정동 코드 순으로 표시합니다. 이 값은 현장 조사 순서를 논의하는 참고이고, "
            "생활인구는 실제 매장 이용자 수와 다를 수 있습니다."
        )


def render_app(get_options, get_rows, get_hourly, get_ranks):
    st.set_page_config(page_title="S.P.O.T. | 서울 스터디카페 입지 비교", layout="wide")
    def explore():
        with st.container(key="spot_workspace"):
            map_column, ranking_column = st.columns((.8, 1.2), gap="large")
            with map_column:
                show_district_map(districts, filters["district"], has_poses, selected_pin(rows, filters))
                if has_poses:
                    st.html(
                        '<div class="spot-welcome"><span class="spot-pose spot-pose--welcome" aria-hidden="true"></span>'
                        '<p>순위표에서 동을 두 곳 담으면 생활인구와 스터디카페·독서실을 한 화면에서 비교할 수 있어요.</p></div>'
                    )
            with ranking_column:
                st.html('<h2 class="spot-section-title">행정동 순위</h2>')
                show_scope(filters, options["is_sample"])
                show_counts(rows)
                st.caption(basis_note(filters))
                show_rankings(rows, filters, rows_by_code, selected, compare_page, has_poses, has_status_poses)

    def compare():
        if len(selected) != 2:
            st.switch_page(explore_page)
        compare_candidates(
            rows_by_code, selected, filters, options["is_sample"], get_hourly, get_ranks, explore_page, has_poses,
        )

    explore_page = st.Page(explore, title="서울 스터디카페 입지 리포트", default=True)
    compare_page = st.Page(compare, title="후보 비교", url_path="compare")
    page = st.navigation([explore_page, compare_page], position="hidden")
    is_overview = page == explore_page
    poses_url = artwork_url("spot-poses")
    status_url = artwork_url("spot-states") if is_overview else ""
    has_poses = bool(poses_url)
    has_status_poses = bool(status_url)
    st.html(REPORT_STYLE)
    show_header(artwork_url("spot-logo") if is_overview else "", poses_url, status_url)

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
        "day_type": "all",
    }
    if st.session_state.get("spot_defaults") != default:
        st.session_state.spot_defaults = default
        st.session_state.spot_filters = default
        st.session_state[DISTRICT_WIDGET_KEY] = district_choices[0]

    if page == explore_page:
        applied = st.session_state.spot_filters
        # Widget defaults stay stable until we leave the page. On return, seed them from the applied query.
        seed = st.session_state.setdefault("spot_filter_seed", applied)
        if DISTRICT_WIDGET_KEY not in st.session_state:
            st.session_state[DISTRICT_WIDGET_KEY] = applied["district"] or "서울 전체"
        with st.container(key="spot_query"):
            with st.form("filters"):
                location, period_column, times, population, action = st.columns(
                    (1.05, 2.3, 1.4, 1.08, .85), vertical_alignment="bottom",
                )
                district = location.selectbox("자치구", district_choices, key=DISTRICT_WIDGET_KEY)
                period = period_column.date_input(
                    "조회 기간",
                    (date.fromisoformat(seed["start_date"]), date.fromisoformat(seed["end_date"])),
                    min_value=first_day, max_value=last_day, format="YYYY-MM-DD",
                    help="달력에서 시작일과 종료일을 차례로 눌러 고릅니다.",
                )
                st.session_state.setdefault(HOURS_KEY, (seed["start_hour"], seed["end_hour"]))
                hours = times.slider("관측 시각", 0, 23, format="%d시", key=HOURS_KEY)
                min_population = population.number_input(
                    "최소 평균 생활인구", min_value=0, max_value=1_000_000, value=seed["min_population"],
                    step=500, help="단위는 명입니다. 0이면 최소 인구 제한 없이 조회합니다.",
                )
                apply = action.form_submit_button(
                    "조건 적용", width="stretch", type="primary", on_click=sync_time_preset,
                )
                day_column, preset_column, _ = st.columns((1.05, 1.5, 3.4))
                day_labels = list(DAY_TYPES.values())
                day_choice = day_column.selectbox(
                    "요일", day_labels, index=list(DAY_TYPES).index(seed.get("day_type", "all")),
                    help="평일은 월~금, 주말은 토·일입니다. 공휴일은 따로 구분하지 않습니다. "
                         "조회 기간에는 평일 20일, 주말 8일이 있습니다.",
                )
                preset_column.selectbox(
                    "시간대 묶음", list(HOUR_PRESETS), key=PRESET_KEY,
                    help="묶음을 고르고 '조건 적용'을 누르면 위의 관측 시각이 그 시간대로 바뀝니다.",
                )
            if apply:
                if len(period) != 2:
                    st.warning("조회 기간의 시작일과 종료일을 모두 골라 주세요.")
                else:
                    start, end = period
                    selected_district = "" if district == "서울 전체" else district
                    if selected_district != applied["district"]:
                        reset_map_selection()
                    start_hour, end_hour = hours
                    st.session_state.spot_filters = {
                        "district": selected_district,
                        "start_date": start.isoformat(),
                        "end_date": end.isoformat(),
                        "start_hour": start_hour,
                        "end_hour": end_hour,
                        "min_population": min_population,
                        "day_type": next(key for key, label in DAY_TYPES.items() if label == day_choice),
                    }

    else:
        st.session_state.pop("spot_filter_seed", None)

    filters = st.session_state.spot_filters
    loading = None
    if has_status_poses and filters != st.session_state.get("spot_last_lookup"):
        loading = st.empty()
        with loading.container():
            show_mascot_message("calculating", "선택한 조건으로 행정동 순위를 계산하고 있어요.")
    try:
        rows = get_rows(filters)
    except ValueError as error:
        st.error(str(error))
        st.stop()
    finally:
        if loading is not None:
            loading.empty()
    st.session_state.spot_last_lookup = filters

    rows_by_code = {row["dong_code"]: row for row in rows}
    prior_codes = st.session_state.get("compare_codes", [])
    selected = [code for code in prior_codes if code in rows_by_code]
    st.session_state.compare_codes = selected
    page.run()
    with st.expander("데이터 출처와 기준일"):
        show_data_notes()
    show_map_credit()


if __name__ == "__main__":
    render_app(
        lambda: request_api("/api/options"),
        lambda filters: request_api("/api/compare", filters)["rows"],
        lambda codes, filters: request_api("/api/hourly", {
            "dong_code": codes,
            "start_date": filters["start_date"],
            "end_date": filters["end_date"],
            "day_type": filters["day_type"],
        })["rows"],
        lambda codes, filters: request_api("/api/hourly_ranks", {
            "dong_code": codes,
            "district": filters["district"],
            "start_date": filters["start_date"],
            "end_date": filters["end_date"],
            "day_type": filters["day_type"],
        })["rows"],
    )
