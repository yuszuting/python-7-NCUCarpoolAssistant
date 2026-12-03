
"""
中大共乘小幫手 - 共乘數據分析介面

功能：
1. 共乘整體統計
2. 共乘團狀態分布
3. 熱門目的地與出發地分析
4. 熱門出發時段分析
5. 出發日期需求趨勢
6. 共乘經濟效益分析
7. 個人共乘統計

本模組只負責呈現統計結果，不修改原始共乘資料。
"""

import streamlit as st
import pandas as pd
import altair as alt
import json

from pathlib import Path

from statistics_helper import (
    generate_statistics,
    calculate_personal_statistics
)


# ==================================================
# 1. 數字顯示格式
# ==================================================

def format_number(value, digits=1, suffix=""):
    """將統計數字轉換成適合網頁顯示的格式。"""

    if value is None:
        return "尚無資料"

    return f"{value:,.{digits}f}{suffix}"


def format_money(value):
    """將金額轉換成新台幣顯示格式。"""

    if value is None:
        return "尚無資料"

    return f"NT$ {value:,.0f}"


def format_percentage(value):
    """將百分比轉換成文字格式。"""

    if value is None:
        return "尚無資料"

    return f"{value:.1f}%"


# ==================================================
# 2. 共乘整體統計
# ==================================================

def show_overview(overview):
    """顯示平台整體統計指標。"""

    st.subheader("📋 共乘整體統計")

    col1, col2 = st.columns(2)

    col1.metric(
        "累計共乘團數",
        f"{overview['total_trips']} 團"
    )

    col2.metric(
        "未取消共乘團數",
        f"{overview['valid_trips']} 團"
    )

    col3, col4 = st.columns(2)

    col3.metric(
        "已取消共乘團數",
        f"{overview['cancelled_trips']} 團"
    )


    col4.metric(
        "額滿團數",
        f"{overview['full_trips']} 團"
    )

    col5, col6 = st.columns(2)

    col5.metric(
        "未額滿團數",
        f"{overview['available_trips']} 團"
    )

    col6.metric(
        "共乘參與人次",
        f"{overview['total_people']} 人次"
    )

    col7, col8 = st.columns(2)

    col7.metric(
        "共乘額滿率",
        format_percentage(overview["full_rate"])
    )

    col8.metric(
        "共乘取消率",
        format_percentage(overview["cancellation_rate"])
    )

    col9, col10 = st.columns(2)

    col9.metric(
        "名額使用率",
        format_percentage(overview["occupancy_rate"])
    )

    col10.metric(
        "平均每團人數",
        format_number(
            overview["average_people"],
            digits=2,
            suffix=" 人"
        )
    )

    st.caption(
        "額滿率與名額使用率以未取消共乘團為基礎；"
        "取消率以目前保留的全部共乘團為基礎。"
    )


# ==================================================
# 3. 共乘團狀態圓餅圖
# ==================================================

def show_status_chart(overview):
    """顯示額滿、未額滿及取消團數的分布。"""

    st.subheader("🥧 共乘團狀態分布")

    if overview["total_trips"] == 0:
        st.info("目前尚無共乘資料。")
        return

    data = pd.DataFrame({
        "狀態": [
            "已額滿",
            "未額滿",
            "已取消"
        ],
        "團數": [
            overview["full_trips"],
            overview["available_trips"],
            overview["cancelled_trips"]
        ]
    })

    data = data[data["團數"] > 0].copy()

    if data.empty:
        st.info("目前尚無可顯示的狀態資料。")
        return

    data["比例"] = data["團數"] / data["團數"].sum()

    chart = alt.Chart(data).mark_arc(
        innerRadius=65,
        outerRadius=125
    ).encode(
        theta=alt.Theta(
            "團數:Q"
        ),
        color=alt.Color(
            "狀態:N",
            scale=alt.Scale(
                domain=[
                    "已額滿",
                    "未額滿",
                    "已取消"
                ],
                range=[
                    "#2E86DE",
                    "#27AE60",
                    "#E74C3C"
                ]
            )
        ),
        tooltip=[
            alt.Tooltip("狀態:N"),
            alt.Tooltip("團數:Q"),
            alt.Tooltip("比例:Q", format=".1%")
        ]
    ).properties(
        height=320
    )

    st.altair_chart(
        chart,
        width="stretch"
    )

    st.caption(
        "此圖呈現目前保留資料中，各種共乘團狀態的比例。"
    )


# ==================================================
# 4. 地點統計長條圖
# ==================================================

def show_location_chart(location_data, title, label):
    """顯示熱門出發地或目的地。"""

    st.subheader(title)

    if not location_data:
        st.info("目前尚無未取消共乘團的地點資料。")
        return

    data = pd.DataFrame(
        list(location_data.items()),
        columns=[label, "團數"]
    )

    data = data.sort_values(
        by="團數",
        ascending=False
    )

    chart = alt.Chart(data).mark_bar(
        color="#3498DB",
        cornerRadiusEnd=5
    ).encode(
        x=alt.X(
            "團數:Q",
            title="共乘團數",
            axis=alt.Axis(tickMinStep=1)
        ),
        y=alt.Y(
            f"{label}:N",
            sort="-x",
            title=None
        ),
        tooltip=[
            alt.Tooltip(f"{label}:N"),
            alt.Tooltip("團數:Q")
        ]
    ).properties(
        height=max(220, len(data) * 35)
    )

    st.altair_chart(
        chart,
        width="stretch"
    )

    highest_count = data["團數"].max()

    top_locations = data.loc[
        data["團數"] == highest_count,
        label
    ].tolist()

    st.success(
        f"目前最熱門的{label}："
        f"{'、'.join(top_locations)}"
        f"（各 {highest_count} 團）"
    )


# ==================================================
# 5. 出發時段統計
# ==================================================

def show_time_chart(time_data):
    """分析不同時段的共乘需求。"""

    st.subheader("🕒 熱門出發時段")

    if not time_data or sum(time_data.values()) == 0:
        st.info("目前尚無未取消共乘團的時段資料。")
        return

    data = pd.DataFrame(
        list(time_data.items()),
        columns=["出發時段", "團數"]
    )

    chart = alt.Chart(data).mark_bar(
        color="#8E44AD",
        cornerRadiusTopLeft=4,
        cornerRadiusTopRight=4
    ).encode(
        x=alt.X(
            "出發時段:N",
            sort=list(time_data.keys()),
            title="出發時段",
            axis=alt.Axis(labelAngle=-45)
        ),
        y=alt.Y(
            "團數:Q",
            title="共乘團數",
            axis=alt.Axis(tickMinStep=1)
        ),
        tooltip=[
            "出發時段:N",
            "團數:Q"
        ]
    ).properties(
        height=300
    )

    st.altair_chart(
        chart,
        width="stretch"
    )

    highest_count = data["團數"].max()

    top_times = data.loc[
        data["團數"] == highest_count,
        "出發時段"
    ].tolist()

    st.success(
        "目前共乘需求最多的時段："
        + "、".join(top_times)
    )

    st.caption(
        "將一天分成八個三小時區間，"
        "觀察學生的出發時間分布。"
    )


# ==================================================
# 6. 日期需求趨勢
# ==================================================

def show_date_chart(date_data):
    """顯示不同出發日期的共乘團數。"""

    st.subheader("📈 出發日期需求趨勢")

    if not date_data:
        st.info("目前尚無未取消共乘團的日期資料。")
        return

    data = pd.DataFrame(
        list(date_data.items()),
        columns=["日期", "團數"]
    )

    data["日期"] = pd.to_datetime(
        data["日期"],
        errors="coerce"
    )

    data = data.dropna(
        subset=["日期"]
    ).sort_values("日期")

    if data.empty:
        st.info("目前沒有可分析的日期。")
        return

    chart = alt.Chart(data).mark_line(
        point=True,
        color="#16A085",
        strokeWidth=3
    ).encode(
        x=alt.X(
            "日期:T",
            title="出發日期",
            axis=alt.Axis(format="%m/%d")
        ),
        y=alt.Y(
            "團數:Q",
            title="共乘團數",
            axis=alt.Axis(tickMinStep=1)
        ),
        tooltip=[
            alt.Tooltip(
                "日期:T",
                format="%Y-%m-%d"
            ),
            alt.Tooltip("團數:Q")
        ]
    ).properties(
        height=300
    )

    st.altair_chart(
        chart,
        width="stretch"
    )

    st.caption(
        "依共乘團的預定出發日期統計，"
        "僅顯示有共乘紀錄的日期，並非未來需求預測。"
    )


# ==================================================
# 7. 共乘經濟效益
# ==================================================

def show_fare_statistics(fare):
    """顯示共乘車資及預估節省金額。"""

    st.subheader("💰 共乘經濟效益")

    if fare["fare_trip_count"] == 0:
        st.info(
            "目前尚無已填寫有效車資的未取消共乘團，"
            "因此暫時無法分析車資。"
        )
        return

    col1, col2 = st.columns(2)

    col1.metric(
        "已填車資團數",
        f"{fare['fare_trip_count']} 團"
    )

    col2.metric(
        "共乘總車資",
        format_money(fare["total_fare"])
    )

    col3, col4 = st.columns(2)

    col3.metric(
        "車資統計人次",
        f"{fare['total_people']} 人次"
    )


    col4.metric(
        "平均每人車資",
        format_money(
            fare["average_fare_per_person"]
        )
    )

    col5, col6 = st.columns(2)

    col5.metric(
        "預估總節省金額",
        format_money(
            fare["estimated_total_savings"]
        )
    )

    col6.metric(
        "平均每人預估節省",
        format_money(
            fare["estimated_average_savings"]
        )
    )

    with st.expander("📖 車資與節省金額計算方式"):

        st.markdown("**平均每人車資**")

        st.latex(
            r"\frac{\text{Total Fare}}"
            r"{\text{Total Participants}}"
        )

        st.markdown("**單團預估節省金額**")

        st.latex(
            r"S=F(n-1)"
        )

        st.write(
            "F 為單團總車資，n 為該團目前共乘人數。"
        )

        st.write(
            "例如總車資 600 元，3 人共乘，"
            "假設每個人原本都需要獨自支付 600 元，"
            "則每人共乘車資為 200 元，"
            "全團預估節省金額為 1,200 元。"
        )

    st.caption(
        "節省金額為假設每人原本皆單獨叫車的估算結果，"
        "並非實際付款或 Uber 官方報價。"
    )


# ==================================================
# 8. 個人共乘統計
# ==================================================

def show_personal_statistics(trips, name):
    """顯示目前登入者的個人共乘數據。"""

    st.subheader("👤 我的共乘統計")

    if not name:
        st.info(
            "請先在左側輸入名字及四位數代碼，"
            "即可查看個人共乘統計。"
        )
        return

    personal = calculate_personal_statistics(
        trips,
        name
    )

    st.write(f"目前使用者：{name}")


    st.metric(
        "個人共乘團數",
        f"{personal['total_trips']} 團"
    )

    col2, col3 = st.columns(2)

    col2.metric(
        "預估個人車資",
        format_money(
            personal["estimated_expense"]
        )
    )

    col3.metric(
        "預估個人節省金額",
        format_money(
            personal["estimated_savings"]
        )
    )

    st.caption(
        "個人統計以目前保留的共乘紀錄及人數計算，"
        "不代表實際搭乘或付款紀錄。"
    )


# ==================================================
# 9. 統計指標說明
# ==================================================

def show_statistics_explanation():
    """提供統計指標的定義與計算公式。"""

    with st.expander("📚 統計指標與計算公式"):

        st.markdown("### 共乘額滿率")

        st.latex(
            r"\frac{N_{\mathrm{full}}}"
            r"{N_{\mathrm{valid}}}\times 100\%"
        )

        st.write(
            "未取消共乘團中，已達到目標人數的比例。"
        )

        st.markdown("### 共乘取消率")

        st.latex(
            r"\frac{N_{\mathrm{cancelled}}}"
            r"{N_{\mathrm{total}}}\times 100\%"
        )

        st.write(
            "已取消共乘團占全部保留共乘團的比例。"
        )

        st.markdown("### 平均每團人數")

        st.latex(
            r"\bar{x}=\frac{1}{n}"
            r"\sum_{i=1}^{n}x_i"
        )

        st.write(
            "未取消共乘團的總參與人次除以團數。"
        )

        st.markdown("### 名額使用率")

        st.latex(
            r"\frac{\sum_{i=1}^{n}x_i}"
            r"{\sum_{i=1}^{n}c_i}"
            r"\times 100\%"
        )

        st.write(
            "目前參與人次占各團目標總名額的比例。"
        )

        st.info(
            "未取消不代表已完成搭乘。"
            "目前平台沒有實際搭乘完成與付款紀錄，"
            "因此以上指標主要用於分析共乘需求及媒合狀況。"
        )


# ==================================================
# 10. 統計分析主頁面
# ==================================================

def show_statistics_page(trips, name=""):
    """整合所有統計指標與圖表，支援資料來源切換。"""

    st.header("📊 共乘數據分析")

    st.caption(
        "透過共乘資料分析學生交通需求、"
        "共乘媒合狀況與預估經濟效益。"
    )

    # ==============================================
    # 1. 選擇統計資料來源
    # ==============================================

    data_source = st.radio(
        "選擇分析資料來源",
        [
            "實際共乘資料",
            "模擬共乘資料"
        ],
        horizontal=True,
        key="statistics_data_source"
    )

    analysis_trips = trips

    if data_source == "模擬共乘資料":

        demo_file = (
            Path(__file__).resolve().parent
            / "trips_demo.json"
        )

        try:

            with open(
                demo_file,
                "r",
                encoding="utf-8"
            ) as file:

                analysis_trips = json.load(file)

            if not isinstance(analysis_trips, list):
                raise ValueError("模擬資料格式錯誤")

            st.warning(
                f"目前使用 {len(analysis_trips)} 筆模擬共乘資料，"
                "僅供功能展示與測試，並非實際使用紀錄。"
            )

        except FileNotFoundError:

            st.error(
                "找不到 trips_demo.json，"
                "請先執行 python3 generate_demo_data.py。"
            )

            return

        except (OSError, ValueError) as error:

            st.error(
                f"無法讀取模擬資料：{error}"
            )

            return

    else:

        st.caption(
            "目前使用網站實際保留的共乘資料。"
        )

    # ==============================================
    # 2. 更新統計資料
    # ==============================================

    if st.button(
        "🔄 更新統計資料",
        key="refresh_statistics"
    ):
        st.rerun()

    st.divider()

    # ==============================================
    # 3. 計算統計結果
    # ==============================================

    statistics = generate_statistics(
        analysis_trips
    )

    overview = statistics["overview"]

    if overview["total_trips"] == 0:

        st.info(
            "目前尚無共乘紀錄，"
            "建立共乘團後即可查看統計結果。"
        )

    # ==============================================
    # 4. 共乘整體統計
    # ==============================================

    show_overview(overview)

    st.divider()

    # ==============================================
    # 5. 共乘團狀態分布
    # ==============================================

    show_status_chart(overview)

    st.divider()

    # ==============================================
    # 6. 熱門目的地與出發地
    # ==============================================

    show_location_chart(
        statistics["destinations"],
        "📍 熱門目的地",
        "目的地"
    )

    show_location_chart(
        statistics["starts"],
        "🚏 熱門出發地",
        "出發地"
    )

    st.divider()

    # ==============================================
    # 7. 出發時段與日期需求
    # ==============================================

    show_time_chart(
        statistics["times"]
    )

    show_date_chart(
        statistics["dates"]
    )

    st.divider()

    # ==============================================
    # 8. 共乘經濟效益
    # ==============================================

    show_fare_statistics(
        statistics["fare"]
    )

    st.divider()

    # ==============================================
    # 9. 個人共乘統計
    # ==============================================

    if data_source == "模擬共乘資料":

        st.caption(
            "以下為模擬人物的個人統計，"
            "不代表真實使用者的共乘紀錄。"
        )

        demo_names = set()

        for trip in analysis_trips:

            organizer = trip.get("organizer", "")

            if organizer:
                demo_names.add(organizer)

            for member in trip.get("members", []):
                demo_names.add(member)

        demo_names = sorted(demo_names)

        if demo_names:

            demo_name = st.selectbox(
                "選擇模擬同學",
                demo_names,
                key="statistics_demo_name"
            )

            show_personal_statistics(
                analysis_trips,
                demo_name
            )

        else:

            st.info("目前沒有模擬人物資料。")

    else:

        show_personal_statistics(
            analysis_trips,
            name
        )

    st.divider()

    # ==============================================
    # 10. 統計公式與指標說明
    # ==============================================

    show_statistics_explanation()

    # ==============================================
    # 11. 資料來源說明
    # ==============================================

    st.caption(
        f"資料來源：{data_source}。"
        "本頁僅進行統計分析，不修改原始資料。"
    )