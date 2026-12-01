"""
中大共乘小幫手 - 模擬資料生成工具

用途：
1. 產生 50 筆模擬共乘紀錄。
2. 測試統計分析與資料視覺化功能。
3. 不修改原始 trips.json。
"""

import json
import random
from datetime import date, timedelta
from pathlib import Path


# ==================================================
# 1. 基本設定
# ==================================================

random.seed(42)

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = BASE_DIR / "trips_demo.json"

START_LOCATIONS = [
    "中大正門",
    "中大後門",
    "中壢火車站",
    "桃園高鐵站"
]

DESTINATIONS = [
    "桃園高鐵站",
    "中壢火車站",
    "中大正門",
    "中大後門",
    "中壢夜市",
    "桃園機場"
]

STUDENTS = [
    "測試同學A",
    "測試同學B",
    "測試同學C"
] + [
    f"模擬同學{i:02d}"
    for i in range(1, 31)
]

TIME_OPTIONS = [
    "07:00", "07:30",
    "08:00", "08:30",
    "09:00", "10:00",
    "12:00", "13:30",
    "15:00", "16:30",
    "17:00", "17:30",
    "18:00", "19:00",
    "20:00", "21:30"
]


# ==================================================
# 2. 建立單筆共乘資料
# ==================================================

def create_demo_trip(index, status):

    organizer = random.choice(STUDENTS)

    start = random.choice(START_LOCATIONS)

    destination = random.choice([
        place for place in DESTINATIONS
        if place != start
    ])

    trip_date = date.today() + timedelta(
        days=random.randint(1, 14)
    )

    trip_time = random.choice(TIME_OPTIONS)

    # 共乘總人數包含發起人
    capacity = random.choice([2, 3, 4])

    need = capacity - 1

    # 根據狀態決定目前人數
    if status == "full":
        member_count = need
        cancelled = False

    elif status == "available":
        member_count = random.randint(0, need - 1)
        cancelled = False

    elif status == "cancelled":
        member_count = random.randint(0, need)
        cancelled = True

    else:
        raise ValueError("未知的共乘狀態")

    # 發起人不可重複成為加入成員
    available_students = [
        student for student in STUDENTS
        if student != organizer
    ]

    members = random.sample(
        available_students,
        member_count
    )

    # 模擬 Uber 車資，部分紀錄尚未填寫
    fare = random.choice([
        0, 180, 240, 300,
        360, 450, 600, 720
    ])

    messages = []

    if cancelled:
        messages.append({
            "name": organizer,
            "time": "11-30 12:00",
            "text": "🚫 發起人取消了這團：模擬測試"
        })

    return {
        "trip_id": f"demo{index:03d}",
        "organizer": organizer,
        "date": trip_date.isoformat(),
        "time": trip_time,
        "start": start,
        "destination": destination,
        "need": need,
        "fare": fare,
        "members": members,
        "cancelled": cancelled,
        "messages": messages
    }


# ==================================================
# 3. 產生 50 筆模擬資料
# ==================================================

def generate_demo_data():

    statuses = (
        ["full"] * 25
        + ["available"] * 20
        + ["cancelled"] * 5
    )

    random.shuffle(statuses)

    trips = []

    for index, status in enumerate(statuses, start=1):

        trip = create_demo_trip(index, status)

        trips.append(trip)

    return trips


# ==================================================
# 4. 儲存模擬資料
# ==================================================

def save_demo_data(trips):

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            trips,
            file,
            ensure_ascii=False,
            indent=4
        )


# ==================================================
# 5. 顯示模擬資料摘要
# ==================================================

def show_summary(trips):

    total = len(trips)

    cancelled = sum(
        trip["cancelled"]
        for trip in trips
    )

    valid = total - cancelled

    full = sum(
        not trip["cancelled"]
        and len(trip["members"]) >= trip["need"]
        for trip in trips
    )

    available = valid - full

    print("=" * 50)
    print("中大共乘小幫手 - 模擬資料生成結果")
    print("=" * 50)

    print(f"累計共乘團數：{total}")
    print(f"未取消共乘團數：{valid}")
    print(f"已額滿團數：{full}")
    print(f"未額滿團數：{available}")
    print(f"已取消團數：{cancelled}")

    if valid > 0:
        print(f"共乘額滿率：{full / valid * 100:.2f}%")

    if total > 0:
        print(f"共乘取消率：{cancelled / total * 100:.2f}%")

    print("=" * 50)
    print(f"資料儲存位置：{OUTPUT_FILE}")
    print("原始 trips.json 未被修改。")
    print("模擬資料生成完成！")


# ==================================================
# 6. 主程式
# ==================================================

if __name__ == "__main__":

    trips = generate_demo_data()

    save_demo_data(trips)

    show_summary(trips)