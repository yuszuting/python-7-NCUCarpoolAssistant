"""共乘行程的 JSON 讀寫和基本規則。"""

import hashlib
import json
import os
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from config import DESTINATIONS

DATA_FILE = os.environ.get(
    "CARPOOL_DATA_FILE",
    os.path.join(os.path.dirname(__file__), "trips.json"),
)
TAIWAN_TIMEZONE = ZoneInfo("Asia/Taipei")


def taiwan_now():
    """取得台灣目前日期時間。"""
    return datetime.now(TAIWAN_TIMEZONE)


def hash_code(code):
    """將四位數操作代碼轉成雜湊字串；只供假資料原型使用。"""
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def valid_code(code):
    """檢查操作代碼是否剛好是四位數字。"""
    return len(code) == 4 and code.isdigit()


def load_trips(file_path=DATA_FILE):
    """讀取行程；第一次執行時建立空的 JSON 清單。"""
    if not os.path.exists(file_path):
        save_trips([], file_path)
        return []

    try:
        with open(file_path, "r", encoding="utf-8") as data_file:
            trips = json.load(data_file)
    except json.JSONDecodeError as error:
        raise ValueError("行程資料格式錯誤，請檢查 trips.json。") from error

    if not isinstance(trips, list):
        raise ValueError("trips.json 最外層必須是清單。")
    return trips


def save_trips(trips, file_path=DATA_FILE):
    """把行程清單寫回 JSON 檔。"""
    with open(file_path, "w", encoding="utf-8") as data_file:
        json.dump(trips, data_file, ensure_ascii=False, indent=2)


def make_trip_id(trips):
    """產生目前沒有被使用的 trip001 格式編號。"""
    number = 1
    existing_ids = []
    for trip in trips:
        existing_ids.append(trip.get("trip_id"))

    while True:
        trip_id = "trip" + str(number).zfill(3)
        if trip_id not in existing_ids:
            return trip_id
        number += 1


def validate_trip(trip_data, now=None):
    """檢查建立行程所需欄位，通過時回傳空字串。"""
    if now is None:
        now = taiwan_now()

    trip_type = trip_data.get("trip_type", "driver_trip")
    initiator_name = trip_data.get(
        "initiator_name", trip_data.get("driver_name", "")
    )
    if trip_type not in ("student_request", "driver_trip"):
        return "發起類型不正確。"
    if not str(initiator_name).strip():
        return "發起人姓名不能空白。"
    if not str(trip_data.get("start_place", "")).strip():
        return "出發地點不能空白。"
    if not str(trip_data.get("destination", "")).strip():
        return "目的地不能空白。"

    required_fields = [("start_place", "出發地點"), ("destination", "目的地")]
    for field_name, label in required_fields:
        if not str(trip_data.get(field_name, "")).strip():
            return label + "不能空白。"

    if trip_data.get("destination") not in DESTINATIONS:
        return "目的地請選擇中壢火車站或桃園高鐵站。"

    initiator_code = str(
        trip_data.get("initiator_code", trip_data.get("driver_code", ""))
    )
    if not valid_code(initiator_code):
        return "發起人操作代碼必須是四位數字。"

    try:
        trip_date = date.fromisoformat(str(trip_data.get("date", "")))
        trip_time = time.fromisoformat(str(trip_data.get("time", "")))
    except ValueError:
        return "日期或時間格式不正確。"

    if trip_date < now.date():
        return "出發日期不能早於今天。"
    if trip_date == now.date():
        current_time = now.timetz().replace(tzinfo=None)
        if trip_time <= current_time:
            return "今天的出發時間必須晚於現在。"

    try:
        capacity = int(trip_data.get("capacity"))
        total_fare = int(trip_data.get("total_fare"))
    except (TypeError, ValueError):
        return "可搭人數和總車資必須是整數。"

    if capacity < 1:
        return "可搭人數至少要是 1。"
    if total_fare < 0:
        return "總車資不能小於 0。"
    if trip_type == "driver_trip":
        if not str(trip_data.get("driver_line_id", "")).strip():
            return "司機行程請填入司機 LINE ID，Demo 請使用假資料。"

    return ""


def create_trip(trips, trip_data, now=None):
    """驗證並建立一筆行程，回傳更新後的行程清單。"""
    error_message = validate_trip(trip_data, now)
    if error_message:
        raise ValueError(error_message)

    trip_type = trip_data.get("trip_type", "driver_trip")
    initiator_name = trip_data.get(
        "initiator_name", trip_data.get("driver_name", "")
    ).strip()
    initiator_code = str(
        trip_data.get("initiator_code", trip_data.get("driver_code", ""))
    )

    if trip_type == "driver_trip":
        driver_name = trip_data.get("driver_name", initiator_name).strip()
        driver_code_hash = hash_code(
            str(trip_data.get("driver_code", initiator_code))
        )
        driver_line_id = trip_data["driver_line_id"].strip()
    else:
        driver_name = ""
        driver_code_hash = ""
        driver_line_id = ""

    new_trip = {
        "trip_id": make_trip_id(trips),
        "trip_type": trip_type,
        "initiator_name": initiator_name,
        "initiator_code_hash": hash_code(initiator_code),
        "driver_name": driver_name,
        "driver_code_hash": driver_code_hash,
        "driver_line_id": driver_line_id,
        "date": str(trip_data["date"]),
        "time": str(trip_data["time"])[:5],
        "start_place": trip_data["start_place"].strip(),
        "destination": trip_data["destination"],
        "capacity": int(trip_data["capacity"]),
        "total_fare": int(trip_data["total_fare"]),
        "members": [],
        "status": "open",
        "cancel_reason": "",
    }
    trips.append(new_trip)
    return trips


def get_remaining_seats(trip):
    """回傳還能加入幾位乘客。"""
    return max(0, int(trip["capacity"]) - len(trip["members"]))


def calculate_fare_per_member(trip):
    """回傳每位乘客先付金額及由發起人吸收的餘額。"""
    member_count = len(trip["members"])
    if member_count == 0:
        return None, None

    total_fare = int(trip["total_fare"])
    fare_per_member = total_fare // member_count
    organizer_remainder = total_fare - fare_per_member * member_count
    return fare_per_member, organizer_remainder


def calculate_departure_time(target_time, route_minutes, buffer_minutes):
    """依已查證車程和緩衝時間計算最晚出發時間。"""
    target = datetime.strptime(target_time, "%H:%M")
    target_minutes = target.hour * 60 + target.minute
    latest_minutes = target_minutes - int(route_minutes) - int(buffer_minutes)
    if latest_minutes < 0:
        raise ValueError("計算出的最晚出發時間落在前一天。")

    latest_hour = latest_minutes // 60
    latest_minute = latest_minutes % 60
    return str(latest_hour).zfill(2) + ":" + str(latest_minute).zfill(2)


def expire_old_trips(trips, now=None):
    """把已過出發時間且仍開放的行程標為 expired。"""
    if now is None:
        now = taiwan_now()

    for trip in trips:
        if trip.get("status") != "open":
            continue
        trip_datetime = datetime.strptime(
            trip["date"] + " " + trip["time"], "%Y-%m-%d %H:%M"
        ).replace(tzinfo=TAIWAN_TIMEZONE)
        if trip_datetime <= now:
            trip["status"] = "expired"
    return trips


def _minutes_after_midnight(time_text):
    """把 HH:MM 時間轉成從午夜起算的分鐘數。"""
    parsed_time = datetime.strptime(time_text, "%H:%M")
    return parsed_time.hour * 60 + parsed_time.minute


def search_trips(trips, conditions, now=None):
    """依已確認的條件找出可加入行程，並依時間接近程度排序。"""
    if now is None:
        now = taiwan_now()

    matches = []
    exact_time = conditions.get("time")
    time_period = conditions.get("time_period")
    latest_departure = conditions.get("latest_departure")
    tolerance = int(conditions.get("time_tolerance", 30))

    for trip in trips:
        if trip.get("status") != "open":
            continue
        if trip["date"] != conditions.get("date"):
            continue
        if trip["destination"] != conditions.get("destination"):
            continue
        if get_remaining_seats(trip) <= 0:
            continue

        trip_datetime = datetime.strptime(
            trip["date"] + " " + trip["time"], "%Y-%m-%d %H:%M"
        ).replace(tzinfo=TAIWAN_TIMEZONE)
        if trip_datetime <= now:
            continue

        trip_minutes = _minutes_after_midnight(trip["time"])
        if latest_departure:
            latest_minutes = _minutes_after_midnight(latest_departure)
            if trip_minutes > latest_minutes:
                continue
            time_difference = latest_minutes - trip_minutes
        elif exact_time:
            desired_minutes = _minutes_after_midnight(exact_time)
            time_difference = abs(trip_minutes - desired_minutes)
            if time_difference > tolerance:
                continue
        elif time_period:
            from config import TIME_PERIODS

            if time_period not in TIME_PERIODS:
                continue
            start_minute, end_minute = TIME_PERIODS[time_period]
            if not start_minute <= trip_minutes < end_minute:
                continue
            time_difference = trip_minutes
        else:
            time_difference = trip_minutes

        matches.append((time_difference, trip))

    matches.sort(key=lambda result: result[0])
    return [result[1] for result in matches]


def join_trip(trip_id, student_name, code, file_path=DATA_FILE, now=None):
    """加入行程；每次操作前重新讀檔並檢查名額。"""
    student_name = student_name.strip()
    if not student_name:
        return load_trips(file_path), "請先輸入姓名。"
    if not valid_code(code):
        return load_trips(file_path), "操作代碼必須是四位數字。"

    trips = expire_old_trips(load_trips(file_path), now)
    for trip in trips:
        if trip["trip_id"] != trip_id:
            continue
        if trip["status"] != "open":
            save_trips(trips, file_path)
            return trips, "這個共乘團已取消或過期，不能加入。"
        if trip.get("driver_name") == student_name:
            return trips, "司機不能以乘客身分加入自己的共乘團。"
        if trip.get("initiator_name") == student_name:
            return trips, "發起人不能以乘客身分加入自己的共乘團。"
        for member in trip["members"]:
            if member["name"] == student_name:
                return trips, "你已經加入這個共乘團。"
        if get_remaining_seats(trip) <= 0:
            return trips, "這個共乘團已額滿。"

        trip["members"].append(
            {"name": student_name, "code_hash": hash_code(code)}
        )
        save_trips(trips, file_path)
        return trips, "加入成功。"

    return trips, "找不到這個共乘團。"


def leave_trip(trip_id, student_name, code, file_path=DATA_FILE):
    """驗證姓名和代碼後退出行程，並釋出座位。"""
    student_name = student_name.strip()
    if not valid_code(code):
        return load_trips(file_path), "操作代碼必須是四位數字。"

    trips = load_trips(file_path)
    for trip in trips:
        if trip["trip_id"] != trip_id:
            continue
        for member in trip["members"]:
            if member["name"] == student_name:
                if member["code_hash"] != hash_code(code):
                    return trips, "操作代碼不正確，無法退出。"
                trip["members"].remove(member)
                save_trips(trips, file_path)
                return trips, "已退出共乘團，座位已釋出。"
        return trips, "找不到你的加入記錄。"
    return trips, "找不到這個共乘團。"


def accept_trip(trip_id, driver_name, driver_code, driver_line_id,
               file_path=DATA_FILE, now=None):
    """司機接下學生發起的需求行程。"""
    driver_name = driver_name.strip()
    driver_line_id = driver_line_id.strip()
    if not driver_name:
        return load_trips(file_path), "請輸入司機姓名。"
    if not valid_code(driver_code):
        return load_trips(file_path), "司機操作代碼必須是四位數字。"
    if not driver_line_id:
        return load_trips(file_path), "請輸入司機 LINE ID，Demo 請使用假資料。"

    trips = expire_old_trips(load_trips(file_path), now)
    for trip in trips:
        if trip["trip_id"] != trip_id:
            continue
        if trip.get("status") != "open":
            return trips, "這個共乘需求已取消或過期。"
        if trip.get("trip_type") != "student_request":
            return trips, "這個行程不是等待司機接單的學生需求。"
        if trip.get("driver_name"):
            return trips, "這個共乘需求已經有司機接單。"
        if trip.get("initiator_name") == driver_name:
            return trips, "學生發起人不能接自己的需求。"

        trip["trip_type"] = "accepted_request"
        trip["driver_name"] = driver_name
        trip["driver_code_hash"] = hash_code(driver_code)
        trip["driver_line_id"] = driver_line_id
        save_trips(trips, file_path)
        return trips, "司機接單成功。"
    return trips, "找不到這個共乘需求。"


def cancel_acceptance(trip_id, driver_name, driver_code, reason,
                      file_path=DATA_FILE, now=None):
    """取消司機對學生需求的接單，保留原本的共乘需求。"""
    driver_name = driver_name.strip()
    if not driver_name:
        return load_trips(file_path), "請輸入司機姓名。"
    if not valid_code(driver_code):
        return load_trips(file_path), "司機操作代碼必須是四位數字。"

    trips = expire_old_trips(load_trips(file_path), now)
    for trip in trips:
        if trip["trip_id"] != trip_id:
            continue
        if trip.get("trip_type") != "accepted_request":
            return trips, "這個行程沒有等待中的司機接單。"
        if trip.get("driver_name") != driver_name:
            return trips, "找不到你接下的學生共乘需求。"
        if trip.get("driver_code_hash") != hash_code(driver_code):
            return trips, "司機操作代碼不正確，無法取消接單。"
        if trip.get("status") != "open":
            return trips, "這筆共乘需求已取消或過期，無法取消接單。"
        if trip["members"] and not reason.strip():
            return trips, "已有乘客加入，請填寫取消原因。"

        trip["trip_type"] = "student_request"
        trip["driver_name"] = ""
        trip["driver_code_hash"] = ""
        trip["driver_line_id"] = ""
        save_trips(trips, file_path)
        return trips, "已取消接單，學生共乘需求仍保留。"
    return trips, "找不到這個共乘需求。"


def cancel_trip(trip_id, owner_code, reason, file_path=DATA_FILE, now=None):
    """驗證行程建立者代碼後取消行程；有乘客時必須填原因。"""
    if not valid_code(owner_code):
        return load_trips(file_path), "操作代碼必須是四位數字。"

    trips = load_trips(file_path)
    if now is None:
        now = taiwan_now()

    for trip in trips:
        if trip["trip_id"] != trip_id:
            continue
        owner_hash = trip.get("initiator_code_hash")
        if trip.get("trip_type") == "driver_trip":
            owner_hash = trip.get("driver_code_hash", owner_hash)
        if owner_hash != hash_code(owner_code):
            return trips, "發起人或司機操作代碼不正確。"
        trip_datetime = datetime.strptime(
            trip["date"] + " " + trip["time"], "%Y-%m-%d %H:%M"
        ).replace(tzinfo=TAIWAN_TIMEZONE)
        if trip_datetime <= now:
            return trips, "已開始或已過期的行程不能取消。"
        if trip["members"] and not reason.strip():
            return trips, "已有乘客加入，請填寫取消原因。"

        trip["status"] = "cancelled"
        trip["cancel_reason"] = reason.strip()
        save_trips(trips, file_path)
        return trips, "行程已取消。"
    return trips, "找不到這個共乘團。"


def get_user_trips(trips, user_name):
    """分別回傳使用者建立的行程及加入的行程。"""
    driver_trips = []
    member_trips = []
    for trip in trips:
        if trip.get("initiator_name") == user_name:
            driver_trips.append(trip)
        elif trip.get("driver_name") == user_name:
            driver_trips.append(trip)
        for member in trip["members"]:
            if member["name"] == user_name:
                member_trips.append(trip)
                break
    return driver_trips, member_trips


def verify_user_identity(trips, user_name, code):
    """確認姓名及四位數代碼符合建立者或加入者記錄。"""
    if not user_name.strip() or not valid_code(code):
        return False

    code_hash = hash_code(code)
    for trip in trips:
        if (
            trip.get("initiator_name") == user_name
            and trip.get("initiator_code_hash") == code_hash
        ):
            return True
        if (
            trip.get("driver_name") == user_name
            and trip.get("driver_code_hash") == code_hash
        ):
            return True
        for member in trip["members"]:
            if member["name"] == user_name and member["code_hash"] == code_hash:
                return True
    return False


def delete_user_data(user_name, code, file_path=DATA_FILE):
    """刪除本人建立的行程及在其他行程中的加入記錄。"""
    if not valid_code(code):
        return load_trips(file_path), "操作代碼必須是四位數字。"

    trips = load_trips(file_path)
    kept_trips = []
    removed_count = 0

    for trip in trips:
        if trip.get("initiator_name") == user_name:
            if trip.get("initiator_code_hash") != hash_code(code):
                return trips, "發起人操作代碼不正確，沒有刪除資料。"
            removed_count += 1
            continue
        if trip.get("driver_name") == user_name:
            if trip.get("driver_code_hash") != hash_code(code):
                return trips, "司機操作代碼不正確，沒有刪除資料。"
            if trip.get("trip_type") == "accepted_request":
                trip["trip_type"] = "student_request"
                trip["driver_name"] = ""
                trip["driver_code_hash"] = ""
                trip["driver_line_id"] = ""
                removed_count += 1
                kept_trips.append(trip)
                continue
            removed_count += 1
            continue

        for member in trip["members"][:]:
            if member["name"] == user_name:
                if member["code_hash"] != hash_code(code):
                    return trips, "乘客操作代碼不正確，沒有刪除資料。"
                trip["members"].remove(member)
                removed_count += 1
        kept_trips.append(trip)

    save_trips(kept_trips, file_path)
    return kept_trips, "刪除完成，共移除 " + str(removed_count) + " 筆個人資料。"

