# 快速開始指南

## 🚀 5分鐘快速設置

### 步驟1: 安裝Python依賴
```bash
pip install -r requirements.txt
```

### 步驟2: 設置Google Cloud憑證
1. 前往 [Google Cloud Console](https://console.cloud.google.com/)
2. 創建項目並啟用 Text-to-Speech API
3. 創建服務帳戶，下載JSON密鑰文件
4. 設置環境變量：
   ```bash
   export GOOGLE_APPLICATION_CREDENTIALS="/path/to/your/key.json"
   ```

### 步驟3: 啟動服務器
```bash
./start_server.sh
```
或
```bash
python server.py
```

### 步驟4: 安裝Chrome擴展
1. 打開 `chrome://extensions/`
2. 開啟「開發者模式」
3. 點擊「載入未封裝項目」
4. 選擇此項目目錄

### 步驟5: 測試功能
1. 前往任何YouTube視頻頁面
2. 點擊擴展圖標
3. 選擇語言並點擊「開始配音」
4. 播放視頻享受配音！

**提示**: 首次生成音頻後，系統會將音頻緩存在本地。下次觀看相同視頻時，將直接使用緩存，無需重新生成，響應更快！

## 🔧 故障排除

### 服務器無法啟動
- 檢查Python版本 (需要3.8+)
- 確保所有依賴已安裝
- 檢查端口5000是否被占用

### TTS服務失敗
- 確認Google Cloud憑證正確
- 檢查API配額和計費設置
- 確保網絡連接正常

### 擴展無法工作
- 檢查服務器是否運行
- 確認在YouTube視頻頁面使用
- 查看瀏覽器控制台錯誤信息

## 📞 需要幫助？

查看完整的 [README.md](README.md) 獲取詳細說明。
