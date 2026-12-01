# ai_helper.py
# 呼叫 AI 的程式都放在這裡。AI 只做一件事：把使用者打的「一句話」整理成欄位。
# 例：「12/1 早上8:30 正門到高鐵 缺2」→ 日期、時間、出發地、目的地、人數
#
# 使用 OpenRouter API，金鑰從 Streamlit Secrets 或本機環境變數讀取，不寫在程式裡。
# 沒有設定金鑰時，網站照樣可以手動填表，只是 AI 按鈕會顯示提示。

import json
import os
from openai import APIStatusError, OpenAI
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from config import MAX_PEOPLE
from trip_data import minutes_to_time, time_to_minutes


def _get_setting(name, default=""):
    """優先從 Streamlit Secrets 讀取設定，找不到時改讀環境變數。"""
    try:
        value = st.secrets.get(name, "")
    except StreamlitSecretNotFoundError:
        value = ""
    if not value:
        value = os.environ.get(name, default)
    return str(value).strip()


def ai_is_ready():
    """檢查 OpenRouter API key 是否已設定。"""
    return _get_setting("OPENROUTER_API_KEY") != ""


def call_ai(system_prompt, user_text):
    """
    把「規則」(system_prompt) 和「使用者的一句話」(user_text) 送給 AI，
    回傳 AI 整理好的 dict。出錯時回傳 {"error": "錯誤說明"}。
    """
    api_key = _get_setting("OPENROUTER_API_KEY")
    if not api_key:
        return {"error": "AI 還沒設定 OpenRouter API 金鑰，請先用下面的表單手動填寫。"}

    schema = {
        "type": "object",
        "properties": {
            "date": {"anyOf": [{"type": "string"}, {"type": "null"}]},
            "time": {"anyOf": [{"type": "string"}, {"type": "null"}]},
            "start": {"anyOf": [{"type": "string"}, {"type": "null"}]},
            "destination": {"anyOf": [{"type": "string"}, {"type": "null"}]},
            "need": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
        },
        "required": ["date", "time", "start", "destination", "need"],
        "additionalProperties": False,
    }

    try:
        client = OpenAI(
            api_key=api_key,
            base_url="https://openrouter.ai/api/v1",
            max_retries=1,
            timeout=30.0,
        )
        response = client.chat.completions.create(
            model=_get_setting("OPENROUTER_MODEL", "openai/gpt-oss-20b"),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "carpool_conditions",
                    "strict": True,
                    "schema": schema,
                },
            },
        )
    except APIStatusError as error:
        return {
            "error": "OpenRouter API 回傳 HTTP " + str(error.status_code) + "：" + str(error)
        }
    except Exception as error:
        return {
            "error": "OpenRouter API 呼叫失敗（" + type(error).__name__ + "）：" + str(error)
        }

    if not response.choices:
        return {"error": "OpenRouter 沒有回答，請再試一次，或直接用下方的篩選條件。"}
    text = response.choices[0].message.content
    if text is None or text.strip() == "":
        return {"error": "OpenRouter 沒有回答，請再試一次，或直接用下方的篩選條件。"}
    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        return {"error": "AI 的回答看不懂，請再試一次，或直接用下方的篩選條件。"}
    if not isinstance(result, dict):
        return {"error": "OpenRouter 回傳的格式不是 JSON 物件，請再試一次或手動填寫。"}
    return result


def clean_time(value):
    """把 AI 給的時間檢查一下：合格就回傳 "08:30"（對齊到 10 分鐘），不合格回傳 ""。"""
    text = str(value)
    parts = text.split(":")
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        return ""
    if int(parts[0]) > 23 or int(parts[1]) > 59:
        return ""
    minutes = time_to_minutes(text)
    minutes = minutes // 10 * 10        # 例：08:35 → 08:30，對齊選單
    return minutes_to_time(minutes)


def parse_trip_sentence(text, today_label, date_options, locations):
    """
    「一句話發團」：把一句話整理成發團表單的欄位。
    locations 是目前選單裡所有的地點（預設地點 + 大家新增過的），AI 只能從裡面選。
    回傳 dict：能看懂的欄位放進去，看不懂的名稱放在 "missing" 這個 list 裡。
    出錯時回傳 {"error": "..."}。
    """
    if text.strip() == "":
        return {"error": "請先輸入一句話。"}

    system_prompt = (
        "你是中大共乘網站的表單助手。只回傳一個 JSON 物件，不要其他文字。\n"
        "欄位：date（YYYY-MM-DD）、time（HH:MM，24 小時制）、start、destination、need（還缺幾人，整數）。\n"
        "start 和 destination 只能是這些地點之一：" + "、".join(locations) + "。\n"
        "口語對應：正門＝中大正門、後門＝中大後門、中壢車站＝中壢火車站、高鐵＝桃園高鐵站。\n"
        "今天是 " + today_label + "，時區是台灣。像 12/1 這種沒寫年份的日期，選今天之後最近的那天。\n"
        "句子裡沒提到、或看不懂的欄位，一律填 null，不要猜。"
    )
    result = call_ai(system_prompt, text)
    if "error" in result:
        return result

    # AI 的回答不一定正確，每個欄位都要再檢查一次（人機協作：AI 給建議，程式和使用者把關）
    cleaned = {"missing": []}

    date = str(result.get("date"))
    if date in date_options:
        cleaned["date"] = date
    else:
        cleaned["missing"].append("日期")

    time = clean_time(result.get("time"))
    if time != "":
        cleaned["time"] = time
    else:
        cleaned["missing"].append("時間")

    start = str(result.get("start"))
    if start in locations:
        cleaned["start"] = start
    else:
        cleaned["missing"].append("出發地")

    destination = str(result.get("destination"))
    if destination in locations:
        cleaned["destination"] = destination
    else:
        cleaned["missing"].append("目的地")

    need = str(result.get("need"))
    if need.isdigit() and 1 <= int(need) <= MAX_PEOPLE - 1:
        cleaned["need"] = int(need)
    else:
        cleaned["missing"].append("還缺幾人")

    return cleaned


def parse_search_sentence(text, today_label, date_options, locations):
    """
    「一句話找團」：把一句話整理成搜尋條件（日期、目的地、時間）。
    回傳格式和 parse_trip_sentence 一樣。
    """
    if text.strip() == "":
        return {"error": "請先輸入一句話。"}

    system_prompt = (
        "你是中大共乘網站的搜尋助手。只回傳一個 JSON 物件，不要其他文字。\n"
        "欄位：date（YYYY-MM-DD）、start（出發地）、destination（目的地）、time（HH:MM，24 小時制，想出發的時間）。\n"
        "start 和 destination 只能是這些地點之一：" + "、".join(locations) + "。\n"
        "口語對應：正門＝中大正門、後門＝中大後門、中壢車站＝中壢火車站、高鐵＝桃園高鐵站。\n"
        "如果使用者只說要趕幾點的車（例如「趕 9:30 的高鐵」），time 就填那班車的時間，使用者會自己調整。\n"
        "今天是 " + today_label + "，時區是台灣。像 12/1 這種沒寫年份的日期，選今天之後最近的那天。\n"
        "句子裡沒提到、或看不懂的欄位，一律填 null，不要猜。"
    )
    result = call_ai(system_prompt, text)
    if "error" in result:
        return result

    cleaned = {"missing": []}

    date = str(result.get("date"))
    if date in date_options:
        cleaned["date"] = date
    else:
        cleaned["missing"].append("日期")

    destination = str(result.get("destination"))
    if destination in locations:
        cleaned["destination"] = destination
    else:
        cleaned["missing"].append("目的地")

    time = clean_time(result.get("time"))
    if time != "":
        cleaned["time"] = time
    else:
        cleaned["missing"].append("時間")

    # 出發地是選填：認得出來才放進去，沒提到就不限
    start = str(result.get("start"))
    if start in locations:
        cleaned["start"] = start

    return cleaned
