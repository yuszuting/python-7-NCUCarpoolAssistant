"""中大共乘小幫手 Streamlit 網頁。"""

from datetime import date, datetime, time, timedelta

import streamlit as st

from ai_helper import parse_request
from config import (
    DESTINATIONS,
    ROUTE_MINUTES,
    TIME_PERIODS,
    TIME_TOLERANCE_MINUTES,
    TRAIN_BUFFER_MINUTES,
)
from trip_data import (
    DATA_FILE,
    accept_trip,
    calculate_fare_per_member,
    cancel_acceptance,
    cancel_trip,
    calculate_departure_time,
    create_trip,
    delete_user_data,
    expire_old_trips,
    get_remaining_seats,
    get_user_trips,
    join_trip,
    leave_trip,
    load_trips,
    save_trips,
    search_trips,
    taiwan_now,
    verify_user_identity,
)

st.set_page_config(page_title="中大共乘小幫手", page_icon="🚗", layout="centered")

# 讓課程 Demo 在一般筆電螢幕上保持清楚可讀，不使用整個寬螢幕。
st.markdown(
    """
    <style>
    .block-container {
        max-width: 980px;
        padding-top: 2rem;
        padding-left: 2.5rem;
        padding-right: 2.5rem;
    }
    html, body, [class*="css"] {
        font-size: 18px;
    }
    .stTextInput input, .stTextArea textarea, .stNumberInput input,
    .stSelectbox, .stDateInput input, .stTimeInput input {
        font-size: 18px;
    }
    button {
        font-size: 18px !important;
        min-height: 44px;
    }
    .stTabs [data-baseweb="tab"] {
        font-size: 18px;
        font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def display_trip(trip, show_contact=False, conditions=None):
    """顯示一張行程資訊卡。"""
    st.markdown(
        "**"
        + trip["date"]
        + " "
        + trip["time"]
        + "｜"
        + trip["start_place"]
        + " → "
        + trip["destination"]
        + "**"
    )
    initiator_name = trip.get("initiator_name", trip.get("driver_name", ""))
    st.write("發起人：" + initiator_name)
    if trip.get("driver_name"):
        st.write("司機：" + trip["driver_name"])
    else:
        st.warning("目前尚未有司機接單")
    st.write(
        "目前乘客："
        + str(len(trip["members"]))
        + " 人｜剩餘座位："
        + str(get_remaining_seats(trip))
        + " 位"
    )
    if conditions and conditions.get("time"):
        trip_time = datetime.strptime(trip["time"], "%H:%M")
        trip_minutes = trip_time.hour * 60 + trip_time.minute
        desired_time = datetime.strptime(conditions["time"], "%H:%M")
        desired_minutes = desired_time.hour * 60 + desired_time.minute
        if trip_minutes < desired_minutes:
            time_word = "早"
        elif trip_minutes > desired_minutes:
            time_word = "晚"
        else:
            time_word = "剛好"
        st.caption("比希望時間" + time_word + " " + str(abs(trip_minutes - desired_minutes)) + " 分鐘")
    elif conditions and conditions.get("latest_departure"):
        trip_time = datetime.strptime(trip["time"], "%H:%M")
        latest_time = datetime.strptime(conditions["latest_departure"], "%H:%M")
        difference = int(
            (latest_time - trip_time).total_seconds() // 60
        )
        st.caption("比最晚出發時間早 " + str(difference) + " 分鐘")
    if show_contact:
        st.write("已加入乘客：" + (", ".join(
            [member["name"] for member in trip["members"]]
        ) or "目前還沒有人"))

    fare_per_member, organizer_remainder = calculate_fare_per_member(trip)
    st.write("總車資：" + str(trip["total_fare"]) + " 元")
    if fare_per_member is None:
        st.caption("尚無乘客，無法計算每人金額。")
    else:
        st.write(
            "每位乘客先付 "
            + str(fare_per_member)
            + " 元；發起人吸收餘額 "
            + str(organizer_remainder)
            + " 元。"
        )
    if show_contact:
        st.write("司機 LINE ID：" + (trip["driver_line_id"] or "未提供"))
    if trip.get("status") == "cancelled":
        st.error("此行程已取消。原因：" + (trip.get("cancel_reason") or "未提供"))


def display_trip_actions(trip, user_name, user_code, key_prefix):
    """顯示司機接單及學生加入的按鈕。"""
    if (
        trip.get("trip_type") == "student_request"
        and not trip.get("driver_name")
        and user_name
        and user_code
    ):
        if st.button(
            "司機接單",
            key=key_prefix + "_accept_" + trip["trip_id"],
        ):
            st.session_state["accepting_trip_id"] = trip["trip_id"]
            st.session_state["accepting_key_prefix"] = key_prefix

        accepting_id = st.session_state.get("accepting_trip_id")
        accepting_prefix = st.session_state.get("accepting_key_prefix")
        if accepting_id == trip["trip_id"] and accepting_prefix == key_prefix:
            accept_line_id = st.text_input(
                "司機接單用 LINE ID（Demo 可填假資料）",
                key=key_prefix + "_accept_line_" + trip["trip_id"],
            )
            if st.button(
                "確認接單",
                key=key_prefix + "_confirm_accept_" + trip["trip_id"],
            ):
                _, accept_message = accept_trip(
                    trip["trip_id"],
                    user_name,
                    user_code,
                    accept_line_id,
                )
                if accept_message == "司機接單成功。":
                    st.session_state.pop("accepting_trip_id", None)
                    st.session_state.pop("accepting_key_prefix", None)
                    st.session_state["accept_success"] = trip["trip_id"]
                    st.rerun()
                else:
                    st.error(accept_message)

    if st.button(
        "加入此團",
        key=key_prefix + "_join_" + trip["trip_id"],
        disabled=not user_name or not user_code,
    ):
        _, message = join_trip(
            trip["trip_id"], user_name, user_code
        )
        if message == "加入成功。":
            st.session_state["join_success"] = trip["trip_id"]
            st.rerun()
        else:
            st.error(message)


def build_search_conditions(search_date, destination, mode, selected_time, period):
    """把手動確認的日期、地點和時間選項組成搜尋條件。"""
    conditions = {
        "date": search_date.isoformat(),
        "destination": destination,
        "time_tolerance": TIME_TOLERANCE_MINUTES,
    }
    if mode == "指定時間":
        conditions["time"] = selected_time.strftime("%H:%M")
    elif mode == "指定時段":
        conditions["time_period"] = period
    else:
        route_minutes = ROUTE_MINUTES.get(destination)
        if route_minutes is None:
            raise ValueError(
                "這個目的地的車程分鐘數尚未查證。請先在 config.py 填入，"
                "或改用指定時間／時段搜尋。"
            )
        train_time = selected_time
        try:
            latest_departure = calculate_departure_time(
                train_time.strftime("%H:%M"),
                route_minutes,
                TRAIN_BUFFER_MINUTES,
            )
        except ValueError as error:
            raise ValueError(
                "最晚出發時間落在前一天；目前原型不支援跨日趕車搜尋，"
                "請改用指定時間搜尋。"
            ) from error
        conditions["latest_departure"] = latest_departure
        conditions["train_time"] = train_time.strftime("%H:%M")
    return conditions


def main():
    """顯示頁面並處理使用者操作。"""
    st.title("🚗 中大共乘小幫手")
    st.caption(
        "課程原型：使用假資料測試。四位數代碼不是正式身份驗證，"
        "請勿輸入真實電話、身分證號或其他敏感資料。"
    )

    try:
        trips = expire_old_trips(load_trips())
        save_trips(trips)
    except (OSError, ValueError) as error:
        st.error("讀取行程資料失敗：" + str(error))
        st.stop()

    with st.sidebar:
        st.header("Demo 使用者")
        user_name = st.text_input("姓名（請用假姓名）", key="user_name")
        user_code = st.text_input(
            "四位數操作代碼", type="password", max_chars=4, key="user_code"
        )
        st.caption("加入、退出、取消及刪除資料時會使用這組姓名和代碼。")

    publish_tab, search_tab, mine_tab = st.tabs(
        ["發布共乘團", "搜尋與加入", "我的行程／資料"]
    )

    with publish_tab:
        st.subheader("建立共乘團")
        st.info("請使用假姓名及假 LINE ID。只有已加入的團員會在「我的行程」看到司機 LINE ID。")
        if st.session_state.get("publish_success"):
            st.success("✅ 共乘團建立成功！")
            st.caption(
                "剛建立的行程編號："
                + st.session_state["publish_success"]
            )
        today = taiwan_now().date()
        default_date = today + timedelta(days=1)
        default_publish_date = st.session_state.get("publish_date", default_date)
        default_publish_destination = st.session_state.get(
            "publish_destination", DESTINATIONS[0]
        )
        if default_publish_destination not in DESTINATIONS:
            default_publish_destination = DESTINATIONS[0]
        with st.form("publish_trip"):
            publish_type = st.radio(
                "我要發布什麼？",
                ["學生共乘需求", "司機可接行程"],
                horizontal=True,
            )
            initiator_name = st.text_input("發起人姓名（請用假姓名）", value=user_name)
            initiator_code = st.text_input(
                "發起人四位數代碼", type="password", max_chars=4
            )
            trip_date = st.date_input(
                "出發日期",
                value=default_publish_date,
                min_value=taiwan_now().date(),
            )
            trip_time = st.time_input("固定出發時間", value=time(8, 30))
            start_place = st.text_input("出發地點", value="中大正門")
            destination = st.selectbox(
                "目的地",
                DESTINATIONS,
                index=DESTINATIONS.index(default_publish_destination),
            )
            capacity = st.number_input(
                "可搭乘乘客人數（不含司機）",
                min_value=1,
                max_value=8,
                value=3,
                step=1,
            )
            total_fare = st.number_input(
                "整團總車資（元）", min_value=0, value=0, step=50
            )
            if publish_type == "司機可接行程":
                driver_name = initiator_name
                driver_line_id = st.text_input("司機 LINE ID（Demo 請填假資料）")
            else:
                driver_name = ""
                driver_line_id = ""
            st.caption(
                "學生需求不需填司機資訊，司機可之後接單。"
                "不要填電話或身分證號。"
            )
            publish_clicked = st.form_submit_button("建立共乘團")

        if publish_clicked:
            trip_data = {
                "trip_type": (
                    "driver_trip"
                    if publish_type == "司機可接行程"
                    else "student_request"
                ),
                "initiator_name": initiator_name,
                "initiator_code": initiator_code,
                "driver_name": driver_name,
                "driver_code": initiator_code,
                "date": trip_date.isoformat(),
                "time": trip_time.strftime("%H:%M"),
                "start_place": start_place,
                "destination": destination,
                "capacity": capacity,
                "total_fare": total_fare,
                "driver_line_id": driver_line_id,
            }
            try:
                trips = create_trip(trips, trip_data)
                save_trips(trips)
                st.session_state["publish_success"] = trips[-1]["trip_id"]
                st.success("✅ 共乘團建立成功！")
                st.caption(
                    "剛建立的行程編號："
                    + st.session_state["publish_success"]
                )
            except (OSError, ValueError) as error:
                st.session_state.pop("publish_success", None)
                st.error(str(error))

    with search_tab:
        st.subheader("用一句話找行程")
        if st.session_state.get("accept_success"):
            st.success("✅ 司機接單成功！")
            st.caption("已接下行程：" + st.session_state["accept_success"])
        if st.session_state.get("join_success"):
            st.success("✅ 加入共乘團成功！")
            st.caption("已加入行程：" + st.session_state["join_success"])

        st.markdown("#### 目前可參考的共乘團")
        available_trips = []
        for trip in load_trips():
            if trip.get("status") == "open" and get_remaining_seats(trip) > 0:
                available_trips.append(trip)
        available_trips.sort(
            key=lambda trip: trip["date"] + " " + trip["time"]
        )

        if available_trips:
            st.caption(
                "以下是尚未額滿、尚未取消或過期的共乘需求與共乘行程。"
            )
            for trip in available_trips:
                with st.container(border=True):
                    display_trip(trip)
                    display_trip_actions(
                        trip,
                        user_name,
                        user_code,
                        "browse",
                    )
        else:
            st.info("目前還沒有可加入的共乘團，可以先發布需求或行程。")

        st.divider()
        st.write("例：「明天早上要去高鐵，想趕 9:30 的車」")
        query = st.text_area("下山需求", key="natural_query")
        if st.button("請 AI 整理條件", key="parse_ai"):
            st.session_state.pop("ai_conditions", None)
            try:
                parsed_conditions = parse_request(query, taiwan_now().date())
                st.session_state["ai_conditions"] = parsed_conditions
                st.success("AI 已整理條件，請確認或修改後再搜尋。")
            except ValueError as error:
                st.warning(str(error))

        saved_conditions = st.session_state.get("ai_conditions", {})
        if saved_conditions:
            st.write("AI 整理結果（仍需自行確認）：")
            st.json(saved_conditions)

        st.markdown("#### 確認搜尋條件")
        today = taiwan_now().date()
        try:
            suggested_date = date.fromisoformat(saved_conditions.get("date", ""))
        except ValueError:
            suggested_date = today
        if suggested_date < today:
            suggested_date = today

        with st.form("search_form"):
            selected_date = st.date_input(
                "希望出發日期",
                value=suggested_date,
                min_value=taiwan_now().date(),
            )
            default_destination = saved_conditions.get("destination")
            if default_destination not in DESTINATIONS:
                default_destination = DESTINATIONS[0]
            selected_destination = st.selectbox(
                "目的地",
                DESTINATIONS,
                index=DESTINATIONS.index(default_destination),
            )

            if saved_conditions.get("train_time"):
                default_mode = "趕車"
            elif saved_conditions.get("time"):
                default_mode = "指定時間"
            else:
                default_mode = "指定時段"
            mode_options = ["指定時間", "指定時段", "趕車"]
            mode = st.radio(
                "時間需求",
                mode_options,
                index=mode_options.index(default_mode),
                horizontal=True,
            )

            suggested_time_text = (
                saved_conditions.get("train_time")
                or saved_conditions.get("time")
                or "08:30"
            )
            try:
                suggested_time = time.fromisoformat(suggested_time_text)
            except ValueError:
                suggested_time = time(8, 30)
            selected_time = st.time_input("時間／搭車時間", value=suggested_time)
            default_period = saved_conditions.get("time_period", "早上")
            if default_period not in TIME_PERIODS:
                default_period = "早上"
            selected_period = st.selectbox(
                "時段（選指定時段時使用）",
                list(TIME_PERIODS.keys()),
                index=list(TIME_PERIODS.keys()).index(default_period),
            )
            st.caption(
                "指定時間採前後 "
                + str(TIME_TOLERANCE_MINUTES)
                + " 分鐘；時段預設為早上 06–12、下午 12–18、晚上 18–24。"
            )
            search_clicked = st.form_submit_button("搜尋共乘團")

        if search_clicked:
            try:
                conditions = build_search_conditions(
                    selected_date,
                    selected_destination,
                    mode,
                    selected_time,
                    selected_period,
                )
                if mode == "趕車":
                    st.info(
                        "計算方式：搭車時間 "
                        + selected_time.strftime("%H:%M")
                        + " − 已查證車程 "
                        + str(ROUTE_MINUTES[selected_destination])
                        + " 分鐘 − 固定緩衝 "
                        + str(TRAIN_BUFFER_MINUTES)
                        + " 分鐘。最晚出發 "
                        + conditions["latest_departure"]
                        + "；這不是準時抵達保證。"
                    )
                results = search_trips(load_trips(), conditions)
                st.session_state["last_conditions"] = conditions
                st.session_state["search_results"] = [
                    trip["trip_id"] for trip in results
                ]
                if results:
                    st.session_state.pop("suggested_trip", None)
                    st.success("找到 " + str(len(results)) + " 個符合條件的共乘團。")
                else:
                    st.info("目前沒有符合條件的行程，可改條件或建立新團。")
                    st.session_state["suggested_trip"] = conditions
            except ValueError as error:
                st.error(str(error))

        last_conditions = st.session_state.get("last_conditions")
        if last_conditions:
            current_trips = load_trips()
            results = search_trips(current_trips, last_conditions)
            if results:
                for trip in results:
                    with st.container(border=True):
                        display_trip(trip, conditions=last_conditions)
                        if (
                            trip.get("trip_type") == "student_request"
                            and not trip.get("driver_name")
                            and user_name
                            and user_code
                        ):
                            if st.button(
                                "司機接單",
                                key="accept_" + trip["trip_id"],
                            ):
                                st.session_state["accepting_trip_id"] = trip["trip_id"]
                                st.rerun()

                            if st.session_state.get("accepting_trip_id") == trip["trip_id"]:
                                accept_line_id = st.text_input(
                                    "司機接單用 LINE ID（Demo 可填假資料）",
                                    key="accept_line_id_" + trip["trip_id"],
                                )
                                if st.button(
                                    "確認接單",
                                    key="confirm_accept_" + trip["trip_id"],
                                ):
                                    _, accept_message = accept_trip(
                                        trip["trip_id"],
                                        user_name,
                                        user_code,
                                        accept_line_id,
                                    )
                                    if accept_message == "司機接單成功。":
                                        st.session_state.pop(
                                            "accepting_trip_id", None
                                        )
                                        st.session_state["accept_success"] = trip["trip_id"]
                                        st.rerun()
                                    else:
                                        st.error(accept_message)
                        if st.button(
                            "加入此團",
                            key="join_" + trip["trip_id"],
                            disabled=not user_name or not user_code,
                        ):
                            updated_trips, message = join_trip(
                                trip["trip_id"], user_name, user_code
                            )
                            st.session_state["last_conditions"] = last_conditions
                            if message == "加入成功。":
                                st.session_state["join_success"] = trip["trip_id"]
                                st.rerun()
                            else:
                                st.session_state.pop("join_success", None)
                                st.error(message)
            elif st.session_state.get("search_results") is not None:
                st.info("目前沒有符合條件的行程，可改條件或建立新團。")

        suggested_trip = st.session_state.get("suggested_trip")
        if suggested_trip:
            st.markdown("#### 用搜尋條件建立新團")
            if st.button("把已確認的搜尋條件帶到發布表單", key="use_search_for_publish"):
                st.session_state["publish_date"] = date.fromisoformat(
                    suggested_trip["date"]
                )
                st.session_state["publish_destination"] = suggested_trip["destination"]
                st.info("條件已準備好。請切換到「發布共乘團」並再次確認。")
                st.rerun()

    with mine_tab:
        st.subheader("我的行程")
        if st.session_state.get("leave_success"):
            st.success("✅ 退出共乘團成功！")
            st.caption("已釋出行程：" + st.session_state["leave_success"])
        if st.session_state.get("delete_success"):
            st.success("✅ 成功刪除你的 Demo 資料！")
            st.caption(st.session_state["delete_success"])
        if st.session_state.get("cancel_success"):
            st.success("✅ 共乘團取消成功！")
            st.caption("已取消行程：" + st.session_state["cancel_success"])
        if st.session_state.get("cancel_acceptance_success"):
            st.success("✅ 已取消接單，學生共乘需求仍保留。")
            st.caption("已取消行程：" + st.session_state["cancel_acceptance_success"])
        if not user_name:
            st.info("請先在左側輸入姓名，才會顯示個人行程。")
        else:
            user_trips = load_trips()
            if not verify_user_identity(user_trips, user_name, user_code):
                st.warning("請輸入建立或加入行程時使用的正確姓名與四位數代碼。")
                driver_trips = []
                member_trips = []
            else:
                driver_trips, member_trips = get_user_trips(user_trips, user_name)
                if driver_trips:
                    st.markdown("#### 我建立的行程")
                    for trip in driver_trips:
                        with st.container(border=True):
                            display_trip(trip, show_contact=True)
                            if (
                                trip.get("trip_type") == "accepted_request"
                                and trip.get("status") == "open"
                                and trip.get("driver_name") == user_name
                            ):
                                cancel_reason = ""
                                if trip["members"]:
                                    cancel_reason = st.text_input(
                                        "取消接單原因（已有乘客時必填）",
                                        key="cancel_acceptance_reason_" + trip["trip_id"],
                                    )
                                if st.button(
                                    "取消接單",
                                    key="cancel_acceptance_" + trip["trip_id"],
                                ):
                                    _, message = cancel_acceptance(
                                        trip["trip_id"],
                                        user_name,
                                        user_code,
                                        cancel_reason,
                                    )
                                    if message == "已取消接單，學生共乘需求仍保留。":
                                        st.session_state["cancel_acceptance_success"] = (
                                            trip["trip_id"]
                                        )
                                        st.rerun()
                                    else:
                                        st.error(message)
                if member_trips:
                    st.markdown("#### 我加入的行程")
                    for trip in member_trips:
                        with st.container(border=True):
                            display_trip(trip, show_contact=True)
                            if st.button(
                                "退出此團",
                                key="leave_" + trip["trip_id"],
                                disabled=not user_code,
                            ):
                                _, message = leave_trip(
                                    trip["trip_id"], user_name, user_code
                                )
                                if message.startswith("已退出"):
                                    st.session_state["leave_success"] = trip["trip_id"]
                                    st.rerun()
                                else:
                                    st.session_state.pop("leave_success", None)
                                    st.error(message)
                if not driver_trips and not member_trips:
                    st.info("目前沒有以這個姓名建立或加入的行程。")

            cancellable_trips = [
                trip for trip in driver_trips
                if trip["status"] == "open"
                and (
                    (
                        trip.get("trip_type") == "driver_trip"
                        and trip.get("driver_name") == user_name
                    )
                    or (
                        trip.get("trip_type") in ("student_request", "accepted_request")
                        and trip.get("initiator_name") == user_name
                    )
                )
            ]
            if cancellable_trips:
                st.markdown("#### 取消我建立的行程")
                selected_trip_id = st.selectbox(
                    "選擇行程",
                    [trip["trip_id"] for trip in cancellable_trips],
                    format_func=lambda trip_id: next(
                        trip["date"] + " " + trip["time"] + "｜" + trip["destination"]
                        for trip in cancellable_trips
                        if trip["trip_id"] == trip_id
                    ),
                )
                selected_trip = next(
                    trip for trip in cancellable_trips
                    if trip["trip_id"] == selected_trip_id
                )
                code_owner_role = (
                    "司機"
                    if selected_trip.get("trip_type") == "driver_trip"
                    else "發起人"
                )
                with st.form("cancel_trip_form"):
                    cancel_code = st.text_input(
                        code_owner_role + "四位數代碼",
                        type="password",
                        max_chars=4,
                        key="cancel_code_" + selected_trip_id,
                    )
                    cancel_reason = st.text_input("取消原因（已有乘客時必填）")
                    cancel_confirmed = st.checkbox("我確認要取消這個行程")
                    cancel_clicked = st.form_submit_button("取消行程")
                if cancel_clicked:
                    if not cancel_confirmed:
                        st.error("請先勾選取消確認。")
                    else:
                        _, message = cancel_trip(
                            selected_trip_id,
                            cancel_code,
                            cancel_reason,
                        )
                        if message == "行程已取消。":
                            st.session_state["cancel_success"] = selected_trip_id
                            st.rerun()
                        else:
                            st.session_state.pop("cancel_success", None)
                            st.error(message)

            with st.expander("刪除我的 Demo 資料"):
                st.warning(
                    "這會刪除你建立的整個行程，也會移除你在其他行程中的加入記錄；"
                    "若你是學生需求的接單司機，需求會保留並取消你的接單。"
                )
                delete_code = st.text_input(
                    "再次輸入四位數代碼",
                    type="password",
                    max_chars=4,
                    key="delete_code",
                )
                delete_confirmed = st.checkbox(
                    "我確認刪除我的 Demo 資料", key="delete_confirmed"
                )
                if st.button("刪除資料", key="delete_user_data"):
                    if not delete_confirmed:
                        st.error("請先勾選刪除確認。")
                    else:
                        _, message = delete_user_data(user_name, delete_code)
                        if message.startswith("刪除完成"):
                            st.session_state["delete_success"] = message
                            st.rerun()
                        else:
                            st.session_state.pop("delete_success", None)
                            st.error(message)

    st.divider()
    st.caption("資料檔位置：" + DATA_FILE + "｜原型僅供低併發、假資料 Demo。")


if __name__ == "__main__":
    main()

