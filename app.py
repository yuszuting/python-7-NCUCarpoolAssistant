# app.py
# 網頁畫面：使用者看到的、按的東西都在這裡。
# 「規則」放在 trip_data.py，這個檔案只負責畫面。
# 執行方式：python3 -m streamlit run app.py

from datetime import date, datetime, timedelta
from html import escape
from zoneinfo import ZoneInfo

import streamlit as st

import ai_helper
import trip_data

from statistics_dashboard import show_statistics_page

from config import DATA_FILE, USER_FILE, DAYS_AHEAD, DEFAULT_TIME_RANGE, LOCATIONS, MAX_MESSAGE_LENGTH, MAX_PEOPLE, MAX_PLACE_LENGTH

st.set_page_config(page_title="中大共乘小幫手", page_icon="🚗", layout="centered")

st.markdown(
    """
    <style>
    [data-testid="stAppViewContainer"] {
        background: #f5f7fb;
    }
    [data-testid="stHeader"] {
        display: none;
    }
    [data-testid="stToolbar"],
    [data-testid="stAppDeployButton"] {
        display: none;
    }
    [data-testid="stMainBlockContainer"] {
        max-width: 780px;
        padding-top: 0.75rem;
        padding-bottom: 2rem;
    }
    .st-key-topbar {
        background: #192941;
        border-radius: 22px 22px 0 0;
        padding: 0.6rem 0.4rem;
        margin-bottom: 0.75rem;
    }
    .st-key-topbar [data-testid="stHorizontalBlock"] {
        align-items: center;
    }
    .st-key-topbar > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child {
        padding-left: 0.8rem;
    }
    .st-key-topbar [data-testid="stPopover"] {
        display: flex;
        justify-content: flex-end;
    }
    .st-key-topbar [data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > [data-testid="stPopover"]) {
        align-items: flex-end;
    }
    .site-brand {
        display: flex;
        align-items: center;
        min-height: 2.8rem;
        color: #ffffff;
    }
    .st-key-topbar-car-icon {
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        min-height: 2.8rem;
    }
    .st-key-topbar [data-testid="stMarkdownContainer"] p {
        margin: 0;
        color: #ffffff;
        font-size: 1.35rem;
    }
    .site-brand-copy {
        padding-left: 0.3rem;
    }
    .site-brand-name {
        font-size: 1rem;
        font-weight: 700;
        line-height: 1.3;
    }
    .site-brand-subtitle {
        color: #c0cad8;
        font-size: 0.68rem;
    }
    .st-key-topbar [data-testid="stPopoverButton"] {
        color: #ffffff;
        border: 0 !important;
        background: transparent !important;
        box-shadow: none !important;
        min-height: 2.5rem;
        min-width: 2.5rem;
        padding: 0.25rem !important;
    }
    .st-key-topbar [data-testid="stPopoverButton"] > div > div[aria-hidden="true"] {
        display: none;
    }
    .st-key-topbar [data-testid="stPopoverButton"]:hover {
        background: rgba(255, 255, 255, 0.1) !important;
        border-radius: 50%;
    }
    .home-title {
        color: #192941;
        font-size: 1.5rem;
        font-weight: 750;
        margin: 0.4rem 0 0.25rem;
    }
    .home-subtitle {
        color: #68778d;
        margin: 0 0 1rem;
        font-size: 0.9rem;
    }
    [data-testid="stTextInput"] [data-baseweb="input"],
    [data-testid="stNumberInput"] [data-baseweb="input"],
    [data-testid="stTimeInput"] [data-baseweb="input"] {
        border-color: #d9dfe9;
        border-radius: 999px;
    }
    [data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
    [data-testid="stNumberInput"] [data-baseweb="input"]:focus-within,
    [data-testid="stTimeInput"] [data-baseweb="input"]:focus-within {
        border-color: #31568f;
        box-shadow: 0 0 0 1px #31568f;
    }
    [data-testid="stButton"] button,
    [data-testid="stFormSubmitButton"] button {
        border-radius: 10px;
        font-weight: 650;
        transition: transform 120ms ease, box-shadow 120ms ease;
    }
    [data-testid="stBaseButton-primary"] {
        background: #284a80;
        border: 0;
        color: #ffffff;
    }
    [data-testid="stBaseButton-secondary"] {
        background: #ffffff;
        border: 1px solid #dfe4ec;
        color: #284a80;
    }
    [data-testid="stButton"] button:hover,
    [data-testid="stFormSubmitButton"] button:hover {
        transform: translateY(-1px);
        box-shadow: 0 5px 14px rgba(25, 41, 65, 0.12);
    }
    [data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 13px;
        border-color: #e1e5ec;
        background: #ffffff;
        box-shadow: 0 3px 10px rgba(25, 41, 65, 0.035);
    }
    [data-testid="stExpander"] {
        border-radius: 11px;
        border-color: #e1e5ec;
        background: #ffffff;
    }
    [data-testid="stMetric"] {
        border: 1px solid #e1e5ec;
        border-radius: 12px;
        background: #ffffff;
        padding: 0.7rem 0.9rem;
    }
    [data-testid="stMetricValue"] {
        color: #192941;
    }

    /* 數據分析頁面：避免統計數值被截斷 */
    .st-key-statistics-page
    [data-testid="stMetricValue"],
    .st-key-statistics-page
    [data-testid="stMetricValue"] > div {
        font-size: clamp(1.2rem, 2vw, 1.7rem) !important;
        line-height: 1.3 !important;
        white-space: normal !important;
        overflow-wrap: anywhere !important;
        overflow: visible !important;
        text-overflow: clip !important;
    }
    [data-testid="stAlert"] {
        border-radius: 11px;
    }
    [data-testid="stAlertContainer"] {
        background: #edf2f8 !important;
        border-radius: 11px;
        color: #263a59;
    }
    .st-key-home-search-card {
        border: 1px solid #e1e5ec;
        border-radius: 13px;
        background: #ffffff;
        padding: 0.7rem 0.8rem 0.4rem;
        margin: 0.8rem 0;
    }
    .st-key-home-search-card [data-testid="stTextInput"] label {
        display: none;
    }
    .st-key-home-search-card [data-testid="stButton"] button {
        border-radius: 999px;
        padding: 0.35rem 0.65rem;
        font-size: 0.8rem;
    }
    .home-section-title {
        color: #192941;
        font-weight: 700;
        font-size: 1rem;
        margin: 0.8rem 0 0.45rem;
    }
    .st-key-home-create-icon [data-testid="stMarkdownContainer"],
    .st-key-home-trips-icon [data-testid="stMarkdownContainer"] {
        font-size: 1.3rem;
        line-height: 1;
    }
    .st-key-home-create-icon [data-testid="stMarkdownContainer"] {
        color: #284a80;
    }
    .st-key-home-trips-icon [data-testid="stMarkdownContainer"] {
        color: #218e87;
    }
    @media (max-width: 640px) {
        [data-testid="stMainBlockContainer"] {
            padding-left: 0.8rem;
            padding-right: 0.8rem;
        }
        .home-title {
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
    today = datetime.now(ZoneInfo("Asia/Taipei")).date()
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


def set_home_search_prompt(prompt):
    """把首頁的快速範例放進搜尋輸入框。"""
    st.session_state["home_search_sentence"] = prompt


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


# ---------- 頁面功能 ----------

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


def show_home_page(trips, name, today_text, now_time):
    """首頁：自然語句搜尋、常用入口和即將出發的共乘行程。"""
    st.markdown(
        "<div class='home-title'>今天想去哪裡？</div>"
        "<div class='home-subtitle'>找到同路的中大夥伴，一起出發、一起省錢。</div>",
        unsafe_allow_html=True,
    )

    with st.container(key="home-search-card"):
        st.markdown("**:material/auto_awesome: AI 智慧找團**")
        st.text_input(
            "搜尋行程",
            placeholder="例如：明天早上八點半從正門去高鐵",
            key="home_search_sentence",
        )
        prompt_columns = st.columns(3)
        prompts = [
            "明天早上八點去高鐵",
            "今晚六點去中壢",
            "週五下午去中壢",
        ]
        for index, prompt in enumerate(prompts):
            with prompt_columns[index]:
                st.button(
                    prompt,
                    key="home_prompt_" + str(index),
                    on_click=set_home_search_prompt,
                    args=(prompt,),
                )
        if st.button("搜尋共乘行程", key="home_search_button", type="primary",
                     use_container_width=True):
            sentence = st.session_state["home_search_sentence"].strip()
            if sentence == "":
                st.warning("請先輸入或選擇一句搜尋內容。")
            else:
                st.session_state["ai_search_sentence"] = sentence
                st.session_state["home_search_submit"] = True
                st.session_state["current_page"] = "search"
                st.rerun()

    shortcut_columns = st.columns(2)
    with shortcut_columns[0]:
        with st.container(border=True):
            with st.container(key="home-create-icon"):
                st.markdown(":material/add_circle:")
            st.markdown("**我要揪團**")
            st.caption("建立新的共乘行程")
            if st.button("發起共乘", key="home_publish", use_container_width=True):
                st.session_state["current_page"] = "publish"
                st.rerun()
    with shortcut_columns[1]:
        with st.container(border=True):
            with st.container(key="home-trips-icon"):
                st.markdown(":material/calendar_month:")
            st.markdown("**我的共乘**")
            st.caption("查看已加入的行程")
            if st.button("查看我的共乘", key="home_my_trips", use_container_width=True):
                st.session_state["current_page"] = "my"
                st.rerun()

    title_columns = st.columns([4, 1])
    with title_columns[0]:
        st.markdown("<div class='home-section-title'>即將出發的共乘</div>",
                    unsafe_allow_html=True)
    with title_columns[1]:
        if st.button("查看全部", key="home_view_all"):
            st.session_state["current_page"] = "browse"
            st.rerun()

    upcoming = trip_data.upcoming_trips(trips, today_text, now_time)
    if not upcoming:
        st.caption("目前沒有即將出發的行程，歡迎發起共乘。")
    for trip in upcoming[:3]:
        with st.container(border=True):
            info_column, action_column = st.columns([5, 1])
            with info_column:
                st.markdown(
                    ":material/calendar_month: "
                    + escape(date_label(trip["date"]))
                    + "　:material/schedule: "
                    + escape(trip["time"])
                )
                st.markdown(
                    "**" + escape(trip["start"]) + " → "
                    + escape(trip["destination"]) + "**"
                )
                st.caption(
                    ":material/groups: "
                    + str(trip_data.people_count(trip))
                    + " / "
                    + str(1 + trip["need"])
                    + " 人"
                )
            with action_column:
                st.markdown(
                    ":material/event_seat: 剩餘 "
                    + str(trip_data.remaining_seats(trip)) + " 位"
                )
                join_area(trip, name, "home_")


def show_browse_page(trips, name, today_text, now_time):
    """依出發時間列出所有尚未出發且有空位的共乘團，供學生直接瀏覽和加入。"""
    st.subheader(":material/directions_car: 所有共乘團")
    st.caption("依出發日期和時間排序；往下滑動瀏覽，找到有空位的團即可加入。")

    available = trip_data.upcoming_trips(trips, today_text, now_time)
    st.metric("目前可加入的共乘團", len(available))
    if len(available) == 0:
        st.info("目前沒有尚未出發且有空位的共乘團。")
        return

    for trip in available:
        with st.container(border=True):
            show_trip(trip, False, "")
            join_area(trip, name, "browse_")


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

    home_search_submit = st.session_state.get("home_search_submit", False)
    with st.form("ai_search_form"):
        search_sentence = st.text_input(
            "用一句話搜尋（例如：明天早上 8 點半從正門到高鐵）",
            key="ai_search_sentence",
        )
        ai_search = st.form_submit_button("✨ AI 整理搜尋條件")

    if home_search_submit:
        st.session_state["home_search_submit"] = False

    if (ai_search or home_search_submit) and search_sentence.strip() == "":
        # 句子刪掉後再按：當作清除條件，顯示全部
        st.session_state["clear_search"] = True
        st.rerun()
    if ai_search or home_search_submit:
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
        st.info("請先點擊右上角帳號圖示登入。")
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
    now = datetime.now(ZoneInfo("Asia/Taipei"))
    today_text = now.date().isoformat()
    now_time = now.strftime("%H:%M")
    now_text = now.strftime("%m-%d %H:%M")
    date_options = make_date_options()
    if "logged_in_name" not in st.session_state:
        st.session_state["logged_in_name"] = ""
    name = st.session_state["logged_in_name"]

    show_message()
    trips = trip_data.load_trips(DATA_FILE)

    with st.container(key="topbar"):
        brand_column, account_column = st.columns([8, 1])
        with brand_column:
            icon_column, brand_text_column = st.columns(
                [0.22, 8], gap="small", vertical_alignment="center"
            )
            with icon_column:
                with st.container(key="topbar-car-icon"):
                    st.markdown(":material/directions_car:")
            with brand_text_column:
                st.markdown(
                    "<div class='site-brand'><div class='site-brand-copy'>"
                    "<div class='site-brand-name'>中大共乘小幫手</div>"
                    "<div class='site-brand-subtitle'>NCU Carpool Assistant</div>"
                    "</div></div>",
                    unsafe_allow_html=True,
                )
        with account_column:
            with st.popover(" ", icon=":material/account_circle:", help="帳號"):
                if name:
                    st.caption("目前登入：" + name)
                    if st.button("登出", key="logout"):
                        st.session_state["logged_in_name"] = ""
                        st.rerun()
                else:
                    st.markdown("**登入共乘小幫手**")
                    with st.form("login_form"):
                        name_input = st.text_input("姓名", key="user_name").strip()
                        code = st.text_input(
                            "四位數登入代碼",
                            key="user_code",
                            type="password",
                            max_chars=4,
                        )
                        st.caption(
                            "首次登入會建立姓名與代碼的配對；之後請使用相同資料登入。"
                            "此代碼不等同校務帳號驗證，請勿與其他服務共用。"
                        )
                        submitted = st.form_submit_button("登入")
                    if submitted:
                        name = check_login(name_input, code)
                        st.session_state["logged_in_name"] = name
                    else:
                        st.info("登入後即可發起、加入共乘及使用團內留言。")

    current_page = st.session_state.get("current_page", "home")
    if current_page not in ("home", "publish", "search", "my", "browse", "statistics"):
        current_page = "home"
        st.session_state["current_page"] = current_page

    if current_page == "home":
        show_home_page(trips, name, today_text, now_time)

        with st.container(border=True, key="home-statistics-card"):
            st.markdown("**📊 共乘數據分析**")
            st.caption(
                "查看共乘媒合狀況、熱門地點、出發時段及預估經濟效益。"
            )

            if st.button(
                "查看共乘數據分析",
                key="open_statistics",
                use_container_width=True,
            ):
                st.session_state["current_page"] = "statistics"
                st.rerun()
    else:
        if st.button("← 回首頁", key="back_home"):
            st.session_state["current_page"] = "home"
            st.rerun()
        if current_page == "publish":
            show_publish_page(trips, name, today_text, now_time, date_options)
        elif current_page == "browse":
            show_browse_page(trips, name, today_text, now_time)
        elif current_page == "search":
            show_search_page(trips, name, today_text, now_time, date_options)
        elif current_page == "my":
            show_my_page(trips, name, now_text)
        elif current_page == "statistics":
            with st.container(key="statistics-page"):
                show_statistics_page(trips, name)


main()