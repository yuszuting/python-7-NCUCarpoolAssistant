
"""
中大共乘小幫手 - 共乘數據統計分析模組

功能：
1. 共乘團基本統計
2. 共乘額滿率及取消率
3. 平均共乘人數及名額使用率
4. 熱門出發地及目的地分析
5. 熱門出發時段分析
6. 平均車資及預估節省金額
7. 個人共乘紀錄分析
"""

from collections import Counter
from datetime import datetime
import json
from pathlib import Path


# ==================================================
# 1. 讀取共乘資料
# ==================================================

def load_statistics_data(file_path=None):
    """讀取 trips.json，不修改原始資料。"""

    if file_path is None:
        file_path = Path(__file__).resolve().parent / "trips.json"

    file_path = Path(file_path)

    if not file_path.exists():
        return []

    with file_path.open("r", encoding="utf-8") as file:
        trips = json.load(file)

    if not isinstance(trips, list):
        raise ValueError("共乘資料必須為 JSON 陣列")

    return trips


# ==================================================
# 2. 基本資料處理函式
# ==================================================

def get_valid_trips(trips):
    """取得所有未取消的共乘團。"""

    return [
        trip for trip in trips
        if not trip.get("cancelled", False)
    ]


def get_cancelled_trips(trips):
    """取得所有已取消的共乘團。"""

    return [
        trip for trip in trips
        if trip.get("cancelled", False)
    ]


def get_people_count(trip):
    """計算目前共乘人數，包含發起人。"""

    return 1 + len(trip.get("members", []))


def get_capacity(trip):
    """計算共乘團預計總人數。"""

    return 1 + trip["need"]


def is_trip_full(trip):
    """判斷共乘團是否額滿。"""

    return get_people_count(trip) >= get_capacity(trip)


def has_valid_fare(trip):
    """判斷是否已填寫有效車資。"""

    fare = trip.get("fare", 0)

    return (
        isinstance(fare, (int, float))
        and not isinstance(fare, bool)
        and fare > 0
    )


def safe_divide(numerator, denominator):
    """避免分母為零。沒有可計算資料時回傳 None。"""

    if denominator == 0:
        return None

    return numerator / denominator


# ==================================================
# 3. 共乘團基本統計
# ==================================================

def calculate_overview(trips):
    """計算平台整體共乘統計資訊。"""

    valid_trips = get_valid_trips(trips)
    cancelled_trips = get_cancelled_trips(trips)

    total_count = len(trips)
    valid_count = len(valid_trips)
    cancelled_count = len(cancelled_trips)

    full_count = sum(
        1 for trip in valid_trips
        if is_trip_full(trip)
    )

    available_count = valid_count - full_count

    total_people = sum(
        get_people_count(trip)
        for trip in valid_trips
    )

    total_capacity = sum(
        get_capacity(trip)
        for trip in valid_trips
    )

    full_rate = safe_divide(full_count, valid_count)

    cancellation_rate = safe_divide(
        cancelled_count,
        total_count
    )

    average_people = safe_divide(
        total_people,
        valid_count
    )

    occupancy_rate = safe_divide(
        total_people,
        total_capacity
    )

    return {
        "total_trips": total_count,
        "valid_trips": valid_count,
        "cancelled_trips": cancelled_count,
        "full_trips": full_count,
        "available_trips": available_count,
        "total_people": total_people,
        "average_people": average_people,
        "full_rate": (
            full_rate * 100
            if full_rate is not None else None
        ),
        "cancellation_rate": (
            cancellation_rate * 100
            if cancellation_rate is not None else None
        ),
        "occupancy_rate": (
            occupancy_rate * 100
            if occupancy_rate is not None else None
        )
    }


# ==================================================
# 4. 熱門目的地分析
# ==================================================

def destination_statistics(trips):
    """統計未取消共乘團的目的地分布。"""

    valid_trips = get_valid_trips(trips)

    destinations = [
        trip.get("destination") or "未填寫"
        for trip in valid_trips
    ]

    counts = Counter(destinations)

    return dict(counts.most_common())


# ==================================================
# 5. 熱門出發地分析
# ==================================================

def start_statistics(trips):
    """統計未取消共乘團的出發地分布。"""

    valid_trips = get_valid_trips(trips)

    starts = [
        trip.get("start") or "未填寫"
        for trip in valid_trips
    ]

    counts = Counter(starts)

    return dict(counts.most_common())


# ==================================================
# 6. 熱門出發時段分析
# ==================================================

def time_statistics(trips):
    """將出發時間依每三小時進行分組。"""

    time_groups = {
        "00:00-03:00": 0,
        "03:00-06:00": 0,
        "06:00-09:00": 0,
        "09:00-12:00": 0,
        "12:00-15:00": 0,
        "15:00-18:00": 0,
        "18:00-21:00": 0,
        "21:00-24:00": 0
    }

    for trip in get_valid_trips(trips):

        try:
            hour = datetime.strptime(
                trip["time"], "%H:%M"
            ).hour

        except (KeyError, ValueError, TypeError):
            continue

        start_hour = (hour // 3) * 3
        end_hour = start_hour + 3

        label = (
            f"{start_hour:02d}:00-"
            f"{end_hour:02d}:00"
        )

        time_groups[label] += 1

    return time_groups


# ==================================================
# 7. 日期需求分析
# ==================================================

def date_statistics(trips):
    """統計不同出發日期的共乘團數量。"""

    valid_trips = get_valid_trips(trips)

    dates = [
        trip["date"]
        for trip in valid_trips
        if trip.get("date")
    ]

    counts = Counter(dates)

    return dict(sorted(counts.items()))


# ==================================================
# 8. 車資及預估節省金額分析
# ==================================================

def calculate_fare_statistics(trips):
    """統計未取消且已填寫車資的共乘團。"""

    fare_trips = [
        trip for trip in get_valid_trips(trips)
        if has_valid_fare(trip)
    ]

    total_fare = 0
    total_people = 0
    total_savings = 0

    for trip in fare_trips:

        fare = trip["fare"]
        people = get_people_count(trip)

        total_fare += fare
        total_people += people

        # 假設每人單獨叫車都需要相同車資
        total_savings += fare * (people - 1)

    average_fare = safe_divide(
        total_fare,
        total_people
    )

    average_savings = safe_divide(
        total_savings,
        total_people
    )

    return {
        "fare_trip_count": len(fare_trips),
        "total_fare": total_fare,
        "total_people": total_people,
        "average_fare_per_person": average_fare,
        "estimated_total_savings": total_savings,
        "estimated_average_savings": average_savings
    }


# ==================================================
# 9. 個人共乘紀錄分析
# ==================================================

def calculate_personal_statistics(trips, username):
    """統計指定使用者目前保留的共乘紀錄。"""

    personal_trips = [
        trip for trip in trips
        if (
            trip.get("organizer") == username
            or username in trip.get("members", [])
        )
    ]

    valid_trips = get_valid_trips(personal_trips)

    organized_count = sum(
        1 for trip in valid_trips
        if trip.get("organizer") == username
    )

    joined_count = sum(
        1 for trip in valid_trips
        if trip.get("organizer") != username
        and username in trip.get("members", [])
    )

    estimated_expense = 0
    estimated_savings = 0
    fare_trip_count = 0

    for trip in valid_trips:

        if not has_valid_fare(trip):
            continue

        fare = trip["fare"]
        people = get_people_count(trip)

        personal_fare = fare / people

        estimated_expense += personal_fare
        estimated_savings += fare - personal_fare
        fare_trip_count += 1

    return {
        "total_trips": len(personal_trips),
        "valid_trips": len(valid_trips),
        "cancelled_trips": len(
            get_cancelled_trips(personal_trips)
        ),
        "organized_trips": organized_count,
        "joined_trips": joined_count,
        "fare_trip_count": fare_trip_count,
        "estimated_expense": estimated_expense,
        "estimated_savings": estimated_savings,
        "destinations": destination_statistics(
            personal_trips
        )
    }


# ==================================================
# 10. 整合所有統計結果
# ==================================================

def generate_statistics(trips):
    """提供網頁統計分析分頁所需的完整資料。"""

    return {
        "overview": calculate_overview(trips),
        "destinations": destination_statistics(trips),
        "starts": start_statistics(trips),
        "times": time_statistics(trips),
        "dates": date_statistics(trips),
        "fare": calculate_fare_statistics(trips)
    }


# ==================================================
# 11. 終端機執行測試
# ==================================================

if __name__ == "__main__":

    trips = load_statistics_data()

    statistics = generate_statistics(trips)

    print("=" * 50)
    print("中大共乘小幫手 - 統計分析結果")
    print("=" * 50)

    print(
        json.dumps(
            statistics,
            ensure_ascii=False,
            indent=4
        )
    )

    print("=" * 50)
    print("統計分析執行完成！")
