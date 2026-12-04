# trip_data.py
# 共乘團的「規則」都寫在這裡：讀寫檔案、檢查資料、加入、退出、搜尋、算車資。
# 這裡的函式不碰網頁畫面，所以可以單獨測試（見 test_trip_data.py）。
#
# 一筆共乘團（trip）是一個 dict，長這樣：
# {
#     "trip_id": "trip001",          # 編號
#     "organizer": "陳小明",          # 發起人
#     "date": "2026-12-01",          # 出發日期
#     "time": "08:30",               # 出發時間
#     "start": "中大正門",            # 出發地
#     "destination": "桃園高鐵站",     # 目的地
#     "need": 3,                     # 還缺幾人（不含發起人）
#     "fare": 0,                     # Uber 總車資，還沒填是 0
#     "members": ["林小華"],          # 已加入的人
#     "cancelled": False,            # 發起人取消了沒
#     "messages": [                  # 團內留言板，只有團裡的人看得到
#         {"name": "林小華", "time": "11-30 21:05", "text": "我在正門等"}
#     ]
# }

import json
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from config import LOCATIONS, MAX_MESSAGE_LENGTH, MAX_PEOPLE, MAX_PLACE_LENGTH


# ---------- 讀寫檔案 ----------

SUPABASE_TABLE = "app_data"
_supabase_client = None
_supabase_credentials = None
TAIPEI_TIMEZONE = ZoneInfo("Asia/Taipei")


def _supabase_settings():
    """有設定 Supabase 網址和金鑰才使用雲端；兩者都沒設定就使用本機 JSON。"""
    url = os.environ.get("SUPABASE_URL", "").strip()
    key = os.environ.get("SUPABASE_KEY", "").strip()
    if url == "" and key == "":
        return None
    if url == "" or key == "":
        raise RuntimeError("Supabase 設定不完整，請同時設定 SUPABASE_URL 和 SUPABASE_KEY。")
    return url, key


def _get_supabase_client():
    """建立並重用 Supabase 連線。金鑰只從環境變數或 Streamlit Secrets 讀取。"""
    global _supabase_client, _supabase_credentials
    credentials = _supabase_settings()
    if credentials is None:
        raise RuntimeError("尚未設定 Supabase 連線。")
    if _supabase_client is None or _supabase_credentials != credentials:
        from supabase import create_client

        _supabase_client = create_client(credentials[0], credentials[1])
        _supabase_credentials = credentials
    return _supabase_client


def _load_cloud_data(data_name, default_value):
    response = (
        _get_supabase_client()
        .table(SUPABASE_TABLE)
        .select("data")
        .eq("name", data_name)
        .execute()
    )
    if len(response.data) == 0:
        return default_value
    return response.data[0]["data"]


def _save_cloud_data(data_name, value):
    _get_supabase_client().table(SUPABASE_TABLE).upsert(
        {"name": data_name, "data": value}
    ).execute()


def load_trips(path):
    """讀取行程並刪除出發時間已超過一小時的行程。"""
    if _supabase_settings() is not None:
        trips = _load_cloud_data("trips", [])
    else:
        if not os.path.exists(path):
            return []
        with open(path, "r", encoding="utf-8") as f:
            trips = json.load(f)

    current_time = datetime.now(TAIPEI_TIMEZONE).replace(tzinfo=None)
    remaining_trips = remove_expired_trips(trips, current_time)
    if len(remaining_trips) != len(trips):
        save_trips(remaining_trips, path)
    return remaining_trips


def save_trips(trips, path):
    """雲端設定完成時寫入 Supabase，否則寫本機 JSON。"""
    if _supabase_settings() is not None:
        _save_cloud_data("trips", trips)
        return
    with open(path, "w", encoding="utf-8") as f:
        # ensure_ascii=False：中文才不會變成 中 這種符號
        # indent=2：存檔時排整齊，打開檔案比較好讀
        json.dump(trips, f, ensure_ascii=False, indent=2)


# ---------- 名字與四位數代碼 ----------
# 網站沒有真正的登入，用「名字 + 四位數代碼」證明你就是你，避免別人打你的名字冒用你。
# users 是一個 dict，例如 {"阿華": "1234", "小明": "5678"}，存在 users.json。

def load_users(path):
    """雲端設定完成時從 Supabase 讀取，否則讀本機 JSON。"""
    if _supabase_settings() is not None:
        return _load_cloud_data("users", {})
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        users = json.load(f)
    return users


def save_users(users, path):
    """雲端設定完成時寫入 Supabase，否則寫本機 JSON。"""
    if _supabase_settings() is not None:
        _save_cloud_data("users", users)
        return
    with open(path, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)


def valid_code(code):
    """代碼是不是剛好 4 個數字。"""
    return len(code) == 4 and code.isdigit()


def login(users, name, code):
    """
    檢查名字和代碼。
    - 第一次用這個名字：記住它的代碼，回傳 "新使用者"（呼叫的地方要記得存檔）
    - 名字用過、代碼也對：回傳 "登入成功"
    - 其他情況：回傳錯誤原因
    """
    name = name.strip()
    if name == "":
        return "請輸入名字。"
    if not valid_code(code):
        return "代碼要是 4 個數字。"
    if name not in users:
        users[name] = code
        return "新使用者"
    if users[name] != code:
        return "這個名字已經有人用了，代碼不對。"
    return "登入成功"


# ---------- 時間的小工具 ----------

def time_to_minutes(time_text):
    """把 "08:30" 轉成從 0 點開始算的分鐘數：8*60+30 = 510。"""
    parts = time_text.split(":")
    return int(parts[0]) * 60 + int(parts[1])


def minutes_to_time(minutes):
    """把 510 轉回 "08:30"。"""
    hour = minutes // 60
    minute = minutes % 60
    hour_text = str(hour)
    minute_text = str(minute)
    if hour < 10:
        hour_text = "0" + hour_text
    if minute < 10:
        minute_text = "0" + minute_text
    return hour_text + ":" + minute_text


def make_time_options():
    """產生時間選單：00:00、00:10、00:20……23:50，每 10 分鐘一個。"""
    options = []
    for minutes in range(0, 24 * 60, 10):
        options.append(minutes_to_time(minutes))
    return options


def is_cancelled(trip):
    """這團是不是被發起人取消了。舊資料沒有 "cancelled" 這個欄位，就當作沒取消。"""
    if "cancelled" not in trip:
        return False
    return trip["cancelled"]


def is_past(trip, today, now_time):
    """這團是不是已經出發了？today 是 "2026-11-29"，now_time 是 "12:30"。"""
    # 日期和時間都是固定格式的字串，可以直接用 < 比較先後
    if trip["date"] < today:
        return True
    if trip["date"] == today and trip["time"] <= now_time:
        return True
    return False


def remove_expired_trips(trips, now):
    """移除出發時間已達一小時前的行程，now 使用台灣當地時間。"""
    cutoff = now - timedelta(hours=1)
    remaining_trips = []
    for trip in trips:
        departure = datetime.fromisoformat(trip["date"] + "T" + trip["time"])
        if departure > cutoff:
            remaining_trips.append(trip)
    return remaining_trips


# ---------- 排序 ----------

def sort_trips(trips, keys):
    """
    依照 keys 由小到大排序 trips，回傳新的 list。
    keys[0] 是 trips[0] 的排序依據，keys[1] 是 trips[1] 的……以此類推。
    做法：一筆一筆拿出來，插到已經排好的 list 裡正確的位置（插入排序）。
    """
    sorted_trips = []
    sorted_keys = []
    for i in range(len(trips)):
        position = len(sorted_keys)          # 預設放在最後面
        for j in range(len(sorted_keys)):
            if keys[i] < sorted_keys[j]:     # 找到第一個比它大的，就插在那裡
                position = j
                break
        sorted_keys.insert(position, keys[i])
        sorted_trips.insert(position, trips[i])
    return sorted_trips


# ---------- 人數與車資 ----------

def people_count(trip):
    """目前這團總共幾個人：發起人 1 人 + 已加入的人。"""
    return 1 + len(trip["members"])


def remaining_seats(trip):
    """還剩幾個名額。"""
    return trip["need"] - len(trip["members"])


def is_full(trip):
    """是不是已經額滿。"""
    return remaining_seats(trip) <= 0


def split_fare(trip):
    """
    算每個人要付多少錢。車上所有人（包含發起人）平分。
    除不盡的零頭由發起人多付，因為是發起人叫車、付錢給 Uber。
    例：100 元、3 人 → 每人 33 元，發起人多付 1 元。
    回傳 dict：{"each": 每人金額, "extra": 發起人多付的零頭}。
    """
    count = people_count(trip)
    each = trip["fare"] // count       # // 是整數除法：100 // 3 = 33
    extra = trip["fare"] % count       # % 是餘數：100 % 3 = 1
    return {"each": each, "extra": extra}


# ---------- 地點 ----------

def all_locations(trips):
    """
    下拉選單要顯示的地點：config.py 的預設地點，再加上大家自己新增、已經用在共乘團裡的地點。
    這樣有人新增過「中壢後站」，下一個人就能直接選，不用自己打，寫法也會一致。
    """
    result = []
    for place in LOCATIONS:
        result.append(place)
    for trip in trips:
        if trip["start"] not in result:
            result.append(trip["start"])
        if trip["destination"] not in result:
            result.append(trip["destination"])
    return result


# ---------- 建立共乘團 ----------

def make_trip_id(trips):
    """產生新的編號：找出目前最大的號碼再加 1，例如 trip001 → trip002。"""
    biggest = 0
    for trip in trips:
        number = int(trip["trip_id"][4:])    # "trip007" 去掉前 4 個字 → 7
        if number > biggest:
            biggest = number
    new_number = str(biggest + 1)
    while len(new_number) < 3:               # 補 0 補到 3 位數
        new_number = "0" + new_number
    return "trip" + new_number


def check_trip(organizer, date, time, start, destination, need, today, now_time):
    """檢查發團資料。沒問題回傳空字串 ""，有問題回傳中文錯誤訊息。"""
    if organizer.strip() == "":
        return "請先登入，再發布共乘行程。"
    start = start.strip()
    destination = destination.strip()
    if start == "" or destination == "":
        return "請選擇或輸入出發地和目的地。"
    if len(start) > MAX_PLACE_LENGTH or len(destination) > MAX_PLACE_LENGTH:
        return "地點名稱最多 " + str(MAX_PLACE_LENGTH) + " 個字。"
    if start == destination:
        return "出發地和目的地不能一樣。"
    if need < 1 or need > MAX_PEOPLE - 1:
        return "還缺幾人要在 1 到 " + str(MAX_PEOPLE - 1) + " 之間（一團最多 " + str(MAX_PEOPLE) + " 人）。"
    if date < today:
        return "日期不能早於今天。"
    if date == today and time <= now_time:
        return "今天的出發時間要晚於現在。"
    return ""


def create_trip(trips, organizer, date, time, start, destination, need):
    """建立一筆共乘團並加進 trips。呼叫前要先用 check_trip() 檢查過。"""
    new_trip = {
        "trip_id": make_trip_id(trips),
        "organizer": organizer.strip(),
        "date": date,
        "time": time,
        "start": start.strip(),
        "destination": destination.strip(),
        "need": need,
        "fare": 0,
        "members": [],
        "cancelled": False,
        "messages": [],
    }
    trips.append(new_trip)
    return new_trip


# ---------- 找、加入、退出、填車資 ----------

def find_trip(trips, trip_id):
    """用編號找共乘團，找不到回傳 None。"""
    for trip in trips:
        if trip["trip_id"] == trip_id:
            return trip
    return None


def join_trip(trips, trip_id, name):
    """加入共乘團。成功回傳 "加入成功"，失敗回傳原因。"""
    name = name.strip()
    if name == "":
        return "請先登入，再加入共乘團。"
    trip = find_trip(trips, trip_id)
    if trip is None:
        return "找不到這個共乘團。"
    if name == trip["organizer"]:
        return "你是這團的發起人，不用再加入。"
    if is_cancelled(trip):
        return "這團已經取消了。"
    if name in trip["members"]:
        return "你已經在這團裡了。"
    if is_full(trip):
        return "這團已經額滿了。"
    trip["members"].append(name)
    return "加入成功"


def leave_trip(trips, trip_id, name):
    """退出共乘團。成功回傳 "退出成功"，失敗回傳原因。"""
    trip = find_trip(trips, trip_id)
    if trip is None:
        return "找不到這個共乘團。"
    if name not in trip["members"]:
        return "你不在這團裡。"
    trip["members"].remove(name)
    return "退出成功"


def set_fare(trips, trip_id, name, fare):
    """發起人填入 Uber 車資。成功回傳 "車資已更新"，失敗回傳原因。"""
    trip = find_trip(trips, trip_id)
    if trip is None:
        return "找不到這個共乘團。"
    if name != trip["organizer"]:
        return "只有發起人可以填車資。"
    if is_cancelled(trip):
        return "這團已經取消了。"
    if fare <= 0:
        return "車資要大於 0 元。"
    trip["fare"] = fare
    return "車資已更新"


def cancel_trip(trips, trip_id, name, reason, now_text):
    """
    發起人取消自己的團。成功回傳 "已取消"，失敗回傳原因。
    不直接刪掉資料，而是標記成已取消，這樣已加入的人還看得到這團被取消了。
    會自動在留言板留一則通知，reason（取消原因）可以是空白。
    """
    trip = find_trip(trips, trip_id)
    if trip is None:
        return "找不到這個共乘團。"
    if name != trip["organizer"]:
        return "只有發起人可以取消這團。"
    if is_cancelled(trip):
        return "這團已經取消過了。"
    text = "🚫 發起人取消了這團"
    if reason.strip() != "":
        text = text + "：" + reason.strip()
    get_messages(trip).append({"name": name, "time": now_text, "text": text})
    trip["cancelled"] = True
    return "已取消"


# ---------- 團內留言板 ----------

def is_in_trip(trip, name):
    """這個人是不是這團的人（發起人或已加入的人）。"""
    return name == trip["organizer"] or name in trip["members"]


def get_messages(trip):
    """拿出這團的留言。舊資料可能沒有 "messages"，就先補一個空的 list。"""
    if "messages" not in trip:
        trip["messages"] = []
    return trip["messages"]


def add_message(trips, trip_id, name, text, now_text):
    """在團內留言。成功回傳 "留言成功"，失敗回傳原因。now_text 是留言時間，例如 "11-30 21:05"。"""
    text = text.strip()
    trip = find_trip(trips, trip_id)
    if trip is None:
        return "找不到這個共乘團。"
    if not is_in_trip(trip, name):
        return "只有這團的人可以留言。"
    if is_cancelled(trip):
        return "這團已經取消，不能再留言。"
    if text == "":
        return "請先輸入留言內容。"
    if len(text) > MAX_MESSAGE_LENGTH:
        return "留言最多 " + str(MAX_MESSAGE_LENGTH) + " 個字。"
    get_messages(trip).append({"name": name, "time": now_text, "text": text})
    return "留言成功"


# ---------- 搜尋與列表 ----------

def search_trips(trips, date, destination, want_time, time_range, today, now_time, start=""):
    """
    找出符合條件的團；date、destination、want_time 或 start 是空字串時代表不限制。
    有輸入希望時間時，依時間差排序；否則依日期和時間排序。
    還有名額的排前面，額滿的排最後。
    """
    open_trips = []
    open_keys = []
    full_trips = []
    full_keys = []
    if want_time != "":
        want = time_to_minutes(want_time)

    for trip in trips:
        if is_past(trip, today, now_time) or is_cancelled(trip):
            continue
        if date != "" and trip["date"] != date:
            continue
        if destination != "" and trip["destination"] != destination:
            continue
        if start != "" and trip["start"] != start:
            continue
        if want_time == "":
            difference = trip["date"] + " " + trip["time"]
        else:
            difference = time_to_minutes(trip["time"]) - want
            if difference < 0:
                difference = -difference      # 取絕對值
            if difference > time_range:
                continue
        if is_full(trip):
            full_trips.append(trip)
            full_keys.append(difference)
        else:
            open_trips.append(trip)
            open_keys.append(difference)

    return sort_trips(open_trips, open_keys) + sort_trips(full_trips, full_keys)


def recommend_alternative_trips(trips, destination, want_date, want_time, today, now_time, start=""):
    """找出同目的地、同出發地（若有指定）的近期有空位行程，依日期與時間接近程度排序。"""
    if destination == "":
        return []

    candidates = []
    keys = []
    target_date = date.fromisoformat(want_date) if want_date != "" else None
    target_time = time_to_minutes(want_time) if want_time != "" else None

    for trip in trips:
        if is_past(trip, today, now_time) or is_full(trip) or is_cancelled(trip):
            continue
        if trip["destination"] != destination:
            continue
        if start != "" and trip["start"] != start:
            continue

        day_distance = 0
        if target_date is not None:
            trip_date = date.fromisoformat(trip["date"])
            day_distance = abs((trip_date - target_date).days)
        time_distance = 0
        if target_time is not None:
            time_distance = abs(time_to_minutes(trip["time"]) - target_time)

        candidates.append(trip)
        keys.append((day_distance * 24 * 60 + time_distance, trip["date"], trip["time"]))

    return sort_trips(candidates, keys)[:3]


def upcoming_trips(trips, today, now_time):
    """所有還沒出發、還有名額的團，依出發時間由早到晚排。"""
    result = []
    keys = []
    for trip in trips:
        if is_past(trip, today, now_time) or is_full(trip) or is_cancelled(trip):
            continue
        result.append(trip)
        keys.append(trip["date"] + " " + trip["time"])
    return sort_trips(result, keys)


def my_trips(trips, name):
    """回傳 dict：{"organized": 我發起的團, "joined": 我加入的團}。"""
    organized = []
    joined = []
    for trip in trips:
        if trip["organizer"] == name:
            organized.append(trip)
        elif name in trip["members"]:
            joined.append(trip)
    return {"organized": organized, "joined": joined}
