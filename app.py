# app.py
# 網頁畫面：使用者看到的、按的東西都在這裡。
# 「規則」放在 trip_data.py，這個檔案只負責畫面。
# 執行方式：python3 -m streamlit run app.py

from datetime import date, datetime, timedelta

import streamlit as st

import ai_helper
import trip_data
from config import DATA_FILE, USER_FILE, DAYS_AHEAD, DEFAULT_TIME_RANGE, LOCATIONS, MAX_MESSAGE_LENGTH, MAX_PEOPLE, MAX_PLACE_LENGTH

st.set_page_config(page_title="中大共乘小幫手", page_icon="🚗")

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
    st.markdown("**" + date_label(trip["date"]) + "　" + trip["time"] + "　"
                + trip["start"] + " → " + trip["destination"] + "**")
    if trip_data.is_cancelled(trip):
        st.error("🚫 這團已經被發起人取消")

    if want_time != "":
        difference = trip_data.time_to_minutes(trip["time"]) - trip_data.time_to_minutes(want_time)
        if difference > 0:
            st.caption("比你想出發的時間晚 " + str(difference) + " 分鐘")
        elif difference < 0:
            st.caption("比你想出發的時間早 " + str(-difference) + " 分鐘")
        else:
            st.caption("剛好是你想出發的時間")

    st.write("發起人：" + trip["organizer"])

    people = trip_data.people_count(trip)
    total = 1 + trip["need"]                  # 這團預計的總人數
    if trip_data.is_full(trip):
        st.write("🔴 已額滿（" + str(people) + "/" + str(total) + " 人）")
    else:
        st.write("🟢 目前 " + str(people) + "/" + str(total) + " 人，還缺 "
                 + str(trip_data.remaining_seats(trip)) + " 人")

    if trip["fare"] == 0:
        st.write("💰 車資：發起人叫車後填寫")
    else:
        fare = trip_data.split_fare(trip)
        text = ("💰 總車資 " + str(trip["fare"]) + " 元，" + str(people)
                + " 人平分：每人 " + str(fare["each"]) + " 元")
        if fare["extra"] > 0:
            text = text + "（發起人多付 " + str(fare["extra"]) + " 元零頭）"
        st.write(text)

    if show_private:
        if len(trip["members"]) == 0:
            st.write("已加入：還沒有人")
        else:
            st.write("已加入：" + "、".join(trip["members"]))   # 用「、」把名字串起來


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
        st.success("歡迎！已記住「" + name + "」的代碼，下次請輸入同一組。")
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
    trip_date = st.selectbox("日期", date_options, key="pub_date", format_func=date_label)
    trip_time = st.time_input(
        "出發時間",
        value=datetime.strptime("08:30", "%H:%M").time(),
        step=timedelta(minutes=10),
        key="pub_time_input",
    ).strftime("%H:%M")
    start = st.selectbox("出發地", place_options, key="pub_start")
    if start == NEW_PLACE:                           # 選了「其他地點」，才出現輸入框
        start = st.text_input("輸入出發地名稱（最多 " + str(MAX_PLACE_LENGTH) + " 字）", key="pub_start_new")
    destination = st.selectbox("目的地", place_options, key="pub_dest")
    if destination == NEW_PLACE:
        destination = st.text_input("輸入目的地名稱（最多 " + str(MAX_PLACE_LENGTH) + " 字）", key="pub_dest_new")
    st.caption("選單裡找不到才用「其他地點」。新增的地點會出現在大家的選單裡；選單已經有的請直接選，避免同一個地方有兩種寫法。")
    need = st.selectbox("還缺幾人（一團最多 " + str(MAX_PEOPLE) + " 人，包含你）",
                        NEED_OPTIONS, key="pub_need")
    st.caption("不用留聯絡方式：大家在「我的共乘」的團內留言板討論就好。"
               "湊到人之後由你（發起人）叫 Uber，叫車後再填車資，網站會幫大家算好每人付多少。")

    if st.button("發布", key="publish", type="primary"):
        error = trip_data.check_trip(name, trip_date, trip_time, start,
                                     destination, need, today_text, now_time)
        if error != "":
            st.error(error)
        else:
            trips = trip_data.load_trips(DATA_FILE)
            new_trip = trip_data.create_trip(trips, name, trip_date, trip_time,
                                             start, destination, need)
            trip_data.save_trips(trips, DATA_FILE)
            st.session_state["message"] = "發布成功！編號 " + new_trip["trip_id"] + "，到「找共乘」就看得到。"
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

    st.subheader("🔍 找共乘")
    st.caption("先瀏覽目前有空位的行程；也可以用條件篩選，或輸入一句話讓 AI 協助填入搜尋條件。")

    with st.form("ai_search_form"):
        search_sentence = st.text_input(
            "用一句話搜尋（例如：明天早上 8 點半從正門到高鐵）",
            key="ai_search_sentence",
        )
        ai_search = st.form_submit_button("✨ AI 整理搜尋條件")

    if ai_search:
        result = ai_helper.parse_search_sentence(
            search_sentence, date_label(today_text), date_options, places
        )
        if "error" in result:
            st.error(result["error"])
        elif len(result["missing"]) > 0:
            st.warning("AI 尚未辨識：" + "、".join(result["missing"]) + "。請改寫句子或手動選擇條件。")
        else:
            st.session_state["search_date"] = result["date"]
            st.session_state["search_dest"] = result["destination"]
            st.session_state["search_use_time"] = True
            st.session_state["search_time_input"] = datetime.strptime(
                result["time"], "%H:%M"
            ).time()
            st.session_state["message"] = "AI 已整理搜尋條件，請確認下方篩選內容。"
            st.rerun()

    if not ai_helper.ai_is_ready():
        st.caption("AI 需要設定 Gemini API 金鑰；尚未設定時，仍可使用下方手動篩選。")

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

    st.write("目前有 " + str(len(available)) + " 團符合條件且還有空位")
    if len(available) == 0:
        st.info("目前沒有符合條件且有空位的團。可以調整篩選條件，或到「發起共乘」自己開一團。")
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
    st.title("🚗 中大共乘小幫手")
    st.caption("選好日期、目的地和時間，就找得到一起下山的人。Demo 請使用假名字。")

    # 現在的日期和時間（用電腦的時間）
    now = datetime.now()
    today_text = str(now)[:10]        # "2026-11-29 12:30:45.123" 取前 10 個字 → "2026-11-29"
    now_time = str(now)[11:16]        # 取第 12～16 個字 → "12:30"
    now_text = str(now)[5:16]         # 留言用的時間 → "11-29 12:30"
    date_options = make_date_options()
    if "logged_in_name" not in st.session_state:
        st.session_state["logged_in_name"] = ""

    with st.sidebar:
        with st.form("login_form"):
            name_input = st.text_input("你的名字（Demo 請用假名）", key="user_name").strip()
            code = st.text_input("四位數代碼（像簡單的密碼）", key="user_code",
                                 type="password", max_chars=4)
            st.caption("第一次用這個名字時，網站會記住你的代碼；之後要輸入同一組代碼才能用。"
                       "請不要用真的密碼。換一組名字和代碼，就可以假裝成另一位同學。")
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

    tab1, tab2, tab3 = st.tabs(["發起共乘", "找共乘", "我的共乘"])
    with tab1:
        show_publish_page(trips, name, today_text, now_time, date_options)
    with tab2:
        show_search_page(trips, name, today_text, now_time, date_options)
    with tab3:
        show_my_page(trips, name, now_text)


main()