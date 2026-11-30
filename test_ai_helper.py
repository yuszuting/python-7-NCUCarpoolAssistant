# test_ai_helper.py
# 檢查「AI 回答之後，程式有沒有好好把關」。不會真的連到 AI，也不用金鑰。
# 做法：用一個假的 call_ai 代替真的，假裝 AI 回了某些內容。
# 執行方式：python3 test_ai_helper.py

from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx

import ai_helper

DATES = ["2026-11-29", "2026-11-30", "2026-12-01"]
TODAY = "2026-11-29（日）"
PLACES = ["中大正門", "中大後門", "中壢火車站", "桃園高鐵站", "中壢後站"]   # 包含使用者新增的地點


def fake_good_answer(system_prompt, user_text):
    """假裝 AI 回了一個完全正確的答案。"""
    assert "JSON" in system_prompt and user_text != ""
    return {"date": "2026-12-01", "time": "08:35", "start": "中大正門",
            "destination": "桃園高鐵站", "need": 2}


def fake_bad_answer(system_prompt, user_text):
    """假裝 AI 回了亂七八糟的答案。"""
    assert system_prompt != "" and user_text != ""
    return {"date": "2027-05-05", "time": "早上", "start": "火星",
            "destination": None, "need": 9}


def fake_error(system_prompt, user_text):
    """假裝連不上 AI。"""
    assert system_prompt != "" and user_text != ""
    return {"error": "連不上 AI"}


# 0. OpenRouter 呼叫會使用金鑰、JSON Schema，而且測試不會真的連線
with patch.dict("os.environ", {}, clear=True):
    assert not ai_helper.ai_is_ready()
    assert "error" in ai_helper.call_ai("只回傳 JSON", "明天到高鐵")
mock_response = SimpleNamespace(
    choices=[SimpleNamespace(message=SimpleNamespace(content='{"date":"2026-12-01"}'))]
)
mock_client = Mock()
mock_client.chat.completions.create.return_value = mock_response
with patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}, clear=True):
    with patch("ai_helper.OpenAI", return_value=mock_client) as create_client:
        result = ai_helper.call_ai("只回傳 JSON", "明天到高鐵")
        assert result == {"date": "2026-12-01"}
        create_client.assert_called_once_with(
            api_key="test-key",
            base_url="https://openrouter.ai/api/v1",
            max_retries=1,
            timeout=30.0,
        )
        request = mock_client.chat.completions.create.call_args.kwargs
        assert request["model"] == "openai/gpt-oss-20b"
        assert request["messages"] == [
            {"role": "system", "content": "只回傳 JSON"},
            {"role": "user", "content": "明天到高鐵"},
        ]
        assert request["response_format"]["type"] == "json_schema"
        assert request["response_format"]["json_schema"]["strict"]
        assert request["response_format"]["json_schema"]["schema"]["required"] == [
            "date", "time", "start", "destination", "need"
        ]
        assert request["response_format"]["json_schema"]["schema"]["additionalProperties"] is False
with patch("ai_helper.st.secrets", {
    "OPENROUTER_API_KEY": "cloud-key",
    "OPENROUTER_MODEL": "provider/test-model",
}):
    with patch.dict("os.environ", {}, clear=True):
        assert ai_helper.ai_is_ready()
        with patch("ai_helper.OpenAI", return_value=mock_client) as create_client:
            ai_helper.call_ai("只回傳 JSON", "明天到高鐵")
            request = mock_client.chat.completions.create.call_args.kwargs
            assert request["model"] == "provider/test-model"
with patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}, clear=True):
    with patch(
        "ai_helper.OpenAI",
        side_effect=ai_helper.APIStatusError(
            "service unavailable",
            response=httpx.Response(
                503,
                request=httpx.Request(
                    "POST", "https://openrouter.ai/api/v1/chat/completions"
                ),
            ),
            body={"error": "service unavailable"},
        ),
    ):
        result = ai_helper.call_ai("只回傳 JSON", "明天到高鐵")
        assert "HTTP 503" in result["error"]
with patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}, clear=True):
    with patch("ai_helper.OpenAI", side_effect=RuntimeError("offline")):
        result = ai_helper.call_ai("只回傳 JSON", "明天到高鐵")
        assert "OpenRouter API 呼叫失敗" in result["error"]
print("✓ OpenRouter SDK 呼叫設定正確（使用假連線）")

# 1. 時間檢查：對齊到 10 分鐘，格式不對就回傳 ""
assert ai_helper.clean_time("08:35") == "08:30"
assert ai_helper.clean_time("8:05") == "08:00"
assert ai_helper.clean_time("25:00") == ""
assert ai_helper.clean_time(None) == ""
print("✓ 時間檢查正確")

# 2. AI 回答正確 → 每個欄位都填好
ai_helper.call_ai = fake_good_answer
result = ai_helper.parse_trip_sentence("12/1 8:35 正門到高鐵 缺2", TODAY, DATES, PLACES)
assert result["date"] == "2026-12-01" and result["time"] == "08:30"
assert result["start"] == "中大正門" and result["destination"] == "桃園高鐵站" and result["need"] == 2
assert result["missing"] == []
print("✓ AI 回答正確時，表單會被填好")

# 2-1. 使用者新增過的地點，AI 也認得
def fake_custom_place(system_prompt, user_text):
    assert "中壢後站" in system_prompt          # 新地點有告訴 AI
    assert "後站回學校" in user_text
    return {"date": "2026-12-01", "time": "18:00", "start": "中壢後站", "destination": "中大正門", "need": 1}
ai_helper.call_ai = fake_custom_place
result = ai_helper.parse_trip_sentence("12/1 晚上6點 後站回學校 缺1", TODAY, DATES, PLACES)
assert result["start"] == "中壢後站" and result["missing"] == []
print("✓ 使用者新增的地點 AI 也認得")

# 3. AI 回答亂寫 → 不採用，全部列在 missing，讓使用者自己選
ai_helper.call_ai = fake_bad_answer
result = ai_helper.parse_trip_sentence("隨便打", TODAY, DATES, PLACES)
assert result["missing"] == ["日期", "時間", "出發地", "目的地", "還缺幾人"]
assert "start" not in result
print("✓ AI 回答不合理時，程式不會採用")

# 4. 搜尋也一樣把關
result = ai_helper.parse_search_sentence("隨便打", TODAY, DATES, PLACES)
assert result["missing"] == ["日期", "目的地", "時間"]
print("✓ 搜尋條件也會檢查")

# 5. 連不上 AI → 回傳錯誤訊息，網站不會當掉
ai_helper.call_ai = fake_error
assert "error" in ai_helper.parse_trip_sentence("12/1 正門到高鐵", TODAY, DATES, PLACES)
assert "error" in ai_helper.parse_trip_sentence("", TODAY, DATES, PLACES)
print("✓ AI 出錯時會顯示錯誤訊息")

print("全部測試通過！")
