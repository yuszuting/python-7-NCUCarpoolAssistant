# 中大共乘小幫手

讓中大學生選好日期、目的地和時間，就能找到一起下山的人；找團時也可以選填出發地，不填就不限制出發地。
團裡的人可以在團內留言板討論，不用交換 LINE 或電話。湊到人之後由發起人叫 Uber，網站自動算出每人要付多少。發團使用表單操作；找團頁會直接顯示目前有空位的行程，也可以用一句話搜尋。

> 這是課程 Demo 原型，請只使用假名字，留言也不要留電話等個人資料。

## 安裝與執行

在終端機進到這個資料夾，然後：

```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
```

瀏覽器會自動打開網頁（通常是 `http://localhost:8501`）。用完回到終端機按 `Control + C` 關掉。

## 檢查程式邏輯（不用開網頁）

```bash
python3 test_trip_data.py
python3 test_ai_helper.py
```

兩個都顯示「全部測試通過！」就代表規則沒問題。

## AI 一句話搜尋（選用）

找團頁可輸入「明天早上 8 點半從正門到高鐵」等句子，AI 會整理日期、目的地和時間，再由使用者確認篩選條件。AI 只協助整理輸入，實際行程仍由網站資料搜尋；AI 無法使用時，可照常手動篩選。

此功能透過 OpenRouter API 和 OpenAI Python SDK 呼叫 AI。先到 [OpenRouter 金鑰設定](https://openrouter.ai/settings/keys) 建立 API key，並在 Streamlit Secrets 設定 `OPENROUTER_API_KEY`。預設模型為 `openai/gpt-oss-20b`，也可選擇設定 `OPENROUTER_MODEL`。此模型支援 JSON Schema，OpenRouter 會在該模型可用的服務提供者間路由；若服務或額度有問題，仍可能無法完成請求。每次呼叫最多重試一次，並於 30 秒逾時，不會無限重問。模型及服務提供者的費用、額度與資料政策可能不同，使用前請查看 OpenRouter 說明。金鑰不要寫進程式或上傳到 GitHub。未設定金鑰時，網站會提示改用手動篩選。

## 部署到網頁並持續更新

使用 Streamlit Community Cloud 部署網頁，Supabase 保存共乘團和 Demo 登入代碼。沒有 Supabase 設定時，程式仍使用本機 JSON，方便本機開發和測試。

### 第一次部署

1. 在 Supabase 建立專案，打開 SQL Editor，執行專案中的 `supabase_setup.sql`，建立資料表。
2. 從 Supabase 專案設定取得 Project URL 和伺服器端 Secret／service_role key。
3. 把程式推送到 GitHub。部署需要包含 `app.py`、`trip_data.py`、`config.py`、`ai_helper.py` 和 `requirements.txt`。
4. 在 Streamlit Community Cloud 登入 GitHub，建立 App，選擇這個 Repository、`main` 分支和 `app.py`。
5. 在部署設定的 Secrets 貼上以下內容，再部署。不要把真實金鑰提交到 GitHub。

```toml
SUPABASE_URL = "你的 Supabase Project URL"
SUPABASE_KEY = "你的 Supabase Secret／service_role key"
OPENROUTER_API_KEY = "你的 OpenRouter API key"
```

`OPENROUTER_MODEL` 為選用設定；預設使用 `openai/gpt-oss-20b`。API key 請只放在 Streamlit Secrets，不要提交到 GitHub。

### 後續更新

在 VS Code 修改程式後，將變更 commit 並 push 到部署所選的 GitHub 分支。Streamlit Community Cloud 會依該分支的最新程式重新部署；Supabase 的行程資料不會因程式更新而跟著重置。

### 使用注意

- 部署後第一次使用時，Supabase 資料表是空的；本機 `trips.json` 和 `users.json` 不會自動搬上雲端。
- 共乘資料與 Demo 代碼以 JSON 格式儲存在 Supabase。這種做法適合課堂展示；多人同時修改資料時可能互相覆蓋，不適合正式營運。
- 網址可被其他人開啟；目前的名字加四位數代碼只是 Demo 登入，不是正式帳號安全機制。請只用假名字、測試資料和非個人密碼，不要輸入電話等個資。
- Supabase key 和 OpenRouter API key 只能放在 Streamlit Secrets 或本機未追蹤的 `.streamlit/secrets.toml`，不要貼在聊天、程式碼或 GitHub。
- AI 請求會送往 OpenRouter 及其模型服務提供者；不要輸入真實姓名、電話或其他敏感個資。

## 檔案說明

| 檔案 | 用途 |
| --- | --- |
| `app.py` | 網頁畫面：三個分頁、按鈕、卡片 |
| `trip_data.py` | 規則：讀寫本機 JSON 或 Supabase、檢查資料、加入、退出、搜尋、算車資 |
| `ai_helper.py` | AI 搜尋句解析、檢查欄位並呼叫 OpenRouter API |
| `config.py` | 設定：地點清單、人數上限、搜尋時間範圍 |
| `test_trip_data.py` | 測試 `trip_data.py` |
| `test_ai_helper.py` | 測試 AI 回答的檢查（用假 AI，不需要金鑰） |
| `supabase_setup.sql` | 建立 Supabase JSONB 資料表與權限 |
| `trips.json` | 共乘資料，第一次發團時自動產生（不上傳 GitHub） |
| `users.json` | 每個名字的四位數代碼，第一次登入時自動產生（不上傳 GitHub） |
| `docs/程式碼說明.md` | 每個檔案、每個函式在做什麼 |

## 想修改設定

打開 `config.py`：

- 改預設地點：改 `LOCATIONS`（使用者也能在網頁上選「其他地點」自己新增，新增過的會出現在大家的選單裡）
- 一團最多幾人（含發起人）：改 `MAX_PEOPLE`
- 搜尋預設前後幾分鐘：改 `DEFAULT_TIME_RANGE`

## Demo 流程（約 3 分鐘）

1. 左邊名字輸入「小明」、代碼輸入「1111」。到「發起共乘」，選日期、時間、出發地、目的地和缺額，按「發布」。
2. 名字改成「阿華」、代碼「2222」。到「找共乘」即可瀏覽有空位的團；若已設定 AI，也可輸入一句話整理搜尋條件，再按「我要加入」。
3. 再換兩組名字和代碼加入，這團顯示「已額滿」。也可以試試看用「阿華」配錯的代碼，會被擋下來。
4. 改回「小明」／「1111」，到「我的共乘」填入車資 600 元，顯示 4 人每人 150 元；在團內留言板留言「我 8:20 在正門等」。
5. 改成「阿華」／「2222」，到「我的共乘」看得到小明的留言，也可以回覆。
6. 用「阿華」／「2222」到「我的共乘」按「退出這團」，名額恢復、每人變成 200 元。
7. 改回「小明」／「1111」，在「取消這團」填原因、勾選確認後按「取消共乘」，這團就不會再被搜尋到。

Demo 完要重來，把 `trips.json` 和 `users.json` 刪掉即可。

## 目前的限制

- 用「名字 + 四位數代碼」代替登入；只適合 Demo，請不要用真的密碼。
- 沒有設定 Supabase 時，資料存在本機的 JSON 檔案；部署時請設定 Supabase Secrets，否則雲端資料不保證保留。
- 日期時間依照電腦的時鐘判斷。
