// background.js - 後台服務工作者

// 監聽擴展安裝事件
chrome.runtime.onInstalled.addListener((details) => {
  if (details.reason === 'install') {
    console.log('YouTube配音擴展已安裝');
  }
});

// 監聽來自content script的消息
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.action === 'dubbingStatus') {
    // 轉發狀態消息到popup
    chrome.runtime.sendMessage(message);
  }
});

// 監聽標籤頁更新事件
chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  // 當頁面完全載入且是YouTube視頻頁面時
  if (changeInfo.status === 'complete' && 
      tab.url && 
      tab.url.includes('youtube.com/watch')) {
    
    // 檢查是否有激活的配音狀態
    chrome.storage.sync.get(['isDubbingActive', 'targetLanguage'], (result) => {
      if (result.isDubbingActive && result.targetLanguage) {
        // 向content script發送重新激活配音的消息
        chrome.tabs.sendMessage(tabId, {
          action: 'startDubbing',
          targetLanguage: result.targetLanguage
        });
      }
    });
  }
});
