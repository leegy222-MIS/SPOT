"""Show district boundaries and connect map clicks to the analysis filters."""

from html import escape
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


def pin_layers(pin):
    """선택한 행정동 위치에 점과 📍, 동 이름을 얹는 지도 레이어."""
    data = alt.InlineData(values=[{
        "longitude": pin["longitude"], "latitude": pin["latitude"],
        "dong": pin["name"], "district": pin["district"],
    }])
    base = alt.Chart(data)
    position = {"longitude": "longitude:Q", "latitude": "latitude:Q"}
    tooltip = [alt.Tooltip("dong:N", title="행정동"), alt.Tooltip("district:N", title="자치구")]
    dot = base.mark_circle(size=46, color="#b8402a", stroke="#ffffff", strokeWidth=1.5).encode(
        **position, tooltip=tooltip,
    )
    marker = base.mark_text(text="📍", fontSize=24, dy=-13).encode(**position, tooltip=tooltip)
    # 진한 배경(선택한 구)에서도 읽히도록 흰 테두리 글자를 먼저 깔고 그 위에 같은 글자를 올린다.
    text = {"fontSize": 12, "fontWeight": 700, "dy": -34}
    halo = base.mark_text(color="#ffffff", stroke="#ffffff", strokeWidth=4, strokeJoin="round", **text).encode(
        **position, text="dong:N",
    )
    name = base.mark_text(color="#7a2517", **text).encode(**position, text="dong:N")
    return dot + marker + halo + name


def show_district_map(districts, current, has_poses, pin=None):
    caption = (
        "자치구를 눌러 행정동 순위를 좁혀 보세요."
        if len(districts) > 1 else f"교차 실행 샘플은 {districts[0]}만 조회할 수 있습니다."
    )
    if has_poses:
        st.html(
            '<div class="spot-mascot-heading"><div><h2 class="spot-section-title">서울 자치구 지도</h2>'
            f'<p>{escape(caption)}</p></div>'
            '<span class="spot-pose spot-pose--survey" aria-hidden="true"></span></div>'
        )
    else:
        st.html('<h2 class="spot-section-title">서울 자치구 지도</h2>')
        st.caption(caption)

    with st.container(key="spot_map"):
        try:
            boundaries = load_boundaries()
        except (OSError, ValueError, KeyError):
            st.warning("지도를 불러오지 못했습니다. 상단의 자치구 선택으로 조회할 수 있습니다.")
        else:
            records = []
            for feature in boundaries:
                props = feature["properties"]
                district = props["district"]
                available = district in districts
                selected = district == current
                records.append({
                    **feature,
                    "district": district,
                    "longitude": props["label_lon"],
                    "latitude": props["label_lat"],
                    "fill": "#18594f" if selected else "#cedee5" if available else "#e7e3d9",
                    "text_color": "#ffffff" if selected else "#253f4e" if available else "#53594f",
                    "access": "선택한 자치구" if selected else "조회 가능" if available else "샘플 범위 밖",
                })
            base = alt.Chart(alt.InlineData(values=records))
            pick = alt.selection_point(name="district_pick", fields=["district"], toggle=False, clear=False)
            hover = alt.selection_point(
                name="district_hover", fields=["district"], on="pointerover", clear="pointerout", empty=False,
            )
            shapes = base.mark_geoshape(strokeWidth=1.3, cursor="pointer").encode(
                color=alt.Color("fill:N", scale=None, legend=None),
                stroke=alt.condition(hover, alt.value("#427384"), alt.value("#f7fafb")),
                tooltip=[alt.Tooltip("district:N", title="자치구"), alt.Tooltip("access:N", title="조회")],
            ).add_params(hover)
            # 핀이 있으면 구 이름을 연하게 해서 핀의 동 이름이 겹쳐도 잘 보이게 한다.
            labels = base.mark_text(fontSize=10, fontWeight=600, cursor="pointer", opacity=.5 if pin else 1).encode(
                longitude="longitude:Q", latitude="latitude:Q", text="district:N",
                color=alt.Color("text_color:N", scale=None, legend=None),
            )
            layers = shapes + labels
            if pin:
                layers = layers + pin_layers(pin)
            chart = (
                layers.project(type="mercator").add_params(pick)
                .properties(height=316)
                .configure(background="transparent", padding={"left": 8, "right": 8, "top": 12, "bottom": 12})
                .configure_view(strokeWidth=0)
            )
            key = f"spot_district_map_{st.session_state.get('spot_map_version', 0)}"
            st.altair_chart(
                chart, width="stretch", theme=None, key=key, selection_mode="district_pick",
                on_select=lambda: select_district(key, districts),
            )

    if len(districts) > 1 and current:
        st.button("서울 전체 보기", on_click=reset_district)


def show_map_credit():
    with st.container(key="spot_map_footer"):
        st.caption(
            "지도 경계: [통계청 SGIS](https://sgis.kostat.go.kr) 공공누리 제1유형 자료를 "
            "[vuski/admdongkor](https://github.com/vuski/admdongkor)에서 가공했습니다. "
            "자치구로 병합·단순화했고, 핀 위치는 같은 자료의 행정동 경계에서 구한 대표점입니다. "
            "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)"
        )
