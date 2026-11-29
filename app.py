# app.py
# 網頁畫面：使用者看到的、按的東西都在這裡。
# 「規則」放在 trip_data.py，「AI」放在 ai_helper.py，這個檔案只負責畫面。
# 執行方式：python3 -m streamlit run app.py

from datetime import date, datetime, timedelta

import streamlit as st

import ai_helper
import trip_data
from config import DATA_FILE, DAYS_AHEAD, DEFAULT_TIME_RANGE, LOCATIONS, MAX_PEOPLE

st.set_page_config(page_title="中大共乘小幫手", page_icon="🚗")

WEEKDAYS = ["一", "二", "三", "四", "五", "六", "日"]
TIME_OPTIONS = trip_data.make_time_options()     # 00:00、00:10……23:50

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
    show_private：True 時顯示成員名單和發起人聯絡方式（只給團裡的人看）。
    want_time：使用者想出發的時間，有的話會顯示「早/晚幾分鐘」；不需要就傳 ""。
    """
    st.markdown("**" + date_label(trip["date"]) + "　" + trip["time"] + "　"
                + trip["start"] + " → " + trip["destination"] + "**")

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
        st.write("📞 發起人聯絡方式：" + trip["contact"])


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
            st.session_state["message"] = "加入成功！到「我的共乘」可以看到發起人的聯絡方式。"
            st.rerun()                                     # 重新整理畫面，人數才會更新
        else:
            st.error(message)


# ---------- 三個分頁 ----------

def show_publish_page(name, today_text, now_time, today_label, date_options):
    """分頁 1：發起共乘團（可以用一句話讓 AI 填表，也可以自己選）。"""
    # 先給每個選單預設值
    set_default("pub_date", date_options, date_options[0])
    set_default("pub_time", TIME_OPTIONS, "08:30")
    set_default("pub_start", LOCATIONS, LOCATIONS[0])
    set_default("pub_dest", LOCATIONS, LOCATIONS[len(LOCATIONS) - 1])
    set_default("pub_need", NEED_OPTIONS, NEED_OPTIONS[0])

    st.subheader("✨ 一句話發團")
    st.caption("例：12/1 早上8:30 正門到高鐵 缺2")
    sentence = st.text_input("用一句話描述你要揪的團", key="trip_sentence")
    if st.button("請 AI 幫我填表", key="ai_trip"):
        result = ai_helper.parse_trip_sentence(sentence, today_label, date_options)
        if "error" in result:
            st.warning(result["error"])
        else:
            # 把 AI 看懂的欄位填進下面的選單（看不懂的就不動）
            if "date" in result:
                st.session_state["pub_date"] = result["date"]
            if "time" in result:
                st.session_state["pub_time"] = result["time"]
            if "start" in result:
                st.session_state["pub_start"] = result["start"]
            if "destination" in result:
                st.session_state["pub_dest"] = result["destination"]
            if "need" in result:
                st.session_state["pub_need"] = result["need"]
            note = "AI 已幫你填好下面的表單，請檢查後再按「發布」。"
            if len(result["missing"]) > 0:
                note = note + " AI 沒看懂：" + "、".join(result["missing"]) + "，請自己選。"
            st.info(note)

    st.subheader("📝 發起共乘團")
    trip_date = st.selectbox("日期", date_options, key="pub_date", format_func=date_label)
    trip_time = st.selectbox("出發時間", TIME_OPTIONS, key="pub_time")
    start = st.selectbox("出發地", LOCATIONS, key="pub_start")
    destination = st.selectbox("目的地", LOCATIONS, key="pub_dest")
    need = st.selectbox("還缺幾人（一團最多 " + str(MAX_PEOPLE) + " 人，包含你）",
                        NEED_OPTIONS, key="pub_need")
    contact = st.text_input("你的聯絡方式（Demo 請用假資料，例如 LINE: demo_amy）", key="pub_contact")
    st.caption("湊到人之後，由你（發起人）叫 Uber，叫車後再到「我的共乘」填車資，網站會幫大家算好每人付多少。")

    if st.button("發布", key="publish", type="primary"):
        error = trip_data.check_trip(name, contact, trip_date, trip_time, start,
                                     destination, need, today_text, now_time)
        if error != "":
            st.error(error)
        else:
            trips = trip_data.load_trips(DATA_FILE)
            new_trip = trip_data.create_trip(trips, name, contact, trip_date, trip_time,
                                             start, destination, need)
            trip_data.save_trips(trips, DATA_FILE)
            st.session_state["message"] = "發布成功！編號 " + new_trip["trip_id"] + "，到「找共乘」就看得到。"
            st.rerun()


def show_search_page(trips, name, today_text, now_time, today_label, date_options):
    """分頁 2：找共乘團（可以用一句話讓 AI 填條件，也可以自己選）。"""
    set_default("search_date", date_options, date_options[0])
    set_default("search_dest", LOCATIONS, LOCATIONS[len(LOCATIONS) - 1])
    set_default("search_time", TIME_OPTIONS, "08:30")
    if "search_range" not in st.session_state:
        st.session_state["search_range"] = DEFAULT_TIME_RANGE

    st.subheader("✨ 一句話找團")
    st.caption("例：12/1 要趕 9:30 的高鐵")
    sentence = st.text_input("用一句話描述你要去哪、幾點", key="search_sentence")
    if st.button("請 AI 幫我找", key="ai_search"):
        result = ai_helper.parse_search_sentence(sentence, today_label, date_options)
        if "error" in result:
            st.warning(result["error"])
        else:
            if "date" in result:
                st.session_state["search_date"] = result["date"]
            if "destination" in result:
                st.session_state["search_dest"] = result["destination"]
            if "time" in result:
                st.session_state["search_time"] = result["time"]
            note = "AI 已幫你填好搜尋條件，結果在下面，可以再自己調整。"
            if len(result["missing"]) > 0:
                note = note + " AI 沒看懂：" + "、".join(result["missing"]) + "，請自己選。"
            st.info(note)

    st.subheader("🔍 搜尋條件")
    search_date = st.selectbox("日期", date_options, key="search_date", format_func=date_label)
    destination = st.selectbox("目的地", LOCATIONS, key="search_dest")
    want_time = st.selectbox("大概幾點出發", TIME_OPTIONS, key="search_time")
    time_range = st.slider("可以接受前後差幾分鐘", 0, 120, step=10, key="search_range")

    # 條件一改，Streamlit 就會重新執行，結果自動更新，不用另外按搜尋
    results = trip_data.search_trips(trips, search_date, destination, want_time,
                                     time_range, today_text, now_time)
    st.write("找到 " + str(len(results)) + " 團（時間越接近越前面，額滿的排最後）")
    if len(results) == 0:
        st.info("這個時段還沒有人揪團，可以到「發起共乘」自己開一團！")
    for trip in results:
        with st.container(border=True):
            show_trip(trip, False, want_time)
            join_area(trip, name, "search_")

    st.divider()
    with st.expander("📋 看所有還有名額的共乘團"):
        upcoming = trip_data.upcoming_trips(trips, today_text, now_time)
        if len(upcoming) == 0:
            st.write("目前還沒有。")
        for trip in upcoming:
            with st.container(border=True):
                show_trip(trip, False, "")
                join_area(trip, name, "all_")


def show_my_page(trips, name):
    """分頁 3：我發起的團（可以填車資）、我加入的團（可以退出）。"""
    if name == "":
        st.info("請先在左邊輸入你的名字。")
        return

    mine = trip_data.my_trips(trips, name)

    st.subheader("🙋 我發起的團")
    if len(mine["organized"]) == 0:
        st.caption("還沒有。")
    for trip in mine["organized"]:
        with st.container(border=True):
            show_trip(trip, True, "")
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

    st.subheader("🚗 我加入的團")
    if len(mine["joined"]) == 0:
        st.caption("還沒有。")
    for trip in mine["joined"]:
        with st.container(border=True):
            show_trip(trip, True, "")
            if st.button("退出這團", key="leave_" + trip["trip_id"]):
                latest = trip_data.load_trips(DATA_FILE)
                message = trip_data.leave_trip(latest, trip["trip_id"], name)
                if message == "退出成功":
                    trip_data.save_trips(latest, DATA_FILE)
                    st.session_state["message"] = "已退出，名額已經釋出。"
                    st.rerun()
                else:
                    st.error(message)


# ---------- 主程式 ----------

def main():
    st.title("🚗 中大共乘小幫手")
    st.caption("選好日期、目的地和時間，就找得到一起下山的人。Demo 請使用假名字和假聯絡方式。")

    # 現在的日期和時間（用電腦的時間）
    now = datetime.now()
    today_text = str(now)[:10]        # "2026-11-29 12:30:45.123" 取前 10 個字 → "2026-11-29"
    now_time = str(now)[11:16]        # 取第 12～16 個字 → "12:30"
    today_label = date_label(today_text)
    date_options = make_date_options()

    with st.sidebar:
        name = st.text_input("你的名字（Demo 請用假名）", key="user_name").strip()
        st.caption("發團、加入、退出都會用這個名字。換一個名字，就可以假裝成另一位同學。")

    show_message()
    trips = trip_data.load_trips(DATA_FILE)

    tab1, tab2, tab3 = st.tabs(["發起共乘", "找共乘", "我的共乘"])
    with tab1:
        show_publish_page(name, today_text, now_time, today_label, date_options)
    with tab2:
        show_search_page(trips, name, today_text, now_time, today_label, date_options)
    with tab3:
        show_my_page(trips, name)


main()
