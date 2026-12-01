# app.py
# 網頁畫面：使用者看到的、按的東西都在這裡。
# 「規則」放在 trip_data.py，這個檔案只負責畫面。
# 執行方式：python3 -m streamlit run app.py

from datetime import date, datetime, timedelta

import streamlit as st

import ai_helper
import trip_data

from statistics_dashboard import show_statistics_page

from config import DATA_FILE, USER_FILE, DAYS_AHEAD, DEFAULT_TIME_RANGE, LOCATIONS, MAX_MESSAGE_LENGTH, MAX_PEOPLE, MAX_PLACE_LENGTH

st.set_page_config(page_title="中大共乘小幫手", page_icon="🚗", layout="wide")

st.markdown(
    """
    <style>
    [data-testid="stAppViewContainer"] {
        background: linear-gradient(145deg, #f8f9fc 0%, #fbfafc 58%, #fdf6f7 100%);
    }
    [data-testid="stHeader"] {
        background: transparent;
    }
    [data-testid="stMainBlockContainer"] {
        max-width: 1120px;
        padding-top: 1.25rem;
        padding-bottom: 3rem;
    }
    [data-testid="stSidebar"] {
        background: #f3f5fa;
        border-right: 1px solid #e0e5ef;
    }
    .carpool-hero {
        display: flex;
        align-items: center;
        gap: 1rem;
        background: linear-gradient(110deg, #dde5f2 0%, #e9e0eb 54%, #f8dde1 100%);
        border: 1px solid #e8d8e0;
        border-radius: 18px;
        padding: 0.9rem 1.2rem;
        margin-bottom: 1rem;
        color: #002c7c;
    }
    .carpool-hero .hero-icon {
        display: flex;
        align-items: center;
        justify-content: center;
        flex: 0 0 3.5rem;
        height: 3.5rem;
        border-radius: 15px;
        background: rgba(255, 255, 255, 0.58);
        color: #002c7c;
        font-size: 1.8rem;
    }
    .carpool-hero .eyebrow {
        color: #3c508c;
        font-size: 0.68rem;
        font-weight: 700;
        letter-spacing: 0.12em;
        margin-bottom: 0.2rem;
    }
    .carpool-hero h1 {
        color: #002c7c !important;
        font-size: 1.7rem;
        line-height: 1.25;
        margin: 0;
        padding: 0;
    }
    .carpool-hero p {
        color: #4d5572;
        font-size: 0.9rem;
        margin: 0.2rem 0 0;
    }
    [data-testid="stTabs"] [role="tablist"] {
        gap: 0.8rem;
        border-bottom: 0;
        background: #ffffff;
        padding: 0.3rem;
        border: 1px solid #e3e6ef;
        border-radius: 999px;
    }
    [data-testid="stTabs"] [role="tab"] {
        margin-right: 1.25rem;
        border-radius: 999px;
        color: #38415b;
        font-weight: 650;
        padding: 0.6rem 1.15rem;
    }
    [data-testid="stTabs"] [role="tab"][aria-selected="true"] {
        background: linear-gradient(110deg, #002c7c, #3c508c) !important;
        color: #ffffff !important;
        box-shadow: 0 2px 8px rgba(0, 44, 124, 0.16);
    }
    [data-testid="stTextInput"] [data-baseweb="input"],
    [data-testid="stNumberInput"] [data-baseweb="input"],
    [data-testid="stTimeInput"] [data-baseweb="input"] {
        border-color: #d9e0ec;
        border-radius: 12px;
    }
    [data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
    [data-testid="stNumberInput"] [data-baseweb="input"]:focus-within,
    [data-testid="stTimeInput"] [data-baseweb="input"]:focus-within {
        border-color: #6a78a6;
        box-shadow: 0 0 0 1px #6a78a6;
    }
    [data-testid="stButton"] button,
    [data-testid="stFormSubmitButton"] button {
        border-radius: 999px;
        font-weight: 650;
        transition: transform 120ms ease, box-shadow 120ms ease;
    }
    [data-testid="stBaseButton-primary"] {
        background: linear-gradient(105deg, #002c7c, #3c508c);
        border: 0;
        color: #ffffff;
    }
    [data-testid="stBaseButton-secondary"] {
        background: #ffffff;
        border: 1.5px solid #d2aab4;
        color: #002c7c;
    }
    [data-testid="stFormSubmitButton"] [data-testid="stBaseButton-secondary"] {
        background: linear-gradient(105deg, #3c508c, #696b98);
        border: 0;
        color: #ffffff;
    }
    [data-testid="stButton"] button:hover,
    [data-testid="stFormSubmitButton"] button:hover {
        transform: translateY(-1px);
        box-shadow: 0 5px 14px rgba(0, 44, 124, 0.16);
    }
    [data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 16px;
        border-color: #e2e6ef;
        background: rgba(255, 255, 255, 0.97);
        box-shadow: 0 4px 14px rgba(0, 44, 124, 0.05);
    }
    [data-testid="stExpander"] {
        border-radius: 12px;
        border-color: #e1e4ee;
        background: rgba(255, 255, 255, 0.92);
    }
    [data-testid="stMetric"] {
        border: 1px solid #e7d5dc;
        border-radius: 14px;
        background: linear-gradient(145deg, #edf1f8, #fbe9eb);
        padding: 0.8rem 1rem;
    }
    [data-testid="stMetricValue"] {
        color: #002c7c;
    }

    /* 數據分析分頁：避免統計數值被截斷 */
    [data-testid="stTabPanel"]:has(.statistics-metric-style)
    [data-testid="stMetricValue"],
    [data-testid="stTabPanel"]:has(.statistics-metric-style)
    [data-testid="stMetricValue"] > div {
        font-size: clamp(1.2rem, 2vw, 1.7rem) !important;
        line-height: 1.3 !important;
        white-space: normal !important;
        overflow-wrap: anywhere !important;
        overflow: visible !important;
        text-overflow: clip !important;
    }
    [data-testid="stAlert"] {
        border-radius: 12px;
    }
    [data-testid="stAlertContainer"] {
        background: #f8e9ed !important;
        border-radius: 12px;
        color: #283452;
    }
    @media (max-width: 640px) {
        .carpool-hero {
            gap: 0.75rem;
            padding: 0.9rem;
            border-radius: 15px;
        }
        .carpool-hero .hero-icon {
            flex-basis: 2.8rem;
            height: 2.8rem;
            font-size: 1.5rem;
        }
        .carpool-hero h1 {
            font-size: 1.35rem;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

WEEKDAYS = ["一", "二", "三", "四", "五", "六", "日"]
NEW_PLACE = "➕ 其他地點（自己輸入）"              # 地點選單最後一個選項

# 「還缺幾人」的選項：1 到 MAX_PEOPLE-1（一團最多 4 人，扣掉發起人自己）
NEED_OPTIONS = []
for number in range(1, MAX_PEOPLE):
    NEED_OPTIONS.append(number)


# ---------- 小工具 ----------

def date_label(date_text):
    """把 "2026-12-01" 顯示成 "2026-12-01（二）"，方便確認星期幾。"""
    weekday = date.fromisoformat(date_text).weekday()    # 星期一是 0，星期日是 6
    return date_text + "（" + WEEKDAYS[weekday] + "）"


def make_date_options():
    """產生日期選單：從今天開始往後 DAYS_AHEAD 天。"""
    options = []
    today = date.today()
    for i in range(DAYS_AHEAD):
        day = today + timedelta(days=i)
        options.append(str(day))          # str() 會變成 "2026-12-01" 這種格式
    return options


def set_default(key, options, default):
    """
    給選單一個預設值。st.session_state 像一個 dict，網頁重新整理時會記住每個選單選了什麼。
    第一次打開、或之前選的值已經不在選單裡（例如日期過期了），就改回預設值。
    """
    if key not in st.session_state or st.session_state[key] not in options:
        st.session_state[key] = default


def show_message():
    """按下按鈕後網頁會重新整理，所以成功訊息先存在 session_state，重新整理後再顯示。"""
    message = st.session_state.get("message", "")
    if message != "":
        st.success(message)
        st.session_state["message"] = ""


def show_trip(trip, show_private, want_time):
    """
    把一筆共乘團畫成一張卡片。
    show_private：True 時顯示成員名單（只給團裡的人看）。
    want_time：使用者想出發的時間，有的話會顯示「早/晚幾分鐘」；不需要就傳 ""。
    """
    if trip_data.is_cancelled(trip):
        st.error("🚫 這團已經被發起人取消")

    people = trip_data.people_count(trip)
    total = 1 + trip["need"]
    details_column, seats_column = st.columns([2, 1])
    with details_column:
        st.caption(date_label(trip["date"]) + " · " + trip["time"])
        st.markdown("### " + trip["start"] + " → " + trip["destination"])
        st.caption("發起人：" + trip["organizer"])

    if want_time != "":
        difference = trip_data.time_to_minutes(trip["time"]) - trip_data.time_to_minutes(want_time)
        with details_column:
            if difference > 0:
                st.caption("比你想出發的時間晚 " + str(difference) + " 分鐘")
            elif difference < 0:
                st.caption("比你想出發的時間早 " + str(-difference) + " 分鐘")
            else:
                st.caption("剛好是你想出發的時間")

    with seats_column:
        seat_label = "已額滿" if trip_data.is_full(trip) else "剩餘座位"
        seat_count = "0" if trip_data.is_full(trip) else str(trip_data.remaining_seats(trip))
        st.metric(seat_label, seat_count)
        st.caption("目前 " + str(people) + " / " + str(total) + " 人")

    if trip["fare"] == 0:
        st.caption("💰 車資待發起人叫車後填寫")
    else:
        fare = trip_data.split_fare(trip)
        text = ("💰 總車資 " + str(trip["fare"]) + " 元，" + str(people)
                + " 人平分：每人 " + str(fare["each"]) + " 元")
        if fare["extra"] > 0:
            text = text + "（發起人多付 " + str(fare["extra"]) + " 元零頭）"
        st.caption(text)

    if show_private:
        if len(trip["members"]) == 0:
            st.caption("已加入：還沒有人")
        else:
            st.caption("已加入：" + "、".join(trip["members"]))


def join_area(trip, name, key_prefix):
    """卡片下方的「我要加入」按鈕。key_prefix 讓同一團在不同地方出現時，按鈕不會重複。"""
    if name == trip["organizer"]:
        st.caption("這是你發起的團")
        return
    if name in trip["members"]:
        st.caption("你已經在這團裡")
        return
    if trip_data.is_full(trip):
        return
    if st.button("我要加入", key=key_prefix + trip["trip_id"]):
        trips = trip_data.load_trips(DATA_FILE)            # 重新讀檔，拿最新的資料
        message = trip_data.join_trip(trips, trip["trip_id"], name)
        if message == "加入成功":
            trip_data.save_trips(trips, DATA_FILE)
            st.session_state["message"] = "加入成功！到「我的共乘」可以和團員留言，討論集合地點。"
            st.rerun()                                     # 重新整理畫面，人數才會更新
        else:
            st.error(message)


def show_chat(trip, name, now_text):
    """團內留言板：顯示這團的留言，下面可以輸入新留言。只會在「我的共乘」出現，所以只有團裡的人看得到。"""
    messages = trip_data.get_messages(trip)
    with st.expander("💬 團內留言板（" + str(len(messages)) + " 則）", expanded=False):
        if len(messages) == 0:
            st.caption("還沒有留言。可以討論在哪裡集合、誰坐前座等等。")
        for message in messages:
            st.write("**" + message["name"] + "**　" + message["time"])
            st.write(message["text"])

        if trip_data.is_cancelled(trip):            # 取消的團只能看留言，不能再留
            return

        # st.form：按「送出」後才一起處理，clear_on_submit=True 會在送出後清空輸入框
        with st.form("chat_form_" + trip["trip_id"], clear_on_submit=True):
            text = st.text_input("留言（最多 " + str(MAX_MESSAGE_LENGTH) + " 字，請不要留電話等個資）",
                                 key="chat_text_" + trip["trip_id"])
            sent = st.form_submit_button("送出")
        if sent:
            latest = trip_data.load_trips(DATA_FILE)
            result = trip_data.add_message(latest, trip["trip_id"], name, text, now_text)
            if result == "留言成功":
                trip_data.save_trips(latest, DATA_FILE)
                st.session_state["message"] = "留言已送出。"
                st.rerun()
            else:
                st.error(result)


def show_cancel_area(trip, name, now_text):
    """發起人取消這團的區塊。要先勾選確認，避免不小心按到。"""
    with st.expander("🚫 取消這團"):
        reason = st.text_input("取消原因（選填，會通知團裡的人）", key="cancel_reason_" + trip["trip_id"])
        confirm = st.checkbox("我確定要取消（取消後不能復原）", key="cancel_confirm_" + trip["trip_id"])
        if st.button("取消共乘", key="cancel_" + trip["trip_id"]):
            if not confirm:
                st.error("請先勾選「我確定要取消」。")
                return
            latest = trip_data.load_trips(DATA_FILE)
            message = trip_data.cancel_trip(latest, trip["trip_id"], name, reason, now_text)
            if message == "已取消":
                trip_data.save_trips(latest, DATA_FILE)
                st.session_state["message"] = "已取消這團，團裡的人會在留言板看到通知。"
                st.rerun()
            else:
                st.error(message)


def check_login(name, code):
    """
    檢查登入表單送出的名字和代碼。通過就回傳名字；沒通過回傳 ""，
    之後所有功能都會當作「還沒輸入名字」，所以不能發團、加入、留言。
    """
    users = trip_data.load_users(USER_FILE)
    result = trip_data.login(users, name, code)
    if result == "新使用者":
        trip_data.save_users(users, USER_FILE)
        st.success("登入設定完成，之後請使用相同姓名與代碼登入。")
        return name
    if result == "登入成功":
        st.success("已登入：" + name)
        return name
    st.error(result)
    return ""


# ---------- 三個分頁 ----------

def show_publish_page(trips, name, today_text, now_time, date_options):
    """分頁 1：用表單發起共乘團。"""
    # 先給每個選單預設值
    set_default("pub_date", date_options, date_options[0])
    places = trip_data.all_locations(trips)          # 預設地點 + 大家新增過的地點
    place_options = places + [NEW_PLACE]             # 選單最後加上「其他地點」
    set_default("pub_start", place_options, places[0])
    set_default("pub_dest", place_options, LOCATIONS[len(LOCATIONS) - 1])
    set_default("pub_need", NEED_OPTIONS, NEED_OPTIONS[0])

    st.subheader("📝 發起共乘團")
    st.caption("設定好出發資訊與空位，發布後就能讓同學找到你。")
    with st.container(border=True):
        date_column, time_column = st.columns(2)
        with date_column:
            trip_date = st.selectbox(
                "出發日期", date_options, key="pub_date", format_func=date_label
            )
        with time_column:
            trip_time = st.time_input(
                "出發時間",
                value=datetime.strptime("08:30", "%H:%M").time(),
                step=timedelta(minutes=10),
                key="pub_time_input",
            ).strftime("%H:%M")

        start_column, destination_column = st.columns(2)
        with start_column:
            start = st.selectbox("出發地", place_options, key="pub_start")
            if start == NEW_PLACE:
                start = st.text_input(
                    "輸入出發地名稱（最多 " + str(MAX_PLACE_LENGTH) + " 字）",
                    key="pub_start_new",
                )
        with destination_column:
            destination = st.selectbox("目的地", place_options, key="pub_dest")
            if destination == NEW_PLACE:
                destination = st.text_input(
                    "輸入目的地名稱（最多 " + str(MAX_PLACE_LENGTH) + " 字）",
                    key="pub_dest_new",
                )

        st.caption("選單沒有地點時才選「其他地點」；新增地點會分享給大家。")
        need_column, hint_column = st.columns([1, 2])
        with need_column:
            need = st.selectbox(
                "還缺幾人（最多 " + str(MAX_PEOPLE) + " 人，含你）",
                NEED_OPTIONS,
                key="pub_need",
            )
        with hint_column:
            st.caption(
                "不用留下聯絡方式；大家可在團內留言板討論集合。"
                "發起人叫車後再填車資，網站會幫忙平分。"
            )

        if st.button("發布", key="publish", type="primary"):
            error = trip_data.check_trip(
                name, trip_date, trip_time, start, destination, need, today_text, now_time
            )
            if error != "":
                st.error(error)
            else:
                trips = trip_data.load_trips(DATA_FILE)
                new_trip = trip_data.create_trip(
                    trips, name, trip_date, trip_time, start, destination, need
                )
                trip_data.save_trips(trips, DATA_FILE)
                st.session_state["message"] = (
                    "發布成功！編號 "
                    + new_trip["trip_id"]
                    + "，到「找共乘」就看得到。"
                )
                st.rerun()


def show_search_page(trips, name, today_text, now_time, date_options):
    """分頁 2：瀏覽所有可加入的團，也可以用條件或 AI 縮小範圍。"""
    search_date_options = ["不限日期"] + date_options
    places = trip_data.all_locations(trips)
    destination_options = ["不限目的地"] + places
    start_options = ["不限出發地"] + places
    set_default("search_date", search_date_options, "不限日期")
    set_default("search_start", start_options, "不限出發地")
    set_default("search_dest", destination_options, "不限目的地")
    if "search_use_time" not in st.session_state:
        st.session_state["search_use_time"] = False
    if "search_time_range" not in st.session_state:
        st.session_state["search_time_range"] = DEFAULT_TIME_RANGE

    # 按了「清除條件」：在畫出任何輸入框之前，把所有條件改回「不限」
    if st.session_state.get("clear_search", False):
        st.session_state["search_date"] = "不限日期"
        st.session_state["search_start"] = "不限出發地"
        st.session_state["search_dest"] = "不限目的地"
        st.session_state["search_use_time"] = False
        st.session_state["ai_search_sentence"] = ""
        st.session_state["search_note"] = ""
        st.session_state["clear_search"] = False

    st.subheader("🔍 找共乘")
    st.caption("先瀏覽目前有空位的行程；也可以用條件篩選，或輸入一句話讓 AI 協助填入搜尋條件。")

    with st.form("ai_search_form"):
        search_sentence = st.text_input(
            "用一句話搜尋（例如：明天早上 8 點半從正門到高鐵）",
            key="ai_search_sentence",
        )
        ai_search = st.form_submit_button("✨ AI 整理搜尋條件")

    if ai_search and search_sentence.strip() == "":
        # 句子刪掉後再按：當作清除條件，顯示全部
        st.session_state["clear_search"] = True
        st.rerun()
    if ai_search:
        result = ai_helper.parse_search_sentence(
            search_sentence, date_label(today_text), date_options, places
        )
        if "error" in result:
            st.error(result["error"])
        else:
            # 看得懂的條件就套用；看不懂或沒提到的改成「不限」，不會留著上一次的條件
            used = []
            if "date" in result:
                st.session_state["search_date"] = result["date"]
                used.append("日期 " + date_label(result["date"]))
            else:
                st.session_state["search_date"] = "不限日期"
            if "start" in result:
                st.session_state["search_start"] = result["start"]
                used.append("出發地 " + result["start"])
            else:
                st.session_state["search_start"] = "不限出發地"
            if "destination" in result:
                st.session_state["search_dest"] = result["destination"]
                used.append("目的地 " + result["destination"])
            else:
                st.session_state["search_dest"] = "不限目的地"
            if "time" in result:
                st.session_state["search_use_time"] = True
                st.session_state["search_time_input"] = datetime.strptime(
                    result["time"], "%H:%M"
                ).time()
                used.append("時間 " + result["time"] + " 前後")
            else:
                st.session_state["search_use_time"] = False

            if len(used) == 0:
                note = "AI 沒有看懂這句話，已顯示全部共乘團。可以換個說法，或用下方的篩選條件。"
            else:
                note = "AI 幫你設定了：" + "、".join(used) + "。"
                if len(result["missing"]) > 0:
                    note = note + "沒看懂的「" + "、".join(result["missing"]) + "」設為不限。"
                note = note + "可以在下方「篩選條件」調整。"
            st.session_state["search_note"] = note
            st.rerun()

    # 顯示 AI 這次幫忙設定了什麼，並提供「清除條件」按鈕
    if st.session_state.get("search_note", "") != "":
        st.info(st.session_state["search_note"])
    if st.button("🔄 清除條件，顯示全部", key="clear_search_button"):
        st.session_state["clear_search"] = True
        st.rerun()

    with st.expander("篩選條件", expanded=False):
        filter_columns = st.columns(2)
        with filter_columns[0]:
            search_date = st.selectbox(
                "日期",
                search_date_options,
                key="search_date",
                format_func=lambda value: "不限日期" if value == "不限日期" else date_label(value),
            )
            search_dest = st.selectbox("目的地", destination_options, key="search_dest")
        with filter_columns[1]:
            search_start = st.selectbox("出發地", start_options, key="search_start")
            use_time = st.checkbox("依照希望出發時間篩選", key="search_use_time")

        want_time = ""
        time_range = st.session_state["search_time_range"]
        if use_time:
            if "search_time_input" not in st.session_state:
                st.session_state["search_time_input"] = datetime.strptime(
                    "08:30", "%H:%M"
                ).time()
            time_column, range_column = st.columns(2)
            with time_column:
                want_time = st.time_input(
                    "希望出發時間",
                    step=timedelta(minutes=10),
                    key="search_time_input",
                ).strftime("%H:%M")
            with range_column:
                time_range = st.slider(
                    "可接受前後差幾分鐘", 0, 120, step=10, key="search_time_range"
                )

    selected_date = "" if search_date == "不限日期" else search_date
    selected_start = "" if search_start == "不限出發地" else search_start
    selected_destination = "" if search_dest == "不限目的地" else search_dest
    results = trip_data.search_trips(
        trips,
        selected_date,
        selected_destination,
        want_time,
        time_range,
        today_text,
        now_time,
        selected_start,
    )
    available = []
    for trip in results:
        if not trip_data.is_full(trip):
            available.append(trip)

    st.metric("符合條件且有空位的共乘團", len(available))
    if len(available) == 0:
        st.info("目前沒有符合條件且有空位的團。可以調整篩選條件，或到「發起共乘」自己開一團。")
        alternatives = trip_data.recommend_alternative_trips(
            trips,
            selected_destination,
            selected_date,
            want_time,
            today_text,
            now_time,
            selected_start,
        )
        if alternatives:
            st.subheader("🔎 其他可選行程")
            st.caption(
                "以下是相同目的地且有空位的行程，依日期與時間接近程度排序。"
                "你可以查看行程資訊後直接加入。"
            )
            for trip in alternatives:
                with st.container(border=True):
                    show_trip(trip, False, "")
                    join_area(trip, name, "recommend_")
    for trip in available:
        with st.container(border=True):
            show_trip(trip, False, want_time)
            join_area(trip, name, "search_")


def show_my_page(trips, name, now_text):
    """分頁 3：我發起的團（可以填車資）、我加入的團（可以退出），每團都有留言板。"""
    if name == "":
        st.info("請先在左邊輸入名字和四位數代碼。")
        return
    if st.button("🔄 重新整理，看最新留言", key="refresh_my"):
        st.rerun()

    mine = trip_data.my_trips(trips, name)

    st.subheader("🙋 我發起的團")
    if len(mine["organized"]) == 0:
        st.caption("還沒有。")
    for trip in mine["organized"]:
        with st.container(border=True):
            show_trip(trip, True, "")
            if trip_data.is_cancelled(trip):          # 取消的團只顯示留言，不能填車資、不能再取消
                show_chat(trip, name, now_text)
                continue
            fare = st.number_input("叫車後，填入 Uber 總車資（元）", min_value=0, step=10,
                                   value=trip["fare"], key="fare_" + trip["trip_id"])
            if st.button("儲存車資", key="save_fare_" + trip["trip_id"]):
                latest = trip_data.load_trips(DATA_FILE)
                message = trip_data.set_fare(latest, trip["trip_id"], name, int(fare))
                if message == "車資已更新":
                    trip_data.save_trips(latest, DATA_FILE)
                    st.session_state["message"] = "車資已更新，大家都看得到每人要付多少。"
                    st.rerun()
                else:
                    st.error(message)
            show_cancel_area(trip, name, now_text)
            show_chat(trip, name, now_text)

    st.subheader("🚗 我加入的團")
    if len(mine["joined"]) == 0:
        st.caption("還沒有。")
    for trip in mine["joined"]:
        with st.container(border=True):
            show_trip(trip, True, "")
            leave_label = "退出這團"
            if trip_data.is_cancelled(trip):
                leave_label = "從我的共乘移除"
            if st.button(leave_label, key="leave_" + trip["trip_id"]):
                latest = trip_data.load_trips(DATA_FILE)
                message = trip_data.leave_trip(latest, trip["trip_id"], name)
                if message == "退出成功":
                    trip_data.save_trips(latest, DATA_FILE)
                    st.session_state["message"] = "已退出，名額已經釋出。"
                    st.rerun()
                else:
                    st.error(message)
            show_chat(trip, name, now_text)


# ---------- 主程式 ----------

def main():
    st.markdown(
        """
        <div class="carpool-hero">
            <div class="hero-icon">🚗</div>
            <div class="hero-copy">
                <div class="eyebrow">NCU · CAMPUS CARPOOL</div>
                <h1>中大共乘小幫手</h1>
                <p>一起下山，找到順路的同行夥伴。</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    # 現在的日期和時間（用電腦的時間）
    now = datetime.now()
    today_text = str(now)[:10]        # "2026-11-29 12:30:45.123" 取前 10 個字 → "2026-11-29"
    now_time = str(now)[11:16]        # 取第 12～16 個字 → "12:30"
    now_text = str(now)[5:16]         # 留言用的時間 → "11-29 12:30"
    date_options = make_date_options()
    if "logged_in_name" not in st.session_state:
        st.session_state["logged_in_name"] = ""

    with st.sidebar:
        st.markdown("### 👋 登入共乘小幫手")
        with st.form("login_form"):
            name_input = st.text_input("姓名", key="user_name").strip()
            code = st.text_input("四位數登入代碼", key="user_code",
                                 type="password", max_chars=4)
            st.caption("首次登入會建立姓名與代碼的配對；之後請使用相同資料登入。"
                       "此代碼不等同校務帳號驗證，請勿與其他服務共用。")
            submitted = st.form_submit_button("登入")
        if submitted:
            st.session_state["logged_in_name"] = check_login(name_input, code)
        name = st.session_state["logged_in_name"]
        if not submitted:
            if name:
                st.caption("目前登入：" + name)
            else:
                st.info("輸入名字和代碼，再按「登入」，才能發團、加入和留言。")

    show_message()
    trips = trip_data.load_trips(DATA_FILE)

    tab1, tab2, tab3, tab4 = st.tabs(
    ["發起共乘", "找共乘", "我的共乘", "📊 數據分析"])

    with tab1:
        show_publish_page(trips, name, today_text, now_time, date_options)
    with tab2:
        show_search_page(trips, name, today_text, now_time, date_options)
    with tab3:
        show_my_page(trips, name, now_text)
    with tab4:
        st.markdown(
            '<span class="statistics-metric-style"></span>',
            unsafe_allow_html=True,
        )
        show_statistics_page(trips, name)


main()