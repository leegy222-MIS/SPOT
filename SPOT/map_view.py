"""Show district boundaries and connect map clicks to the analysis filters."""

import json
from pathlib import Path

import altair as alt
import streamlit as st

DISTRICT_WIDGET_KEY = "spot_region_control"
MAP_FILE = Path(__file__).resolve().parent / "data" / "maps" / "seoul-districts.geojson"


@st.cache_data
def load_boundaries():
    return json.loads(MAP_FILE.read_text(encoding="utf-8"))["features"]


def reset_map_selection():
    st.session_state.spot_map_version = st.session_state.get("spot_map_version", 0) + 1


def set_district(district):
    st.session_state.spot_filters = {**st.session_state.spot_filters, "district": district}
    st.session_state[DISTRICT_WIDGET_KEY] = district or "서울 전체"


def reset_district():
    set_district("")
    reset_map_selection()


def select_district(chart_key, districts):
    event = st.session_state.get(chart_key, {})
    selection = event.get("selection", {}).get("district_pick", [])
    if selection:
        district = selection[0].get("district")
        if district in districts:
            set_district(district)


def show_district_map(rows, districts, current):
    st.subheader("서울 자치구 지도")
    st.caption("지도에서 자치구를 선택하면 상단 조회 조건과 후보 탐색의 순위표가 바뀝니다.")
    map_column, results_column = st.columns((2.25, 1), gap="large")

    with map_column:
        try:
            boundaries = load_boundaries()
        except (OSError, ValueError, KeyError):
            st.warning("지도 파일을 불러오지 못했습니다. 상단의 자치구 선택으로 조회할 수 있습니다.")
        else:
            records = []
            for feature in boundaries:
                props = feature["properties"]
                district = props["district"]
                available = district in districts
                records.append({
                    **feature,
                    "district": district,
                    "longitude": props["label_lon"],
                    "latitude": props["label_lat"],
                    "fill": "#315a56" if district == current else "#dbe5df" if available else "#edeae0",
                    "text_color": "#ffffff" if district == current else "#213c37" if available else "#666658",
                    "access": "조회 가능" if available else "샘플 범위 밖",
                })
            base = alt.Chart(alt.InlineData(values=records))
            pick = alt.selection_point(name="district_pick", fields=["district"], toggle=False, clear=False)
            shapes = base.mark_geoshape(stroke="#f8f6ee", strokeWidth=1.4, cursor="pointer").encode(
                color=alt.Color("fill:N", scale=None, legend=None),
                tooltip=[alt.Tooltip("district:N", title="자치구"), alt.Tooltip("access:N", title="조회")],
            )
            labels = base.mark_text(fontSize=11, fontWeight=600, cursor="pointer").encode(
                longitude="longitude:Q", latitude="latitude:Q", text="district:N",
                color=alt.Color("text_color:N", scale=None, legend=None),
            )
            chart = (shapes + labels).project(type="mercator").add_params(pick).properties(height=360)
            key = f"spot_district_map_{st.session_state.get('spot_map_version', 0)}"
            st.altair_chart(
                chart, width="stretch", key=key, selection_mode="district_pick",
                on_select=lambda: select_district(key, districts),
            )
            st.caption(
                "통계청 SGIS의 공공누리 제1유형 경계를 vuski/admdongkor에서 가공한 자료입니다. "
                "자치구로 병합·단순화했습니다. "
                "[통계청 SGIS](https://sgis.kostat.go.kr) · "
                "[vuski/admdongkor](https://github.com/vuski/admdongkor) · "
                "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)"
            )

    with results_column.container(border=True):
        st.subheader(current or "서울 전체")
        if len(districts) > 1:
            st.button("서울 전체 보기", disabled=not current, on_click=reset_district, width="stretch")
        else:
            st.caption(f"키 없는 샘플의 조회 범위는 {districts[0]}입니다.")
        if not rows:
            st.info("현재 조회 조건에 맞는 행정동이 없습니다.")
        elif any(row["rank"] is not None for row in rows):
            st.markdown("**초안 순위 상위 후보**")
            for row in [item for item in rows if item["rank"] is not None][:3]:
                st.write(f"{row['rank']}위 · {row['dong_name']} ({row['district']})")
            st.caption("전체 결과와 상세 수치는 후보 탐색 탭에서 확인할 수 있습니다.")
        else:
            st.caption("현재 조건에 숫자로 확인된 생활인구가 없어 순위를 표시할 수 없습니다.")
