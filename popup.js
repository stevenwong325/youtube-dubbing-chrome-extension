// popup.js - 彈出窗口的JavaScript邏輯

document.addEventListener('DOMContentLoaded', function() {
  const startBtn = document.getElementById('startDubbing');
  const stopBtn = document.getElementById('stopDubbing');
  const targetLanguage = document.getElementById('targetLanguage');
  const status = document.getElementById('status');
  let statusTimeout = null; // 用於追蹤狀態消息的定時器

  // 載入保存的設置和狀態
  chrome.storage.local.get(['targetLanguage', 'dubbingStatus', 'dubbingStatusType', 'isDubbingActive'], function(result) {
    if (result.targetLanguage) {
      targetLanguage.value = result.targetLanguage;
    }
    
    // 恢復狀態訊息（只恢復進度消息或處理中的消息）
    if (result.dubbingStatus && result.dubbingStatusType && result.isDubbingActive) {
      if (result.dubbingStatus.startsWith('處理中:') || 
          result.dubbingStatus.startsWith('正在') ||
          result.dubbingStatusType === 'info') {
        showStatus(result.dubbingStatus, result.dubbingStatusType, false); // false 表示不保存（避免循環）
      }
    }
    
    if (result.isDubbingActive) {
      startBtn.disabled = true;
      stopBtn.disabled = false;
    } else {
      startBtn.disabled = false;
      stopBtn.disabled = true;
    }
  });

  startBtn.addEventListener('click', async function() {
    try {
      await chrome.storage.sync.set({
        targetLanguage: targetLanguage.value
      });

      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      
      if (!tab.url.includes('youtube.com/watch')) {
        showStatus('請在YouTube視頻頁面使用此功能', 'error');
        return;
      }

      // 向content script發送開始配音的消息
      await chrome.tabs.sendMessage(tab.id, {
        action: 'startDubbing',
        targetLanguage: targetLanguage.value
      });

      showStatus('正在處理視頻字幕...', 'info');
      
      startBtn.disabled = true;
      stopBtn.disabled = false;
      
      await chrome.storage.local.set({ isDubbingActive: true });

    } catch (error) {
      console.error('開始配音時出錯:', error);
      showStatus('開始配音失敗: ' + error.message, 'error');
    }
  });

  stopBtn.addEventListener('click', async function() {
    try {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      
      // 向content script發送停止配音的消息
      await chrome.tabs.sendMessage(tab.id, {
        action: 'stopDubbing'
      });

      showStatus('配音已停止', 'success');
      
      startBtn.disabled = false;
      stopBtn.disabled = true;
      
      await chrome.storage.local.set({ 
        isDubbingActive: false,
        dubbingStatus: null,
        dubbingStatusType: null
      });

    } catch (error) {
      console.error('停止配音時出錯:', error);
      showStatus('停止配音失敗: ' + error.message, 'error');
    }
  });

  function showStatus(message, type, saveToStorage = true) {
    // 清除之前的定時器
    if (statusTimeout) {
      clearTimeout(statusTimeout);
      statusTimeout = null;
    }
    
    status.textContent = message;
    status.className = `status ${type}`;
    status.style.display = 'block';
    
    if (saveToStorage) {
      chrome.storage.local.set({
        dubbingStatus: message,
        dubbingStatusType: type
      });
    }
    

    if (!message.startsWith('處理中:')) {
      statusTimeout = setTimeout(() => {
        status.style.display = 'none';
        statusTimeout = null;
      }, 3000);
    }
  }

  // 監聽來自content script的消息
  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.action === 'dubbingStatus') {
      showStatus(message.message, message.type);
      
      if (message.type === 'success') {
        startBtn.disabled = false;
        stopBtn.disabled = false;
        chrome.storage.local.set({ 
          isDubbingActive: false,
          dubbingStatus: message.message,
          dubbingStatusType: message.type
        });
      } else if (message.message.startsWith('處理中:') || message.message.startsWith('正在')) {
        startBtn.disabled = true;
        stopBtn.disabled = false;
        chrome.storage.local.set({ isDubbingActive: true });
      }
    }
  });
});
