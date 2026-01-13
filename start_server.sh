#!/bin/bash

# YouTube配音服務器啟動腳本

echo "🎬 YouTube配音服務器啟動腳本"
echo "================================"

# 檢查Python是否安裝
if ! command -v python3 &> /dev/null; then
    echo "❌ 錯誤: 未找到Python3，請先安裝Python"
    exit 1
fi

# 檢查pip是否安裝
if ! command -v pip3 &> /dev/null; then
    echo "❌ 錯誤: 未找到pip3，請先安裝pip"
    exit 1
fi

# 安裝Python依賴
echo "📦 安裝Python依賴..."
pip3 install -r requirements.txt

# 檢查Google Cloud憑證
if [ -z "$GOOGLE_APPLICATION_CREDENTIALS" ]; then
    echo "⚠️  警告: 未設置GOOGLE_APPLICATION_CREDENTIALS環境變量"
    echo "請設置Google Cloud服務帳戶密鑰文件路徑："
    echo "export GOOGLE_APPLICATION_CREDENTIALS=\"/path/to/your/service-account-key.json\""
    echo ""
    echo "或者創建.env文件並設置憑證路徑"
fi

# 啟動服務器
echo "🚀 啟動服務器..."
echo "服務器將在 http://localhost:5000 運行"
echo "按 Ctrl+C 停止服務器"
echo ""

python3 server.py
