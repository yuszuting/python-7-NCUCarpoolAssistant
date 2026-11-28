"""自然語句解析；需設定 Azure OpenAI 才會呼叫 AI。"""

import json
import os
from datetime import date, datetime
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from config import DESTINATION_ALIASES, DESTINATIONS


def ai_is_configured():
    """檢查是否已設定 Azure OpenAI 連線資訊。"""
    required_names = [
        "AZURE_OPENAI_ENDPOINT",
        "AZURE_OPENAI_API_KEY",
        "AZURE_OPENAI_DEPLOYMENT",
    ]
    for name in required_names:
        if not os.environ.get(name, "").strip():
            return False
    return True


def parse_request(text, today):
    """呼叫 Azure OpenAI，將口語需求整理成 JSON 條件。"""
    if not text.strip():
        raise ValueError("請先輸入搜尋需求。")
    if not ai_is_configured():
        raise ValueError(
            "AI 尚未設定。請在環境變數設定 Azure OpenAI 端點、金鑰和部署名稱；"
            "目前可以改用下方手動搜尋。"
        )

    endpoint = os.environ["AZURE_OPENAI_ENDPOINT"].rstrip("/")
    deployment = quote(os.environ["AZURE_OPENAI_DEPLOYMENT"], safe="")
    api_version = os.environ.get("AZURE_OPENAI_API_VERSION", "2024-10-21")
    url = (
        endpoint
        + "/openai/deployments/"
        + deployment
        + "/chat/completions?api-version="
        + quote(api_version, safe="")
    )

    system_prompt = (
        "你是共乘搜尋條件解析器。只回傳 JSON 物件，不要 Markdown。"
        "欄位為 date、destination、time、time_period、train_time。"
        "date 使用 YYYY-MM-DD；time 和 train_time 使用 HH:MM。"
        "destination 只能是「中壢火車站」或「桃園高鐵站」。"
        "time_period 只能是「早上」、「下午」、「晚上」或 null。"
        "資訊沒有在使用者句子中出現時回傳 null，不可猜測。"
        "若句子表示趕火車，將火車時間放在 train_time，time 留 null。"
        "口語地點「高鐵」、「桃園高鐵」對應桃園高鐵站；"
        "「中壢車站」對應中壢火車站。"
        "日期基準日是 "
        + today.isoformat()
        + "，時區是 Asia/Taipei。「下週五」是下一個日曆週的星期五；"
        "像 12/1 這種缺少年份的日期，選今天之後最近的該日期。"
        "如果無法判斷欄位，回傳 null。"
    )
    request_body = {
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ],
        "temperature": 0,
    }
    request = Request(
        url,
        data=json.dumps(request_body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "api-key": os.environ["AZURE_OPENAI_API_KEY"],
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=20) as response:
            response_body = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise ValueError(
            "AI 服務回應錯誤（HTTP "
            + str(error.code)
            + "）。請檢查部署名稱、API 版本和服務設定。"
        ) from error
    except (URLError, TimeoutError) as error:
        raise ValueError("連不上 AI 服務，請稍後再試或改用手動搜尋。") from error
    except json.JSONDecodeError as error:
        raise ValueError("AI 服務回傳的內容不是有效 JSON。") from error

    try:
        content = response_body["choices"][0]["message"]["content"]
        result = json.loads(content)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
        raise ValueError("AI 沒有回傳規定格式，請改用手動搜尋。") from error

    return validate_ai_result(result, today)


def validate_ai_result(result, today):
    """確認 AI 結果格式正確且地點在允許清單中。"""
    if not isinstance(result, dict):
        raise ValueError("AI 結果格式錯誤，請改用手動搜尋。")

    result_date = result.get("date")
    destination = result.get("destination")
    if not isinstance(result_date, str) or not result_date:
        raise ValueError("AI 無法判斷日期，請手動選擇日期。")
    if not isinstance(destination, str) or not destination:
        raise ValueError("AI 無法判斷目的地，請手動選擇目的地。")

    try:
        parsed_date = date.fromisoformat(result_date)
    except (TypeError, ValueError) as error:
        raise ValueError("AI 日期格式錯誤，請手動選擇日期。") from error
    if parsed_date < today:
        raise ValueError("AI 解析的日期早於今天，請手動確認。")

    destination = DESTINATION_ALIASES.get(destination, destination)
    if destination not in DESTINATIONS:
        raise ValueError("目的地不在目前清單中，請手動選擇。")

    cleaned = {
        "date": parsed_date.isoformat(),
        "destination": destination,
        "time": None,
        "time_period": result.get("time_period"),
        "train_time": None,
    }

    for field_name in ("time", "train_time"):
        field_value = result.get(field_name)
        if field_value is not None:
            if not isinstance(field_value, str):
                raise ValueError("AI 時間格式錯誤，請手動輸入時間。")
            try:
                datetime.strptime(field_value, "%H:%M")
            except ValueError as error:
                raise ValueError("AI 時間格式錯誤，請手動輸入時間。") from error
            cleaned[field_name] = field_value

    if cleaned["time_period"] not in (None, "早上", "下午", "晚上"):
        raise ValueError("AI 時段格式錯誤，請手動選擇時段。")
    if not cleaned["time"] and not cleaned["time_period"] and not cleaned["train_time"]:
        raise ValueError("AI 無法判斷希望的時間，請手動選擇時間或時段。")

    return cleaned

