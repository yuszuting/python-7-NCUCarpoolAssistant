"""不連線 AI 服務，測試解析結果的輸出驗證。"""

import unittest
from datetime import date
from unittest.mock import patch

from ai_helper import parse_request, validate_ai_result


class ValidateAIResultTests(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 11, 27)

    def test_normalizes_destination_alias_and_accepts_period(self):
        result = validate_ai_result(
            {
                "date": "2026-12-01",
                "destination": "高鐵",
                "time": None,
                "time_period": "早上",
                "train_time": None,
            },
            self.today,
        )
        self.assertEqual(result["destination"], "桃園高鐵站")
        self.assertEqual(result["time_period"], "早上")

    def test_rejects_destination_outside_allowed_list(self):
        with self.assertRaisesRegex(ValueError, "目的地不在"):
            validate_ai_result(
                {
                    "date": "2026-12-01",
                    "destination": "台北車站",
                    "time": "08:00",
                },
                self.today,
            )

    def test_rejects_invalid_time_format(self):
        with self.assertRaisesRegex(ValueError, "時間格式錯誤"):
            validate_ai_result(
                {
                    "date": "2026-12-01",
                    "destination": "桃園高鐵站",
                    "time": "早上八點",
                },
                self.today,
            )

    def test_requires_time_or_time_period_or_train_time(self):
        with self.assertRaisesRegex(ValueError, "希望的時間"):
            validate_ai_result(
                {
                    "date": "2026-12-01",
                    "destination": "中壢火車站",
                },
                self.today,
            )

    def test_ai_without_credentials_explains_manual_fallback(self):
        empty_ai_settings = {
            "AZURE_OPENAI_ENDPOINT": "",
            "AZURE_OPENAI_API_KEY": "",
            "AZURE_OPENAI_DEPLOYMENT": "",
        }
        with patch.dict("os.environ", empty_ai_settings):
            with self.assertRaisesRegex(ValueError, "改用下方手動搜尋"):
                parse_request("明天早上去高鐵", self.today)


if __name__ == "__main__":
    unittest.main()
