# 中大共乘小幫手

讓中大學生選好日期、目的地和時間，就能找到一起下山的人，不用在 LINE 群組裡滑半天。
湊到人之後由發起人叫 Uber，網站自動算出每人要付多少。也可以直接打一句話，讓 AI 幫忙填表或找團。

> 這是課程 Demo 原型，請只使用假名字和假聯絡方式。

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

## AI 功能設定（選用）

沒有設定也能用，只是「請 AI 幫我填表／幫我找」會顯示提示，改用手動選擇即可。

需要 Azure OpenAI 的端點、金鑰和部署名稱。在 macOS 終端機啟動網頁前先輸入（換成你們自己的值）：

```bash
export AZURE_OPENAI_ENDPOINT="https://你的資源名稱.openai.azure.com"
export AZURE_OPENAI_API_KEY="你的金鑰"
export AZURE_OPENAI_DEPLOYMENT="你的部署名稱"
python3 -m streamlit run app.py
```

金鑰不要寫進程式、README 或上傳到 GitHub。關掉終端機後要重新輸入。

## 檔案說明

| 檔案 | 用途 |
| --- | --- |
| `app.py` | 網頁畫面：三個分頁、按鈕、卡片 |
| `trip_data.py` | 規則：讀寫檔案、檢查資料、加入、退出、搜尋、算車資 |
| `ai_helper.py` | 呼叫 AI，把一句話整理成表單欄位，並檢查 AI 的回答 |
| `config.py` | 設定：地點清單、人數上限、搜尋時間範圍 |
| `test_trip_data.py` | 測試 `trip_data.py` |
| `test_ai_helper.py` | 測試 AI 回答的檢查（用假 AI，不需要金鑰） |
| `trips.json` | 共乘資料，第一次發團時自動產生（不上傳 GitHub） |
| `docs/程式碼說明.md` | 每個檔案、每個函式在做什麼 |

## 想修改設定

打開 `config.py`：

- 新增或刪除地點：改 `LOCATIONS`
- 一團最多幾人（含發起人）：改 `MAX_PEOPLE`
- 搜尋預設前後幾分鐘：改 `DEFAULT_TIME_RANGE`

## Demo 流程（約 3 分鐘）

1. 左邊名字輸入「小明」。到「發起共乘」，在「一句話發團」輸入「12/1 早上8:30 正門到高鐵 缺3」，按「請 AI 幫我填表」（沒設定 AI 就手動選），填聯絡方式後按「發布」。
2. 名字改成「阿華」。到「找共乘」，選 12/1、桃園高鐵站、08:40，看到小明的團，按「我要加入」。
3. 再換兩個名字加入，這團顯示「已額滿」。
4. 名字改回「小明」，到「我的共乘」填入車資 600 元，顯示 4 人每人 150 元。
5. 名字改成「阿華」，到「我的共乘」按「退出這團」，名額恢復、每人變成 200 元。

Demo 完要重來，把 `trips.json` 刪掉或內容改成 `[]` 即可。

## 目前的限制

- 用輸入名字代表不同使用者，沒有真正的登入。
- 資料存在本機的 `trips.json`，只適合一台電腦 Demo。
- 日期時間依照電腦的時鐘判斷。
