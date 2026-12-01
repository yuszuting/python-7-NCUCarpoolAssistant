
"""
中大共乘小幫手 - 統計分析單元測試

使用模擬資料驗證統計分析結果，
不修改正式的 trips.json 資料。
"""

import unittest
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from statistics_helper import (
    load_statistics_data,
    get_valid_trips,
    get_cancelled_trips,
    get_people_count,
    get_capacity,
    is_trip_full,
    has_valid_fare,
    safe_divide,
    calculate_overview,
    destination_statistics,
    start_statistics,
    time_statistics,
    date_statistics,
    calculate_fare_statistics,
    calculate_personal_statistics,
    generate_statistics
)


# ==================================================
# 1. 建立模擬測試資料
# ==================================================

def create_test_data():

    return [
        {
            "trip_id": "test001",
            "organizer": "A",
            "date": "2026-12-01",
            "time": "08:30",
            "start": "中大正門",
            "destination": "桃園高鐵站",
            "need": 3,
            "fare": 600,
            "members": ["B", "C", "D"],
            "cancelled": False,
            "messages": []
        },
        {
            "trip_id": "test002",
            "organizer": "B",
            "date": "2026-12-01",
            "time": "10:00",
            "start": "中大後門",
            "destination": "中壢火車站",
            "need": 2,
            "fare": 300,
            "members": ["A"],
            "cancelled": False,
            "messages": []
        },
        {
            "trip_id": "test003",
            "organizer": "C",
            "date": "2026-12-02",
            "time": "17:30",
            "start": "中大正門",
            "destination": "桃園高鐵站",
            "need": 2,
            "fare": 450,
            "members": ["D", "E"],
            "cancelled": False,
            "messages": []
        },
        {
            "trip_id": "test004",
            "organizer": "A",
            "date": "2026-12-02",
            "time": "07:00",
            "start": "中大正門",
            "destination": "桃園機場",
            "need": 3,
            "fare": 800,
            "members": ["B"],
            "cancelled": True,
            "messages": []
        },
        {
            "trip_id": "test005",
            "organizer": "E",
            "date": "2026-12-03",
            "time": "18:00",
            "start": "中大後門",
            "destination": "中壢火車站",
            "need": 1,
            "fare": 0,
            "members": [],
            "cancelled": False,
            "messages": []
        }
    ]


# ==================================================
# 2. 統計分析測試類別
# ==================================================

class TestStatistics(unittest.TestCase):

    def setUp(self):
        """每次測試前重新建立模擬資料。"""

        self.trips = create_test_data()

    # --------------------------------------------------
    # 測試 1：讀取 JSON 資料
    # --------------------------------------------------

    def test_load_data(self):

        with TemporaryDirectory() as directory:

            path = Path(directory) / "test_trips.json"

            with path.open("w", encoding="utf-8") as file:
                json.dump(
                    self.trips,
                    file,
                    ensure_ascii=False
                )

            result = load_statistics_data(path)

            self.assertEqual(result, self.trips)

    # --------------------------------------------------
    # 測試 2：檔案不存在
    # --------------------------------------------------

    def test_missing_file(self):

        with TemporaryDirectory() as directory:

            path = Path(directory) / "missing.json"

            self.assertEqual(
                load_statistics_data(path),
                []
            )

    # --------------------------------------------------
    # 測試 3：篩選未取消共乘團
    # --------------------------------------------------

    def test_valid_trips(self):

        result = get_valid_trips(self.trips)

        self.assertEqual(len(result), 4)

    # --------------------------------------------------
    # 測試 4：篩選已取消共乘團
    # --------------------------------------------------

    def test_cancelled_trips(self):

        result = get_cancelled_trips(self.trips)

        self.assertEqual(len(result), 1)

    # --------------------------------------------------
    # 測試 5：共乘人數
    # --------------------------------------------------

    def test_people_count(self):

        self.assertEqual(
            get_people_count(self.trips[0]), 4
        )

        self.assertEqual(
            get_people_count(self.trips[4]), 1
        )

    # --------------------------------------------------
    # 測試 6：預計總人數
    # --------------------------------------------------

    def test_capacity(self):

        self.assertEqual(
            get_capacity(self.trips[0]), 4
        )

        self.assertEqual(
            get_capacity(self.trips[1]), 3
        )

    # --------------------------------------------------
    # 測試 7：判斷是否額滿
    # --------------------------------------------------

    def test_full_status(self):

        self.assertTrue(
            is_trip_full(self.trips[0])
        )

        self.assertFalse(
            is_trip_full(self.trips[1])
        )

    # --------------------------------------------------
    # 測試 8：有效車資
    # --------------------------------------------------

    def test_valid_fare(self):

        self.assertTrue(
            has_valid_fare({"fare": 600})
        )

        self.assertFalse(
            has_valid_fare({"fare": 0})
        )

        self.assertFalse(
            has_valid_fare({"fare": -100})
        )

        self.assertFalse(
            has_valid_fare({"fare": None})
        )

        self.assertFalse(
            has_valid_fare({"fare": "600"})
        )

        self.assertFalse(
            has_valid_fare({"fare": True})
        )

    # --------------------------------------------------
    # 測試 9：避免除以零
    # --------------------------------------------------

    def test_safe_divide(self):

        self.assertEqual(
            safe_divide(10, 2), 5
        )

        self.assertIsNone(
            safe_divide(10, 0)
        )

    # --------------------------------------------------
    # 測試 10：基本統計資訊
    # --------------------------------------------------

    def test_overview(self):

        result = calculate_overview(self.trips)

        self.assertEqual(result["total_trips"], 5)
        self.assertEqual(result["valid_trips"], 4)
        self.assertEqual(result["cancelled_trips"], 1)
        self.assertEqual(result["full_trips"], 2)
        self.assertEqual(result["available_trips"], 2)
        self.assertEqual(result["total_people"], 10)

        self.assertAlmostEqual(
            result["average_people"], 2.5
        )

        self.assertAlmostEqual(
            result["full_rate"], 50.0
        )

        self.assertAlmostEqual(
            result["cancellation_rate"], 20.0
        )

        self.assertAlmostEqual(
            result["occupancy_rate"],
            10 / 12 * 100
        )

    # --------------------------------------------------
    # 測試 11：熱門目的地
    # --------------------------------------------------

    def test_destination_statistics(self):

        result = destination_statistics(self.trips)

        expected = {
            "桃園高鐵站": 2,
            "中壢火車站": 2
        }

        self.assertEqual(result, expected)

        self.assertNotIn("桃園機場", result)

    # --------------------------------------------------
    # 測試 12：熱門出發地
    # --------------------------------------------------

    def test_start_statistics(self):

        result = start_statistics(self.trips)

        expected = {
            "中大正門": 2,
            "中大後門": 2
        }

        self.assertEqual(result, expected)

    # --------------------------------------------------
    # 測試 13：出發時段分析
    # --------------------------------------------------

    def test_time_statistics(self):

        result = time_statistics(self.trips)

        self.assertEqual(
            result["06:00-09:00"], 1
        )

        self.assertEqual(
            result["09:00-12:00"], 1
        )

        self.assertEqual(
            result["15:00-18:00"], 1
        )

        self.assertEqual(
            result["18:00-21:00"], 1
        )

        self.assertEqual(
            sum(result.values()), 4
        )

    # --------------------------------------------------
    # 測試 14：日期需求分析
    # --------------------------------------------------

    def test_date_statistics(self):

        result = date_statistics(self.trips)

        expected = {
            "2026-12-01": 2,
            "2026-12-02": 1,
            "2026-12-03": 1
        }

        self.assertEqual(result, expected)

    # --------------------------------------------------
    # 測試 15：車資與節省金額
    # --------------------------------------------------

    def test_fare_statistics(self):

        result = calculate_fare_statistics(self.trips)

        self.assertEqual(
            result["fare_trip_count"], 3
        )

        self.assertEqual(
            result["total_fare"], 1350
        )

        self.assertEqual(
            result["total_people"], 9
        )

        self.assertAlmostEqual(
            result["average_fare_per_person"], 150
        )

        self.assertEqual(
            result["estimated_total_savings"], 3000
        )

        self.assertAlmostEqual(
            result["estimated_average_savings"],
            3000 / 9
        )

    # --------------------------------------------------
    # 測試 16：個人共乘紀錄
    # --------------------------------------------------

    def test_personal_statistics(self):

        result = calculate_personal_statistics(
            self.trips, "A"
        )

        self.assertEqual(result["total_trips"], 3)
        self.assertEqual(result["valid_trips"], 2)
        self.assertEqual(result["cancelled_trips"], 1)
        self.assertEqual(result["organized_trips"], 1)
        self.assertEqual(result["joined_trips"], 1)
        self.assertEqual(result["fare_trip_count"], 2)

        self.assertAlmostEqual(
            result["estimated_expense"], 300
        )

        self.assertAlmostEqual(
            result["estimated_savings"], 600
        )

    # --------------------------------------------------
    # 測試 17：空白資料
    # --------------------------------------------------

    def test_empty_data(self):

        result = generate_statistics([])

        overview = result["overview"]
        fare = result["fare"]

        self.assertEqual(
            overview["total_trips"], 0
        )

        self.assertIsNone(overview["full_rate"])
        self.assertIsNone(overview["cancellation_rate"])
        self.assertIsNone(overview["average_people"])
        self.assertIsNone(overview["occupancy_rate"])

        self.assertIsNone(
            fare["average_fare_per_person"]
        )

        self.assertEqual(
            result["destinations"], {}
        )

    # --------------------------------------------------
    # 測試 18：全部共乘團取消
    # --------------------------------------------------

    def test_all_cancelled(self):

        trips = copy.deepcopy(self.trips)

        for trip in trips:
            trip["cancelled"] = True

        result = generate_statistics(trips)

        overview = result["overview"]

        self.assertEqual(
            overview["valid_trips"], 0
        )

        self.assertEqual(
            overview["cancellation_rate"], 100.0
        )

        self.assertIsNone(
            overview["full_rate"]
        )

        self.assertEqual(
            result["fare"]["fare_trip_count"], 0
        )

    # --------------------------------------------------
    # 測試 19：不存在的使用者
    # --------------------------------------------------

    def test_unknown_user(self):

        result = calculate_personal_statistics(
            self.trips,
            "不存在的使用者"
        )

        self.assertEqual(result["total_trips"], 0)
        self.assertEqual(result["estimated_expense"], 0)
        self.assertEqual(result["estimated_savings"], 0)

    # --------------------------------------------------
    # 測試 20：確認原始資料沒有被修改
    # --------------------------------------------------

    def test_data_not_modified(self):

        original = copy.deepcopy(self.trips)

        generate_statistics(self.trips)

        calculate_personal_statistics(
            self.trips, "A"
        )

        self.assertEqual(
            self.trips,
            original
        )


# ==================================================
# 3. 執行所有測試
# ==================================================

if __name__ == "__main__":

    unittest.main(verbosity=2)
