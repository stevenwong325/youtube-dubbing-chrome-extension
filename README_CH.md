# YouTube配音Chrome擴展

中文 | [English Documentation](README.md)

這是一個Chrome擴展，可以為YouTube視頻提供多語言配音功能。使用youtube-transcript-api提取視頻字幕，並使用Google Cloud Text-to-Speech API生成目標語言的音頻。

## 功能特點

- 🎬 自動提取YouTube視頻字幕
- 🌍 支持多種語言配音（中文、英文、日文、韓文等）
- 🔄 自動翻譯功能：當視頻沒有目標語言字幕時，自動提取並翻譯字幕
- 🔊 使用Google Cloud TTS高質量語音合成
- ⏯️ 與視頻播放同步的音頻播放
- 📝 實時字幕替換：自動替換YouTube原始字幕為翻譯後的文本
- 🚀 串流處理：逐段生成音頻並實時返回，無需等待全部完成
- 📊 實時進度顯示：顯示配音處理進度和時間戳
- 🎛️ 簡單易用的用戶界面
- 💾 本地音頻緩存：生成的音頻會緩存在本地，無需重複生成相同音頻

## 安裝說明

### 1. 準備工作

#### 安裝Python依賴
```bash
pip install -r requirements.txt
```

#### 設置Google Cloud憑證
1. 前往 [Google Cloud Console](https://console.cloud.google.com/)
2. 創建新項目或選擇現有項目
3. 啟用 Text-to-Speech API
4. 創建服務帳戶並下載JSON密鑰文件
5. 將密鑰文件路徑設置到環境變量：
   
   方法一：使用環境變量
   ```bash
   export GOOGLE_APPLICATION_CREDENTIALS="/path/to/your/service-account-key.json"
   ```
   
   方法二：創建 `.env` 文件（推薦）
   
   在項目根目錄創建 `.env` 文件，內容如下：
   ```bash
   GOOGLE_APPLICATION_CREDENTIALS="/path/to/your/service-account-key.json"
   ```

### 2. 啟動後端服務器

```bash
python server.py
```

服務器將在 `http://localhost:5000` 運行。

### 3. 安裝Chrome擴展

1. 打開Chrome瀏覽器
2. 前往 `chrome://extensions/`
3. 開啟「開發者模式」
4. 點擊「載入未封裝項目」
5. 選擇此項目目錄
6. 擴展將被安裝並顯示在擴展列表中

## 使用方法

1. 前往任何YouTube視頻頁面
2. 點擊瀏覽器工具欄中的擴展圖標
3. 選擇目標語言
4. 點擊「開始配音」
5. 系統會自動：
   - 提取視頻字幕（如果沒有目標語言字幕，會自動翻譯）
   - 串流生成配音音頻（片段會陸續可用，無需等待全部完成）
   - 顯示處理進度（時間戳進度）
6. 播放視頻，配音將自動同步播放
7. 原始字幕會自動替換為翻譯後的文本

## 支持的語言

- 中文 (簡體) - zh-CN
- 中文 (繁體) - zh-TW
- 中文 (粵語) - yue
- English - en
- 日本語 - ja
- 한국어 - ko
- Español - es
- Français - fr
- Deutsch - de

## 項目結構

```
dubbing-chrome-extension/
├── manifest.json          # Chrome擴展配置文件
├── popup.html             # 彈出窗口HTML
├── popup.js               # 彈出窗口JavaScript
├── content.js             # 內容腳本
├── background.js          # 後台腳本
├── styles.css             # 樣式文件
├── server.py              # Python後端服務器
├── requirements.txt       # Python依賴
├── env_example.txt        # 環境變量示例
└── README.md              # 說明文檔
```

## 技術架構

### 前端 (Chrome擴展)
- **manifest.json**: 定義擴展權限和配置
- **popup.html/js**: 用戶界面和語言選擇
- **content.js**: 在YouTube頁面中運行
  - 串流讀取：使用ReadableStream讀取NDJSON格式的串流數據
  - 音頻隊列：智能音頻隊列管理，確保連續播放
  - 動態同步：檢測手動跳轉並自動調整音頻播放
  - 字幕替換：使用MutationObserver實時替換YouTube原始字幕
  - 處理視頻播放和音頻同步
- **background.js**: 後台服務，管理擴展狀態

### 後端 (Python服務器)
- **Flask**: Web框架
- **youtube-transcript-api**: 提取YouTube字幕
- **googletrans**: 自動翻譯字幕（當原視頻沒有目標語言字幕時）
- **Google Cloud TTS**: 文本轉語音服務
- **CORS**: 處理跨域請求
- **本地緩存**: 音頻文件本地持久化存儲，提升響應速度並減少API調用
- **串流API**: `/process-video-stream` 端點支持NDJSON格式串流響應，實現實時逐段生成和返回

## 故障排除

### 常見問題

1. **無法提取字幕**
   - 確保視頻有字幕可用
   - 檢查網絡連接
   - 某些視頻可能沒有公開字幕

2. **TTS服務失敗**
   - 檢查Google Cloud憑證設置
   - 確保Text-to-Speech API已啟用
   - 檢查服務帳戶權限

3. **音頻不同步**
   - 刷新頁面重新開始
   - 檢查視頻播放狀態
   - 確保後端服務器正在運行

### 調試模式

啟動服務器時添加debug參數：
```bash
python server.py --debug
```

## 開發說明

### 添加新語言支持

1. 在 `server.py` 的 `LANGUAGE_MAP` 中添加語言映射
2. 在 `popup.html` 的語言選項中添加新語言
3. 確保Google Cloud TTS支持該語言

### 自定義語音參數

修改 `server.py` 中的 `text_to_speech` 函數：
- 更改語音名稱 (Wavenet-A, Wavenet-B等)
- 調整語音性別
- 修改音頻編碼格式

## 許可證

MIT License

## 貢獻

歡迎提交Issue和Pull Request！

## 注意事項

- 此擴展僅供學習和研究使用
- 請遵守YouTube的使用條款
- Google Cloud TTS服務可能產生費用
- 某些視頻可能因版權限制無法處理
