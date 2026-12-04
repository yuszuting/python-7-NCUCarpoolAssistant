# test_trip_data.py
# 不用開網頁，直接檢查 trip_data.py 的規則對不對。
# 執行方式：python3 test_trip_data.py
# assert 的意思是「這件事一定要成立」，不成立程式就會停下來，告訴你哪一行錯了。

from types import SimpleNamespace
from datetime import datetime, timedelta
import json
import tempfile
from unittest.mock import patch

import trip_data

TODAY = "2026-11-29"
NOW = "12:00"

# 1. 時間轉換
assert trip_data.time_to_minutes("08:30") == 510
assert trip_data.minutes_to_time(510) == "08:30"
assert trip_data.minutes_to_time(5) == "00:05"
assert len(trip_data.make_time_options()) == 144        # 一天 24 小時 × 每小時 6 個
print("✓ 時間轉換正確")

# 1-1. 自動移除出發時間已滿一小時的行程
cleanup_now = datetime(2026, 12, 4, 11, 45)
expired_trip = {"trip_id": "expired", "date": "2026-12-04", "time": "10:44"}
one_hour_trip = {"trip_id": "one-hour", "date": "2026-12-04", "time": "10:45"}
recent_trip = {"trip_id": "recent", "date": "2026-12-04", "time": "10:46"}
assert trip_data.remove_expired_trips(
    [expired_trip, one_hour_trip, recent_trip], cleanup_now
) == [recent_trip]

with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".json") as file:
    trips_to_clean = [
        {
            "trip_id": "old-local",
            "date": (cleanup_now - timedelta(hours=2)).strftime("%Y-%m-%d"),
            "time": (cleanup_now - timedelta(hours=2)).strftime("%H:%M"),
        },
        {
            "trip_id": "recent-local",
            "date": (cleanup_now - timedelta(minutes=30)).strftime("%Y-%m-%d"),
            "time": (cleanup_now - timedelta(minutes=30)).strftime("%H:%M"),
        },
    ]
    json.dump(trips_to_clean, file)
    file.flush()
    with patch("trip_data.datetime") as mocked_datetime:
        mocked_datetime.now.return_value = cleanup_now.replace(
            tzinfo=trip_data.TAIPEI_TIMEZONE
        )
        mocked_datetime.fromisoformat = datetime.fromisoformat
        assert trip_data.load_trips(file.name) == [trips_to_clean[1]]
    with open(file.name, "r", encoding="utf-8") as saved_file:
        assert json.load(saved_file) == [trips_to_clean[1]]
print("✓ 出發滿一小時的行程會自動刪除並儲存")

# 2. 發團檢查
ok = trip_data.check_trip("小明", "2026-12-01", "08:30", "中大正門", "桃園高鐵站", 3, TODAY, NOW)
assert ok == ""
assert trip_data.check_trip("", "2026-12-01", "08:30", "中大正門", "桃園高鐵站", 3, TODAY, NOW) != ""
assert trip_data.check_trip("小明", "2026-12-01", "08:30", "中大正門", "中大正門", 3, TODAY, NOW) != ""
assert trip_data.check_trip("小明", "2026-12-01", "08:30", "中大正門", "桃園高鐵站", 4, TODAY, NOW) != ""
assert trip_data.check_trip("小明", "2026-11-28", "08:30", "中大正門", "桃園高鐵站", 3, TODAY, NOW) != ""
assert trip_data.check_trip("小明", TODAY, "11:00", "中大正門", "桃園高鐵站", 3, TODAY, NOW) != ""
assert trip_data.check_trip("小明", "2026-12-01", "08:30", "中壢後站", "中大正門", 1, TODAY, NOW) == ""   # 自己新增的地點
assert trip_data.check_trip("小明", "2026-12-01", "08:30", "   ", "中大正門", 1, TODAY, NOW) != ""        # 選了其他地點但沒填
assert trip_data.check_trip("小明", "2026-12-01", "08:30", "長" * 21, "中大正門", 1, TODAY, NOW) != ""    # 地點名稱太長
print("✓ 發團檢查正確（空白、地點相同、超過 4 人、日期或時間已過都會擋）")

# 3. 建立共乘團，編號自動加 1
trips = []
first = trip_data.create_trip(trips, "小明", "2026-12-01", "08:30", "中大正門", "桃園高鐵站", 3)
second = trip_data.create_trip(trips, "小美", "2026-12-01", "08:50", "中大後門", "桃園高鐵站", 1)
assert first["trip_id"] == "trip001" and second["trip_id"] == "trip002"
assert first["members"] == [] and first["fare"] == 0 and first["messages"] == []
print("✓ 建立共乘團正確")

# 4. 加入與額滿
assert trip_data.join_trip(trips, "trip001", "小明") != "加入成功"      # 發起人不能加入自己的團
assert trip_data.join_trip(trips, "trip001", "阿華") == "加入成功"
assert trip_data.join_trip(trips, "trip001", "阿華") != "加入成功"      # 不能重複加入
assert trip_data.join_trip(trips, "trip001", "小芬") == "加入成功"
assert trip_data.join_trip(trips, "trip001", "小強") == "加入成功"
assert trip_data.is_full(first)
assert trip_data.people_count(first) == 4                              # 發起人 + 3 人
assert trip_data.join_trip(trips, "trip001", "小志") != "加入成功"      # 額滿
print("✓ 加入、重複加入、額滿都正確")

# 5. 退出
assert trip_data.leave_trip(trips, "trip001", "小芬") == "退出成功"
assert trip_data.remaining_seats(first) == 1
assert trip_data.leave_trip(trips, "trip001", "小芬") != "退出成功"     # 已經不在團裡
print("✓ 退出後名額恢復")

# 6. 車資：所有人平分（包含發起人），零頭由發起人多付
assert trip_data.set_fare(trips, "trip001", "阿華", 600) != "車資已更新"   # 只有發起人能填
assert trip_data.set_fare(trips, "trip001", "小明", 0) != "車資已更新"     # 要大於 0
assert trip_data.set_fare(trips, "trip001", "小明", 600) == "車資已更新"
assert trip_data.split_fare(first) == {"each": 200, "extra": 0}           # 600 元 ÷ 3 人
trip_data.join_trip(trips, "trip001", "小芬")
assert trip_data.split_fare(first) == {"each": 150, "extra": 0}           # 600 元 ÷ 4 人
first["fare"] = 100
assert trip_data.split_fare(first) == {"each": 25, "extra": 0}
second["fare"] = 100
trip_data.join_trip(trips, "trip002", "阿華")
assert trip_data.split_fare(second) == {"each": 50, "extra": 0}
third = trip_data.create_trip(trips, "小王", "2026-12-01", "09:00", "中大正門", "桃園高鐵站", 2)
trip_data.join_trip(trips, "trip003", "甲")
trip_data.join_trip(trips, "trip003", "乙")
third["fare"] = 100
assert trip_data.split_fare(third) == {"each": 33, "extra": 1}           # 100 ÷ 3 = 33 餘 1
print("✓ 車資平分正確（發起人也要付）")

# 7. 搜尋：時間範圍內、依時間差排序、額滿排最後
search_list = []
a = trip_data.create_trip(search_list, "A", "2026-12-01", "08:30", "中大正門", "桃園高鐵站", 2)   # 差 15 分
b = trip_data.create_trip(search_list, "B", "2026-12-01", "08:50", "中大正門", "桃園高鐵站", 2)   # 差 5 分
c = trip_data.create_trip(search_list, "C", "2026-12-01", "08:40", "中大正門", "桃園高鐵站", 1)   # 差 5 分，但會額滿
d = trip_data.create_trip(search_list, "D", "2026-12-01", "10:00", "中大正門", "桃園高鐵站", 2)   # 差 75 分
trip_data.join_trip(search_list, c["trip_id"], "某人")
found = trip_data.search_trips(search_list, "2026-12-01", "桃園高鐵站", "08:45", 30, TODAY, NOW)
ids = []
for trip in found:
    ids.append(trip["organizer"])
assert ids == ["B", "A", "C"], ids          # 有名額的依時間差排，額滿的 C 排最後，D 太遠不出現
assert trip_data.search_trips(search_list, "2026-12-01", "中壢火車站", "08:45", 30, TODAY, NOW) == []
assert len(trip_data.upcoming_trips(search_list, TODAY, NOW)) == 3   # 額滿的 C 不列出
all_found = trip_data.search_trips(search_list, "", "", "", 30, TODAY, NOW)
assert [trip["organizer"] for trip in all_found] == ["A", "B", "D", "C"]
assert [trip["organizer"] for trip in trip_data.search_trips(
    search_list, "", "桃園高鐵站", "", 30, TODAY, NOW
)] == ["A", "B", "D", "C"]
print("✓ 搜尋正確")

# 7-1. 沒有符合條件時，推薦最近的同目的地、同出發地且有空位行程
alternative_list = []
near_same_day = trip_data.create_trip(
    alternative_list, "近時段", "2026-12-01", "09:30", "中大正門", "桃園高鐵站", 2
)
next_day = trip_data.create_trip(
    alternative_list, "隔天", "2026-12-02", "08:40", "中大正門", "桃園高鐵站", 2
)
trip_data.create_trip(
    alternative_list, "不同出發地", "2026-12-01", "08:35", "中大後門", "桃園高鐵站", 2
)
trip_data.create_trip(
    alternative_list, "不同目的地", "2026-12-01", "08:35", "中大正門", "中壢火車站", 2
)
full_alternative = trip_data.create_trip(
    alternative_list, "額滿", "2026-12-01", "08:31", "中大正門", "桃園高鐵站", 1
)
trip_data.join_trip(alternative_list, full_alternative["trip_id"], "已加入")
cancelled_alternative = trip_data.create_trip(
    alternative_list, "已取消", "2026-12-01", "08:32", "中大正門", "桃園高鐵站", 2
)
trip_data.cancel_trip(
    alternative_list, cancelled_alternative["trip_id"], "已取消", "測試", "11-29 12:00"
)
alternatives = trip_data.recommend_alternative_trips(
    alternative_list, "桃園高鐵站", "2026-12-01", "08:30", TODAY, NOW, "中大正門"
)
assert [trip["organizer"] for trip in alternatives] == ["近時段", "隔天"]
assert trip_data.recommend_alternative_trips(
    alternative_list, "", "2026-12-01", "08:30", TODAY, NOW
) == []
print("✓ 替代行程推薦會保留目的地與出發地，並排除額滿和取消行程")

# 8. 已經出發的團不會出現
assert trip_data.search_trips(search_list, "2026-12-01", "桃園高鐵站", "08:45", 30, "2026-12-02", NOW) == []
assert trip_data.search_trips(search_list, "2026-12-01", "桃園高鐵站", "08:45", 30, "2026-12-01", "08:35") != []
print("✓ 過期的團不會出現在搜尋結果")

# 9. 我的共乘
mine = trip_data.my_trips(trips, "阿華")
assert len(mine["organized"]) == 0 and len(mine["joined"]) == 2
mine = trip_data.my_trips(trips, "小明")
assert len(mine["organized"]) == 1
print("✓ 我的共乘正確")

# 10. 地點選單：預設地點 + 大家新增過的地點，不重複
places_trips = []
trip_data.create_trip(places_trips, "E", "2026-12-02", "18:00", " 中壢後站 ", "中大正門", 1)  # 前後空白會去掉
trip_data.create_trip(places_trips, "F", "2026-12-02", "19:00", "中壢後站", "中大後門", 1)
places = trip_data.all_locations(places_trips)
assert places == ["中大正門", "中大後門", "中壢火車站", "桃園高鐵站", "中壢後站"], places
print("✓ 新增的地點會出現在選單，而且不會重複")

# 11. 團內留言板：只有團裡的人能留言
assert trip_data.add_message(trips, "trip001", "阿華", "我在正門等", "11-30 21:05") == "留言成功"
assert trip_data.add_message(trips, "trip001", "小明", "好，我 8:20 到", "11-30 21:06") == "留言成功"
assert trip_data.add_message(trips, "trip001", "路人", "我也要", "11-30 21:07") != "留言成功"   # 不是團裡的人
assert trip_data.add_message(trips, "trip001", "阿華", "   ", "11-30 21:08") != "留言成功"     # 空白
assert trip_data.add_message(trips, "trip001", "阿華", "長" * 201, "11-30 21:09") != "留言成功"  # 太長
messages = trip_data.get_messages(first)
assert len(messages) == 2 and messages[0]["name"] == "阿華" and messages[1]["text"] == "好，我 8:20 到"
old_trip = {"organizer": "舊", "members": []}                 # 舊資料沒有 messages 也不會出錯
assert trip_data.get_messages(old_trip) == []
print("✓ 團內留言板正確（只有團裡的人能留言）")

# 12. 取消共乘：只有發起人能取消，取消後不能加入、留言、填車資，也搜尋不到
cancel_list = []
g = trip_data.create_trip(cancel_list, "小明", "2026-12-03", "10:00", "中大正門", "中壢火車站", 2)
trip_data.join_trip(cancel_list, g["trip_id"], "阿華")
assert trip_data.cancel_trip(cancel_list, g["trip_id"], "阿華", "", "12-01 09:00") != "已取消"     # 不是發起人
assert trip_data.cancel_trip(cancel_list, g["trip_id"], "小明", "臨時有事", "12-01 09:00") == "已取消"
assert trip_data.is_cancelled(g)
assert trip_data.get_messages(g)[-1]["text"] == "🚫 發起人取消了這團：臨時有事"                    # 自動通知
assert trip_data.cancel_trip(cancel_list, g["trip_id"], "小明", "", "12-01 09:01") != "已取消"     # 不能取消兩次
assert trip_data.join_trip(cancel_list, g["trip_id"], "小芬") != "加入成功"
assert trip_data.add_message(cancel_list, g["trip_id"], "阿華", "那怎麼辦", "12-01 09:02") != "留言成功"
assert trip_data.set_fare(cancel_list, g["trip_id"], "小明", 300) != "車資已更新"
assert trip_data.search_trips(cancel_list, "2026-12-03", "中壢火車站", "10:00", 30, TODAY, NOW) == []
assert trip_data.upcoming_trips(cancel_list, TODAY, NOW) == []
assert trip_data.leave_trip(cancel_list, g["trip_id"], "阿華") == "退出成功"                      # 還是可以移除
assert trip_data.is_cancelled({"organizer": "舊資料"}) == False                                 # 舊資料沒有 cancelled 欄位
print("✓ 取消共乘正確")

# 13. 名字 + 四位數代碼
users = {}
assert trip_data.valid_code("1234") and not trip_data.valid_code("12a4") and not trip_data.valid_code("123")
assert trip_data.login(users, "阿華", "1234") == "新使用者"          # 第一次：記住代碼
assert users == {"阿華": "1234"}
assert trip_data.login(users, "阿華", "1234") == "登入成功"
assert trip_data.login(users, "阿華", "9999") != "登入成功"          # 別人打阿華的名字，但代碼不對
assert trip_data.login(users, "阿華", "12") != "登入成功"            # 不是 4 個數字
assert trip_data.login(users, "", "1234") != "登入成功"
assert users == {"阿華": "1234"}                                     # 錯的代碼不會蓋掉原本的
print("✓ 名字和代碼檢查正確（冒用別人名字會被擋）")

# 14. Supabase 雲端儲存：讀寫共乘團和 Demo 使用者資料
class FakeSupabaseQuery:
    def __init__(self, values):
        self.values = values
        self.name = ""

    def select(self, _columns):
        assert _columns == "data"
        return self

    def eq(self, _column, value):
        assert _column == "name"
        self.name = value
        return self

    def upsert(self, row):
        self.values[row["name"]] = row["data"]
        return self

    def execute(self):
        if self.name in self.values:
            return SimpleNamespace(data=[{"data": self.values[self.name]}])
        return SimpleNamespace(data=[])


class FakeSupabaseClient:
    def __init__(self):
        self.values = {}

    def table(self, name):
        assert name == "app_data"
        return FakeSupabaseQuery(self.values)


cloud_client = FakeSupabaseClient()
cloud_now = datetime.now(trip_data.TAIPEI_TIMEZONE)
expired_cloud_trip = {
    "trip_id": "expired-cloud",
    "date": (cloud_now - timedelta(hours=2)).strftime("%Y-%m-%d"),
    "time": (cloud_now - timedelta(hours=2)).strftime("%H:%M"),
}
active_cloud_trip = {
    "trip_id": "active-cloud",
    "date": (cloud_now + timedelta(days=1)).strftime("%Y-%m-%d"),
    "time": (cloud_now + timedelta(days=1)).strftime("%H:%M"),
}
with patch.dict("os.environ", {"SUPABASE_URL": "https://example.supabase.co", "SUPABASE_KEY": "test-key"}, clear=True):
    with patch("trip_data._get_supabase_client", return_value=cloud_client):
        assert trip_data.load_trips("unused.json") == []
        cloud_client.values["trips"] = [expired_cloud_trip, active_cloud_trip]
        assert trip_data.load_trips("unused.json") == [active_cloud_trip]
        assert cloud_client.values["trips"] == [active_cloud_trip]
        trip_data.save_trips([active_cloud_trip], "unused.json")
        trip_data.save_users({"Demo": "1234"}, "unused.json")
        assert trip_data.load_trips("unused.json") == [active_cloud_trip]
        assert trip_data.load_users("unused.json") == {"Demo": "1234"}
with patch.dict("os.environ", {"SUPABASE_URL": "https://example.supabase.co"}, clear=True):
    try:
        trip_data.load_trips("unused.json")
    except RuntimeError as error:
        assert "SUPABASE_URL 和 SUPABASE_KEY" in str(error)
    else:
        raise AssertionError("不完整的 Supabase 設定應該明確報錯")
print("✓ Supabase 雲端資料讀寫正確")

print("全部測試通過！")
