"""使用暫存 JSON 假資料測試行程規則。"""

import os
import tempfile
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from trip_data import (
    accept_trip,
    calculate_fare_per_member,
    calculate_departure_time,
    cancel_trip,
    cancel_acceptance,
    create_trip,
    delete_user_data,
    get_remaining_seats,
    join_trip,
    leave_trip,
    load_trips,
    save_trips,
    search_trips,
    verify_user_identity,
)

TAIPEI = ZoneInfo("Asia/Taipei")


class TripDataTests(unittest.TestCase):
    def setUp(self):
        temporary_file = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        self.file_path = temporary_file.name
        temporary_file.close()
        save_trips([], self.file_path)
        self.now = datetime(2026, 11, 27, 10, 0, tzinfo=TAIPEI)

    def tearDown(self):
        if os.path.exists(self.file_path):
            os.remove(self.file_path)

    def make_trip(self, capacity=2, fare=100):
        trip_data = {
            "driver_name": "測試司機",
            "driver_code": "1234",
            "driver_line_id": "demo_driver",
            "date": "2026-12-01",
            "time": "08:30",
            "start_place": "中大正門",
            "destination": "桃園高鐵站",
            "capacity": capacity,
            "total_fare": fare,
        }
        trips = create_trip([], trip_data, now=self.now)
        save_trips(trips, self.file_path)
        return trips[0]

    def test_create_trip_starts_empty(self):
        trip = self.make_trip()
        self.assertEqual(trip["members"], [])
        self.assertEqual(trip["status"], "open")
        self.assertEqual(get_remaining_seats(trip), 2)

    def test_join_prevents_duplicate_and_full_capacity(self):
        trip = self.make_trip(capacity=1)
        _, message = join_trip(
            trip["trip_id"], "測試乘客", "5678", self.file_path, self.now
        )
        self.assertEqual(message, "加入成功。")

        _, duplicate_message = join_trip(
            trip["trip_id"], "測試乘客", "5678", self.file_path, self.now
        )
        self.assertIn("已經加入", duplicate_message)

        _, full_message = join_trip(
            trip["trip_id"], "第二位乘客", "9876", self.file_path, self.now
        )
        self.assertIn("額滿", full_message)
        saved_trip = load_trips(self.file_path)[0]
        self.assertEqual(get_remaining_seats(saved_trip), 0)

    def test_driver_cannot_join_own_trip(self):
        trip = self.make_trip()
        _, message = join_trip(
            trip["trip_id"], "測試司機", "1234", self.file_path, self.now
        )
        self.assertIn("司機不能", message)

    def test_leave_checks_code_and_releases_seat(self):
        trip = self.make_trip(capacity=1)
        join_trip(trip["trip_id"], "測試乘客", "5678", self.file_path, self.now)

        _, wrong_code_message = leave_trip(
            trip["trip_id"], "測試乘客", "0000", self.file_path
        )
        self.assertIn("不正確", wrong_code_message)

        _, message = leave_trip(
            trip["trip_id"], "測試乘客", "5678", self.file_path
        )
        self.assertIn("已退出", message)
        self.assertEqual(get_remaining_seats(load_trips(self.file_path)[0]), 1)

    def test_cancel_requires_reason_if_members_have_joined(self):
        trip = self.make_trip()
        join_trip(trip["trip_id"], "測試乘客", "5678", self.file_path, self.now)
        _, message = cancel_trip(
            trip["trip_id"], "1234", "", self.file_path, self.now
        )
        self.assertIn("請填寫取消原因", message)

        _, message = cancel_trip(
            trip["trip_id"], "1234", "行程異動", self.file_path, self.now
        )
        self.assertEqual(message, "行程已取消。")
        self.assertEqual(load_trips(self.file_path)[0]["status"], "cancelled")

    def test_search_filters_destination_time_and_capacity(self):
        trip = self.make_trip(capacity=2)
        results = search_trips(
            load_trips(self.file_path),
            {
                "date": "2026-12-01",
                "destination": "桃園高鐵站",
                "time": "08:40",
                "time_tolerance": 30,
            },
            now=self.now,
        )
        self.assertEqual([item["trip_id"] for item in results], [trip["trip_id"]])

        no_match = search_trips(
            load_trips(self.file_path),
            {
                "date": "2026-12-01",
                "destination": "中壢火車站",
                "time_period": "早上",
            },
            now=self.now,
        )
        self.assertEqual(no_match, [])

    def test_fare_remainder_is_reported(self):
        trip = self.make_trip(capacity=3, fare=100)
        trip["members"] = [
            {"name": "甲", "code_hash": "x"},
            {"name": "乙", "code_hash": "x"},
            {"name": "丙", "code_hash": "x"},
        ]
        self.assertEqual(calculate_fare_per_member(trip), (33, 1))

    def test_calculates_latest_departure_from_fixed_route_and_buffer(self):
        self.assertEqual(calculate_departure_time("09:30", 40, 30), "08:20")
        with self.assertRaisesRegex(ValueError, "前一天"):
            calculate_departure_time("00:30", 40, 30)

    def test_identity_requires_correct_name_and_code(self):
        trip = self.make_trip()
        join_trip(trip["trip_id"], "測試乘客", "5678", self.file_path, self.now)
        trips = load_trips(self.file_path)

        self.assertTrue(verify_user_identity(trips, "測試乘客", "5678"))
        self.assertFalse(verify_user_identity(trips, "測試乘客", "0000"))
        self.assertFalse(verify_user_identity(trips, "其他人", "5678"))

    def test_student_request_can_be_accepted_by_driver(self):
        trip_data = {
            "trip_type": "student_request",
            "initiator_name": "測試學生",
            "initiator_code": "1111",
            "date": "2026-12-01",
            "time": "08:30",
            "start_place": "中大正門",
            "destination": "桃園高鐵站",
            "capacity": 3,
            "total_fare": 100,
        }
        trips = create_trip([], trip_data, now=self.now)
        save_trips(trips, self.file_path)

        _, message = accept_trip(
            trips[0]["trip_id"],
            "測試司機",
            "1234",
            "fake_driver_line",
            self.file_path,
            self.now,
        )
        self.assertEqual(message, "司機接單成功。")

        saved_trip = load_trips(self.file_path)[0]
        self.assertEqual(saved_trip["driver_name"], "測試司機")
        self.assertEqual(saved_trip["driver_line_id"], "fake_driver_line")

    def test_driver_can_cancel_acceptance_without_removing_student_request(self):
        trip_data = {
            "trip_type": "student_request",
            "initiator_name": "測試學生",
            "initiator_code": "1111",
            "date": "2026-12-01",
            "time": "08:30",
            "start_place": "中大正門",
            "destination": "桃園高鐵站",
            "capacity": 3,
            "total_fare": 100,
        }
        trips = create_trip([], trip_data, now=self.now)
        save_trips(trips, self.file_path)
        trip_id = trips[0]["trip_id"]
        accept_trip(
            trip_id, "測試司機", "1234", "fake_driver_line",
            self.file_path, self.now,
        )
        join_trip(trip_id, "測試乘客", "5678", self.file_path, self.now)

        _, wrong_code_message = cancel_acceptance(
            trip_id, "測試司機", "1111", "行程變更",
            self.file_path, self.now,
        )
        self.assertIn("司機操作代碼不正確", wrong_code_message)

        _, missing_reason_message = cancel_acceptance(
            trip_id, "測試司機", "1234", "", self.file_path, self.now
        )
        self.assertIn("請填寫取消原因", missing_reason_message)
        self.assertEqual(
            load_trips(self.file_path)[0]["trip_type"], "accepted_request"
        )

        _, message = cancel_acceptance(
            trip_id,
            "測試司機",
            "1234",
            "乘客安排變更",
            self.file_path,
            self.now,
        )

        self.assertEqual(message, "已取消接單，學生共乘需求仍保留。")
        saved_trip = load_trips(self.file_path)[0]
        self.assertEqual(saved_trip["trip_type"], "student_request")
        self.assertEqual(saved_trip["status"], "open")
        self.assertEqual(saved_trip["driver_name"], "")
        self.assertEqual(saved_trip["driver_line_id"], "")
        self.assertEqual(saved_trip["members"][0]["name"], "測試乘客")

    def test_student_initiator_code_is_required_to_cancel_the_group(self):
        trip_data = {
            "trip_type": "student_request",
            "initiator_name": "測試學生",
            "initiator_code": "1111",
            "date": "2026-12-01",
            "time": "08:30",
            "start_place": "中大正門",
            "destination": "桃園高鐵站",
            "capacity": 3,
            "total_fare": 100,
        }
        trips = create_trip([], trip_data, now=self.now)
        save_trips(trips, self.file_path)
        trip_id = trips[0]["trip_id"]
        accept_trip(
            trip_id, "測試司機", "1234", "fake_driver_line",
            self.file_path, self.now,
        )

        _, wrong_code_message = cancel_trip(
            trip_id, "1234", "", self.file_path, self.now
        )
        self.assertIn("操作代碼不正確", wrong_code_message)
        self.assertEqual(load_trips(self.file_path)[0]["status"], "open")

        _, message = cancel_trip(
            trip_id, "1111", "", self.file_path, self.now
        )
        self.assertEqual(message, "行程已取消。")
        self.assertEqual(load_trips(self.file_path)[0]["status"], "cancelled")

    def test_deleting_assigned_driver_data_keeps_student_request(self):
        trip_data = {
            "trip_type": "student_request",
            "initiator_name": "測試學生",
            "initiator_code": "1111",
            "date": "2026-12-01",
            "time": "08:30",
            "start_place": "中大正門",
            "destination": "桃園高鐵站",
            "capacity": 3,
            "total_fare": 100,
        }
        trips = create_trip([], trip_data, now=self.now)
        save_trips(trips, self.file_path)
        trip_id = trips[0]["trip_id"]
        accept_trip(
            trip_id, "測試司機", "1234", "fake_driver_line",
            self.file_path, self.now,
        )

        _, message = delete_user_data("測試司機", "1234", self.file_path)

        self.assertIn("刪除完成", message)
        saved_trip = load_trips(self.file_path)[0]
        self.assertEqual(saved_trip["trip_id"], trip_id)
        self.assertEqual(saved_trip["trip_type"], "student_request")
        self.assertEqual(saved_trip["driver_name"], "")


if __name__ == "__main__":
    unittest.main()
