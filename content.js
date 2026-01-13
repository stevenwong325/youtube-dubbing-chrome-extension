// content.js - 在YouTube頁面中運行的內容腳本

let isDubbingActive = false;
let currentAudio = null;
let audioQueue = [];
let currentVideoId = null;
let videoTimeUpdateHandler = null;
let videoPlayHandler = null;
let videoPauseHandler = null;
// 追蹤上一次的視頻時間，用於判斷是否為手動跳轉
let lastVideoTime = null;
// 保存轉錄片段，用於替換字幕
let transcriptSegments = [];
// MutationObserver 用於監聽字幕變化
let subtitleObserver = null;
let subtitleCheckInterval = null;
// 保存串流讀取器引用，用於取消讀取
let streamReader = null;

// 監聽來自popup的消息
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.action === 'startDubbing') {
    startDubbing(message.targetLanguage);
  } else if (message.action === 'stopDubbing') {
    stopDubbing();
  }
});

async function startDubbing(targetLanguage) {
  try {
    if (!window.location.href.includes('youtube.com/watch')) {
      sendStatusToPopup('請在YouTube視頻頁面使用此功能', 'error');
      return;
    }

    const videoId = getVideoId();
    if (!videoId) {
      sendStatusToPopup('無法獲取視頻ID', 'error');
      return;
    }

    if (currentVideoId === videoId && isDubbingActive) {
      sendStatusToPopup('配音已在此視頻上激活', 'info');
      return;
    }

    console.log('[DUBBING] startDubbing with targetLanguage=', targetLanguage);
    
    // 如果已有正在運行的讀取器，先取消它
    if (streamReader) {
      console.log('[DUBBING] Canceling existing stream reader before starting new dubbing');
      try {
        await streamReader.cancel();
      } catch (e) {
        console.warn('[DUBBING] Error canceling existing reader:', e);
      }
      streamReader = null;
    }
    
    currentVideoId = videoId;
    isDubbingActive = true;
    
    transcriptSegments = [];
    removeSubtitleObserver();

    showProcessingIndicator('正在翻譯字幕...');

    console.log('[DUBBING] requesting /process-video-stream with', { videoId, targetLanguage });
    const response = await fetch('http://localhost:5000/process-video-stream', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        videoId: videoId,
        targetLanguage: targetLanguage
      })
    });

    if (!response.ok || !response.body) {
      throw new Error(`服務器錯誤: ${response.status}`);
    }

    hideProcessingIndicator();
    sendStatusToPopup('正在串流生成配音，片段將陸續可播放', 'success');

    const decoder = new TextDecoder('utf-8');
    const reader = response.body.getReader();
    streamReader = reader;
    let buffer = '';
    const liveSegments = [];
    let totalDuration = 0;

    function formatTimestamp(seconds) {
      const totalSeconds = Math.floor(seconds);
      const hours = Math.floor(totalSeconds / 3600);
      const minutes = Math.floor((totalSeconds % 3600) / 60);
      const secs = totalSeconds % 60;
      return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
    }

    // 先綁定監聽器，讓新片段可即時匹配播放
    setupVideoListener(liveSegments);

    // 讀取NDJSON串流
    while (true) {
      if (!isDubbingActive) {
        console.log('[DUBBING] Dubbing stopped, canceling stream reader');
        try {
          await reader.cancel();
        } catch (e) {
          console.warn('[DUBBING] Error canceling reader:', e);
        }
        break;
      }
      
      const { value, done } = await reader.read();
      if (done) break;
      
      if (!isDubbingActive) {
        console.log('[DUBBING] Dubbing stopped after read, canceling stream reader');
        try {
          await reader.cancel();
        } catch (e) {
          console.warn('[DUBBING] Error canceling reader:', e);
        }
        break;
      }
      buffer += decoder.decode(value, { stream: true });
      let idx;
      while ((idx = buffer.indexOf('\n')) >= 0) {
        if (!isDubbingActive) {
          console.log('[DUBBING] Dubbing stopped during event processing, canceling stream reader');
          try {
            await reader.cancel();
          } catch (e) {
            console.warn('[DUBBING] Error canceling reader:', e);
          }
          break;
        }
        
        const line = buffer.slice(0, idx).trim();
        buffer = buffer.slice(idx + 1);
        if (!line) continue;
        try {
          const evt = JSON.parse(line);
          if (evt.type === 'header') {
            console.log('[DUBBING][stream] header:', evt);
            if (evt.totalDuration) {
              totalDuration = evt.totalDuration;
            }
          } else if (evt.type === 'segment' && evt.segment) {
            if (!isDubbingActive) {
              console.log('[DUBBING] Dubbing stopped, ignoring new segment');
              break;
            }
            liveSegments.push({ ...evt.segment });
            transcriptSegments.push({
              text: evt.segment.text,
              startTime: evt.segment.startTime,
              endTime: evt.segment.endTime
            });
            if (transcriptSegments.length === 1) {
              setupSubtitleReplacement();
            }
            // console.log('[DUBBING][stream] segment received idx=', evt.segment.index,
            //   'start=', evt.segment.startTime, 'end=', evt.segment.endTime,
            //   'text_preview=', (evt.segment.text || '').slice(0, 24));
          } else if (evt.type === 'progress') {
            // 處理進度更新，轉發到 popup
            if (evt.currentTime !== undefined && evt.totalDuration !== undefined) {
              const currentTimeStr = formatTimestamp(evt.currentTime);
              const totalTimeStr = formatTimestamp(evt.totalDuration);
              sendStatusToPopup(`處理中: ${currentTimeStr} / ${totalTimeStr}`, 'info');
            }
          } else if (evt.type === 'segmentError') {
            console.warn('[DUBBING][stream] segmentError', evt);
          } else if (evt.type === 'done') {
            console.log('[DUBBING][stream] done');
            sendStatusToPopup('配音片段全部傳送完成', 'success');
          }
        } catch (e) {
          console.warn('[DUBBING][stream] 解析串流行失敗', e, 'line=', line);
        }
      }
    }
    
    streamReader = null;

  } catch (error) {
    console.error('配音處理錯誤:', error);
    hideProcessingIndicator();
    sendStatusToPopup('配音處理失敗: ' + error.message, 'error');
    isDubbingActive = false;
    transcriptSegments = [];
    removeSubtitleObserver();
    streamReader = null;
  }
}

function stopDubbing() {
  isDubbingActive = false;
  
  if (streamReader) {
    console.log('[DUBBING] Canceling stream reader');
    streamReader.cancel().catch(error => {
      console.warn('[DUBBING] Error canceling stream reader:', error);
    });
    streamReader = null;
  }
  
  if (currentAudio) {
    currentAudio.pause();
    currentAudio.src = '';
    currentAudio = null;
  }
  
  audioQueue = [];
  
  lastVideoTime = null;
  
  removeVideoListener();
  
  transcriptSegments = [];
  removeSubtitleObserver();
  
  hideProcessingIndicator();
  sendStatusToPopup('配音已停止', 'success');
}

function getVideoId() {
  const urlParams = new URLSearchParams(window.location.search);
  return urlParams.get('v');
}

function setupVideoListener(audioSegments) {
  const video = document.querySelector('video');
  if (!video) {
    sendStatusToPopup('無法找到視頻元素', 'error');
    return;
  }

  removeVideoListener();
  
  lastVideoTime = null;

  videoTimeUpdateHandler = () => {
    if (!isDubbingActive) return;
    const currentTime = video.currentTime;

    // 判斷是否為用戶手動跳轉（時間跳轉超過 1 秒視為手動更新）
    const isManualSeek = lastVideoTime !== null && Math.abs(currentTime - lastVideoTime) > 1.0;
    lastVideoTime = currentTime;
    
    replaceSubtitleWithTranscript();

    if (isManualSeek) {
      console.log('[DUBBING] Manual seek detected, resetting segments in current time range');
      audioSegments.forEach(segment => {
        if (currentTime >= segment.startTime && currentTime <= segment.endTime) {
          segment.played = false;
        }
      });
      if (currentAudio) {
        currentAudio.pause();
        currentAudio.src = '';
        currentAudio = null;
      }
      audioQueue = [];
    }

    audioSegments.forEach(segment => {
      if (currentTime >= segment.startTime &&
          currentTime <= segment.endTime &&
          !segment.played) {
        if (isManualSeek) {
          console.log('[DUBBING] playAudioSegment (manual seek)', segment.audioUrl, segment.startTime, segment.endTime);
          playAudioSegment(segment.audioUrl, segment.startTime, segment.endTime);
        } 
        // 如果是順著播放，且目前已有音訊在播則入佇列；否則直接播放
        else if (currentAudio && !currentAudio.ended && !currentAudio.paused) {
          console.log('[DUBBING] audioQueue.push (sequential playback)', segment.audioUrl, segment.startTime, segment.endTime);
          console.log('[DUBBING] currentTime', currentTime);
          audioQueue.push({
            audioUrl: segment.audioUrl,
            startTime: segment.startTime,
            endTime: segment.endTime
          });
        } else {
          console.log('[DUBBING] playAudioSegment (sequential playback)');
          playAudioSegment(segment.audioUrl, segment.startTime, segment.endTime);
        }
        segment.played = true;
      }
    });
  };
  video.addEventListener('timeupdate', videoTimeUpdateHandler);

  videoPlayHandler = () => {
    if (isDubbingActive && currentAudio) {
      currentAudio.play().catch(() => {});
    }
  };
  video.addEventListener('play', videoPlayHandler);

  videoPauseHandler = () => {
    if (currentAudio) {
      currentAudio.pause();
    }
  };
  video.addEventListener('pause', videoPauseHandler);
}

function removeVideoListener() {
  const video = document.querySelector('video');
  if (video) {
    if (videoTimeUpdateHandler) {
      video.removeEventListener('timeupdate', videoTimeUpdateHandler);
      videoTimeUpdateHandler = null;
    }
    if (videoPlayHandler) {
      video.removeEventListener('play', videoPlayHandler);
      videoPlayHandler = null;
    }
    if (videoPauseHandler) {
      video.removeEventListener('pause', videoPauseHandler);
      videoPauseHandler = null;
    }
  }
}

function playAudioSegment(audioUrl, startTime = null, endTime = null) {
  // 若已有音訊在播，這裡不強制打斷；外部邏輯已處理入佇列
  if (currentAudio && !currentAudio.ended && !currentAudio.paused) {
    audioQueue.push({ audioUrl, startTime, endTime });
    return;
  }

  const video = document.querySelector('video');
  currentAudio = new Audio(audioUrl);
  currentAudio.volume = 0.8;

  // 根據與影片時間的延遲，略為提高播放速率以趕上進度
  let playbackRate = 1.0;
  if (video && startTime != null && endTime != null) {
    const now = video.currentTime;
    const duration = Math.max(0.01, endTime - startTime);
    const lateness = Math.max(0, now - startTime);
    // 依延遲比例調整，最高 1.5x，最低 1.0x
    const boost = Math.min(0.5, (lateness / duration) * 0.5);
    playbackRate = Math.min(1.5, 1.0 + boost);
  }
  currentAudio.playbackRate = playbackRate;

  // 當前音訊播放結束時，自動播放佇列中下一段
  currentAudio.onended = () => {
    if (audioQueue.length > 0) {
      const next = audioQueue.shift();
      playAudioSegment(next.audioUrl, next.startTime, next.endTime);
    } else {
      currentAudio = null;
    }
  };

  currentAudio.play().catch(error => {
    console.error('播放音頻時出錯:', error);
  });
}

function showProcessingIndicator(message) {
  hideProcessingIndicator();
  
  const indicator = document.createElement('div');
  indicator.id = 'dubbing-indicator';
  indicator.style.cssText = `
    position: fixed;
    top: 20px;
    right: 20px;
    background: rgba(0, 0, 0, 0.8);
    color: white;
    padding: 15px 20px;
    border-radius: 8px;
    z-index: 10000;
    font-family: Arial, sans-serif;
    font-size: 14px;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
  `;
  indicator.textContent = message;
  
  document.body.appendChild(indicator);
}

function hideProcessingIndicator() {
  const indicator = document.getElementById('dubbing-indicator');
  if (indicator) {
    indicator.remove();
  }
}

function sendStatusToPopup(message, type) {
  chrome.runtime.sendMessage({
    action: 'dubbingStatus',
    message: message,
    type: type
  });
}

function getTranscriptTextForTime(currentTime) {
  if (!transcriptSegments || transcriptSegments.length === 0) {
    return null;
  }
  
  // 找到包含當前時間的轉錄片段
  for (const segment of transcriptSegments) {
    if (currentTime >= segment.startTime && currentTime <= segment.endTime) {
      return segment.text;
    }
  }
  
  return null;
}

function replaceSubtitleWithTranscript() {
  if (!isDubbingActive || transcriptSegments.length === 0) {
    return;
  }
  
  const video = document.querySelector('video');
  if (!video) {
    return;
  }
  
  const currentTime = video.currentTime;
  const transcriptText = getTranscriptTextForTime(currentTime);
  
  if (!transcriptText) {
    return;
  }
  
  const subtitleElements = document.querySelectorAll('.ytp-caption-segment');
  
  if (subtitleElements.length > 0) {
    for (let i = 0; i < subtitleElements.length; ++i) {
      const element = subtitleElements[i];
      if (i === 0) {
        if (element.dataset.replaced === 'true' && element.textContent === transcriptText) {
          continue;
        }
        element.textContent = transcriptText;
        element.dataset.replaced = 'true';
      } else {
        element.textContent = '';
        element.dataset.replaced = 'true';
      }
    }
  }
}

function setupSubtitleReplacement() {
  removeSubtitleObserver();
  
  if (transcriptSegments.length === 0) {
    console.log('[SUBTITLE] 等待轉錄片段載入...');
    return;
  }
  
  const subtitleContainer = document.querySelector('.ytp-caption-window-container');
  if (!subtitleContainer) {
    console.log('[SUBTITLE] 字幕容器未找到，將在字幕出現時重試');
    setTimeout(setupSubtitleReplacement, 1000);
    return;
  }
  
  let lastReplacedText = '';
  
  // 創建 MutationObserver
  subtitleObserver = new MutationObserver(function(mutations) {
    if (!isDubbingActive) {
      return;
    }
    
    mutations.forEach(function(mutation) {
      if (mutation.target.classList && mutation.target.classList.contains('ytp-caption-segment')) {
        const video = document.querySelector('video');
        if (!video) {
          return;
        }
        
        const currentTime = video.currentTime;
        const transcriptText = getTranscriptTextForTime(currentTime);
        
        if (transcriptText && transcriptText !== lastReplacedText) {
          console.log('[SUBTITLE] 替換字幕:', mutation.target.textContent, '->', transcriptText);
          mutation.target.textContent = transcriptText;
          mutation.target.dataset.replaced = 'true';
          lastReplacedText = transcriptText;
        }
      }
      
      if (mutation.addedNodes && mutation.addedNodes.length > 0) {
        mutation.addedNodes.forEach(function(node) {
          if (node.nodeType === 1) { // Element node
            const subtitleElements = node.querySelectorAll ? node.querySelectorAll('.ytp-caption-segment') : [];
            subtitleElements.forEach(function(element) {
              const video = document.querySelector('video');
              if (!video) {
                return;
              }
              
              const currentTime = video.currentTime;
              const transcriptText = getTranscriptTextForTime(currentTime);
              
              if (transcriptText) {
                element.textContent = transcriptText;
                element.dataset.replaced = 'true';
              }
            });
            
            if (node.classList && node.classList.contains('ytp-caption-segment')) {
              const video = document.querySelector('video');
              if (video) {
                const currentTime = video.currentTime;
                const transcriptText = getTranscriptTextForTime(currentTime);
                if (transcriptText) {
                  node.textContent = transcriptText;
                  node.dataset.replaced = 'true';
                }
              }
            }
          }
        });
      }
    });
    
    replaceSubtitleWithTranscript();
  });
  
  subtitleObserver.observe(subtitleContainer, {
    childList: true,
    subtree: true,
    characterData: true,
    characterDataOldValue: true
  });
  
  console.log('[SUBTITLE] 字幕替換觀察器已啟動');
  
  replaceSubtitleWithTranscript();
  
  if (subtitleCheckInterval) {
    clearInterval(subtitleCheckInterval);
  }
  subtitleCheckInterval = setInterval(() => {
    if (!isDubbingActive) {
      clearInterval(subtitleCheckInterval);
      subtitleCheckInterval = null;
      return;
    }
    replaceSubtitleWithTranscript();
  }, 500); // 每500ms檢查一次
}

function removeSubtitleObserver() {
  if (subtitleObserver) {
    subtitleObserver.disconnect();
    subtitleObserver = null;
    console.log('[SUBTITLE] 字幕替換觀察器已移除');
  }
  
  if (subtitleCheckInterval) {
    clearInterval(subtitleCheckInterval);
    subtitleCheckInterval = null;
  }
}

window.addEventListener('load', () => {
  chrome.storage.sync.get(['isDubbingActive', 'targetLanguage'], (result) => {
    if (result.isDubbingActive && result.targetLanguage) {
      startDubbing(result.targetLanguage);
    }
  });
});
