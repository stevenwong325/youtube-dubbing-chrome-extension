#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
YouTube配音後端服務器
使用youtube-transcript-api提取字幕，使用Google Cloud TTS生成音頻
"""

import os
import json
import re
import tempfile
import base64
import asyncio
import shutil
from pathlib import Path
from flask import Flask, request, jsonify, Response, stream_with_context
from flask_cors import CORS
from youtube_transcript_api import YouTubeTranscriptApi
from google.cloud import texttospeech
import requests
from dotenv import load_dotenv
from googletrans import Translator

# 載入環境變量
load_dotenv()

app = Flask(__name__)
CORS(app)  # 允許跨域請求

def format_timestamp(seconds):
    """
    將秒數轉換為 HH:MM:SS 格式
    
    Args:
        seconds: 秒數（可以是浮點數）
    
    Returns:
        str: 格式化的時間字符串，例如 "00:05:23"
    """
    total_seconds = int(seconds)
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"

# 語言代碼映射
LANGUAGE_MAP = {
    'zh': 'zh',
    'zh-TW': 'zh-TW', 
    'en': 'en-US',
    'ja': 'ja-JP',
    'ko': 'ko-KR',
    'es': 'es-ES',
    'fr': 'fr-FR',
    'de': 'de-DE',
    'yue': 'yue-HK'
}

# 語音名稱映射
VOICE_MAP = {
    'zh': 'cmn-CN-Standard-C',
    'zh-TW': 'cmn-TW-Standard-B', 
    'en-US': 'en-US-Standard-A',
    'ja-JP': 'ja-JP-Standard-B',
    'ko-KR': 'ko-KR-Standard-A',
    'es-ES': 'es-ES-Standard-E',
    'fr-FR': 'fr-FR-Standard-F',
    'de-DE': 'de-DE-Standard-G',
    'yue-HK': 'yue-HK-Standard-D'
}

# 初始化Google Cloud TTS客戶端
def init_tts_client():
    """初始化Google Cloud TTS客戶端"""
    try:
        # 檢查是否有服務帳戶密鑰文件
        key_file = os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
        if key_file and os.path.exists(key_file):
            client = texttospeech.TextToSpeechClient()
        else:
            # 嘗試使用默認憑證
            client = texttospeech.TextToSpeechClient()
        return client
    except Exception as e:
        print(f"初始化TTS客戶端失敗: {e}")
        return None

tts_client = init_tts_client()

# 持久化存儲配置
CACHE_DIR = os.path.join(os.path.dirname(__file__), 'audio_cache')
METADATA_FILE = 'metadata.json'

def get_cache_dir(video_id, target_language):
    """
    獲取指定視頻和語言的緩存目錄路徑
    
    Args:
        video_id: YouTube視頻ID
        target_language: 目標語言代碼
    
    Returns:
        str: 緩存目錄路徑
    """
    cache_path = os.path.join(CACHE_DIR, video_id, target_language)
    return cache_path

def ensure_cache_dir(video_id, target_language):
    """
    確保緩存目錄存在
    
    Args:
        video_id: YouTube視頻ID
        target_language: 目標語言代碼
    
    Returns:
        str: 緩存目錄路徑
    """
    cache_path = get_cache_dir(video_id, target_language)
    os.makedirs(cache_path, exist_ok=True)
    return cache_path

def check_cache(video_id, target_language):
    """
    檢查緩存是否存在
    
    Args:
        video_id: YouTube視頻ID
        target_language: 目標語言代碼
    
    Returns:
        dict: 如果緩存存在，返回元數據；否則返回None
    """
    cache_path = get_cache_dir(video_id, target_language)
    metadata_path = os.path.join(cache_path, METADATA_FILE)
    
    if os.path.exists(metadata_path):
        try:
            with open(metadata_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
            # 驗證所有音頻文件是否存在
            audio_segments = metadata.get('audioSegments', [])
            all_exist = True
            for segment in audio_segments:
                segment_file = os.path.join(cache_path, f"segment_{segment['index']}.mp3")
                if not os.path.exists(segment_file):
                    all_exist = False
                    break
            
            if all_exist:
                print(f"找到緩存: {video_id}/{target_language}")
                return metadata
            else:
                print(f"緩存不完整，將重新生成: {video_id}/{target_language}")
                return None
        except Exception as e:
            print(f"讀取緩存元數據失敗: {e}")
            return None
    
    return None

def save_to_cache(video_id, target_language, audio_segments, transcript_count):
    """
    保存音頻片段到緩存
    
    Args:
        video_id: YouTube視頻ID
        target_language: 目標語言代碼
        audio_segments: 音頻片段列表
        transcript_count: 字幕片段總數
    """
    try:
        cache_path = ensure_cache_dir(video_id, target_language)
        
        # 保存元數據
        metadata = {
            'videoId': video_id,
            'targetLanguage': target_language,
            'totalSegments': len(audio_segments),
            'transcriptCount': transcript_count,
            'audioSegments': []
        }
        
        # 保存每個音頻片段的信息（不包含base64數據，以節省空間）
        for segment in audio_segments:
            segment_info = {
                'index': segment.get('index', audio_segments.index(segment)),
                'text': segment.get('text', ''),
                'startTime': segment.get('startTime', 0),
                'endTime': segment.get('endTime', 0)
            }
            metadata['audioSegments'].append(segment_info)
        
        metadata_path = os.path.join(cache_path, METADATA_FILE)
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        
        print(f"已保存緩存到: {cache_path}")
    except Exception as e:
        print(f"保存緩存失敗: {e}")

def load_audio_from_cache(video_id, target_language):
    """
    從緩存加載音頻片段（包含base64數據）
    
    Args:
        video_id: YouTube視頻ID
        target_language: 目標語言代碼
    
    Returns:
        list: 音頻片段列表，包含base64數據
    """
    cache_path = get_cache_dir(video_id, target_language)
    metadata_path = os.path.join(cache_path, METADATA_FILE)
    
    try:
        with open(metadata_path, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
        
        audio_segments = []
        for segment_info in metadata.get('audioSegments', []):
            segment_file = os.path.join(cache_path, f"segment_{segment_info['index']}.mp3")
            
            if os.path.exists(segment_file):
                # 讀取音頻文件並轉換為base64
                with open(segment_file, 'rb') as audio_file:
                    audio_data = base64.b64encode(audio_file.read()).decode('utf-8')
                
                audio_segments.append({
                    'index': segment_info['index'],
                    'text': segment_info['text'],
                    'startTime': segment_info['startTime'],
                    'endTime': segment_info['endTime'],
                    'audioData': audio_data,
                    'audioUrl': f"data:audio/mp3;base64,{audio_data}"
                })
        
        print(f"從緩存加載了 {len(audio_segments)} 個音頻片段")
        return audio_segments
    except Exception as e:
        print(f"從緩存加載音頻失敗: {e}")
        return None

def extract_video_transcript(video_id, target_language='zh'):
    """
    提取YouTube視頻字幕
    
    Args:
        video_id: YouTube視頻ID
        target_language: 目標語言代碼
    
    Returns:
        list: 字幕片段列表
    """
    try:
        ytt_api = YouTubeTranscriptApi()
        
        # 首先嘗試獲取指定語言的原始字幕
        try:
            language_list = []
            print(f"提取字幕: {target_language}")
            if target_language == 'zh':
                print("提取中文簡體字幕")
                language_list.append('zh')
                language_list.append('zh-Hans')
            elif target_language == 'zh-TW':
                print("提取中文繁體字幕")
                language_list.append('zh-TW')
                language_list.append('zh-Hant')
            else:
                print(f"提取其他語言字幕: {target_language}")
                language_list.append(target_language)
            print(f"提取字幕: {language_list}")
            fetched_transcript = ytt_api.fetch(video_id, languages=language_list)
            transcript = fetched_transcript.to_raw_data()
        except:
            # 如果沒有指定語言的原始字幕，嘗試獲取英文
            try:
                print("嘗試獲取英文字幕並翻譯...")

                transcript_list = ytt_api.list(video_id)
                transcript_iter = iter(transcript_list)
                first_transcript = next(transcript_iter)
                first_language = first_transcript.language_code
                fetched_transcript = ytt_api.fetch(video_id, languages=['en',first_language])
                transcript = fetched_transcript.to_raw_data()
                
                # 提取文本列表
                full_transcript = ""
                for snippet in transcript:
                    #print(snippet)
                    full_transcript += snippet['text'] + "\n"
                
                # 翻譯文本（使用異步方式以符合用戶模板，支持長文本分段翻譯）
                async def translate_text():
                    # 將目標語言代碼轉換為 googletrans 格式
                    dest_lang = target_language.lower()
                    if dest_lang == 'zh-tw':
                        dest_lang = 'zh-tw'
                    elif dest_lang == 'zh':
                        dest_lang = 'zh-cn'
                    
                    # Google Translate API 有字符長度限制（約5000字符），需要分段翻譯
                    MAX_CHUNK_SIZE = 4000  # 每塊最大字符數，留一些緩衝
                    
                    async with Translator() as translator:
                        # 如果文本不長，直接翻譯
                        if len(full_transcript) <= MAX_CHUNK_SIZE:
                            result = await translator.translate(full_transcript, dest=dest_lang)
                            translated_text = result.text
                        else:
                            # 分段翻譯長文本
                            translated_parts = []
                            lines = full_transcript.split('\n')
                            current_chunk = ""
                            
                            for line in lines:
                                # 檢查添加這一行是否會超過限制
                                if len(current_chunk) + len(line) + 1 > MAX_CHUNK_SIZE and current_chunk:
                                    # 翻譯當前塊
                                    try:
                                        result = await translator.translate(current_chunk.strip(), dest=dest_lang)
                                        translated_parts.append(result.text)
                                        current_chunk = line + "\n"
                                    except Exception as e:
                                        print(f"翻譯塊時出錯: {e}")
                                        # 如果翻譯失敗，保留原文
                                        translated_parts.append(current_chunk.strip())
                                        current_chunk = line + "\n"
                                else:
                                    current_chunk += line + "\n"
                            
                            # 翻譯最後一塊
                            if current_chunk.strip():
                                try:
                                    result = await translator.translate(current_chunk.strip(), dest=dest_lang)
                                    translated_parts.append(result.text)
                                except Exception as e:
                                    print(f"翻譯最後一塊時出錯: {e}")
                                    translated_parts.append(current_chunk.strip())
                            
                            # 合併所有翻譯結果
                            translated_text = "\n".join(translated_parts)
                        
                        # with open('translated_script.txt', 'a') as f:
                        #     f.write(translated_text + '\n')
                        return translated_text
                
                # 執行翻譯
                translated_result = asyncio.run(translate_text())

                # 按行分割翻譯後的文本
                translated_lines = translated_result.split('\n')

                # 將翻譯後的文本按段落替換到 transcript 中
                for i, snippet in enumerate(transcript):
                    if i < len(translated_lines):
                        snippet['text'] = translated_lines[i]
                        #print(f"翻譯片段 {i}: {snippet['text']}")
                
            except Exception as e:
                print(f"獲取英文字幕或翻譯失敗: {e}")
                # 如果都沒有，獲取任何可用的字幕
                try:
                    fetched_transcript = ytt_api.fetch(video_id)
                    transcript = fetched_transcript.to_raw_data()
                except Exception as e2:
                    print(f"獲取任何可用字幕也失敗: {e2}")
                    raise e2
        
        return transcript
    except Exception as e:
        print(f"提取字幕失敗: {e}")
        return None

def text_to_speech(text, language_code, output_file):
    """
    使用Google Cloud TTS將文本轉換為語音
    
    Args:
        text: 要轉換的文本
        language_code: 語言代碼
        output_file: 輸出音頻文件路徑
    
    Returns:
        bool: 轉換是否成功
    """
    if not tts_client:
        print("TTS客戶端未初始化，跳過音頻生成")
        return False
    
    try:
        # 設置合成輸入
        synthesis_input = texttospeech.SynthesisInput(text=text)
        
        # 獲取正確的語音名稱
        voice_name = VOICE_MAP.get(language_code, 'en-US-Standard-A')
        print(f"[DEBUG][TTS] language_code={language_code}, voice_name={voice_name}, text_preview={text[:30]}...")
        
        # 設置語音參數
        voice = texttospeech.VoiceSelectionParams(
            language_code=language_code,
            name=voice_name,  # 使用正確的語音名稱
            ssml_gender=texttospeech.SsmlVoiceGender.NEUTRAL
        )
        
        # 設置音頻配置
        audio_config = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.MP3
        )
        
        # 執行語音合成
        response = tts_client.synthesize_speech(
            input=synthesis_input,
            voice=voice,
            audio_config=audio_config
        )
        
        # 保存音頻文件
        with open(output_file, "wb") as out:
            out.write(response.audio_content)
        
        return True
    except Exception as e:
        print(f"TTS轉換失敗: {e}")
        return False

 

def process_video_transcript(transcript, target_language, video_id=None):
    """
    處理字幕並生成音頻片段（使用持久化存儲）
    
    Args:
        transcript: 字幕列表
        target_language: 目標語言
        video_id: YouTube視頻ID（用於緩存）
    
    Returns:
        list: 音頻片段信息列表
    """
    if not transcript:
        print("警告: 字幕列表為空")
        return []
    
    # 如果TTS客戶端不可用，返回 None
    if not tts_client:
        print("TTS客戶端不可用，無法生成音頻")
        return None
    
    language_code = LANGUAGE_MAP.get(target_language, 'en-US')
    print(f"[DEBUG][process_video_transcript] input target_language={target_language} -> mapped language_code={language_code}")
    
    audio_segments = []
    
    # 使用持久化緩存目錄而不是臨時目錄
    if video_id:
        cache_dir = ensure_cache_dir(video_id, target_language)
        print(f"使用緩存目錄: {cache_dir}")
    else:
        # 如果沒有video_id，使用臨時目錄（向後兼容）
        cache_dir = tempfile.mkdtemp()
        print(f"使用臨時目錄: {cache_dir}")
    
    for i, segment in enumerate(transcript):
        text = segment['text'].strip()
        if not text:
            print(f"跳過空文本片段 {i}")
            continue
        
        # 清理文本（移除HTML標籤等）
        text = re.sub(r'<[^>]+>', '', text)
        
        # 生成音頻文件
        audio_filename = f"segment_{i}.mp3"
        audio_path = os.path.join(cache_dir, audio_filename)
        
        # 檢查音頻文件是否已存在（緩存命中）
        if os.path.exists(audio_path):
            print(f"使用緩存的音頻片段 {i}")
        else:
            print(f"處理片段 {i}: {text[:50]}...")
        
        # 如果文件不存在，生成新的音頻
        if not os.path.exists(audio_path):
            if not text_to_speech(text, language_code, audio_path):
                print(f"TTS轉換失敗，片段 {i}")
                continue
        
        # 讀取音頻文件並轉換為base64
        try:
            with open(audio_path, 'rb') as audio_file:
                audio_data = base64.b64encode(audio_file.read()).decode('utf-8')
            
            audio_segments.append({
                'index': i,
                'text': text,
                'startTime': segment['start'],
                'endTime': segment['start'] + segment['duration'],
                'audioData': audio_data,
                'audioUrl': f"data:audio/mp3;base64,{audio_data}"
            })
            print(f"成功處理音頻片段 {i}")
        except Exception as e:
            print(f"處理音頻文件 {i} 時出錯: {e}")
    
    print(f"總共生成 {len(audio_segments)} 個音頻片段")
    return audio_segments

@app.route('/process-video-stream', methods=['POST'])
def process_video_stream():
    """
    串流方式處理YouTube視頻：逐段生成音頻並以NDJSON實時返回（支持緩存）
    """
    try:
        data = request.get_json()
        video_id = data.get('videoId')
        target_language = data.get('targetLanguage', 'zh')
        print(f"[DEBUG][/process-video-stream] received targetLanguage={data.get('targetLanguage')} -> using target_language={target_language}")

        if not video_id:
            return jsonify({
                'success': False,
                'error': '缺少視頻ID'
            }), 400

        # 檢查緩存
        cached_metadata = check_cache(video_id, target_language)
        use_cache = cached_metadata is not None

        if not use_cache:
            # 緩存未命中，需要提取字幕
            transcript = extract_video_transcript(video_id, target_language)
            if not transcript:
                return jsonify({
                    'success': False,
                    'error': '無法提取視頻字幕'
                }), 400
        else:
            # 從緩存元數據獲取transcript信息
            transcript_count = cached_metadata.get('transcriptCount', 0)
            print(f"使用緩存，跳過字幕提取")

        if not tts_client:
            return jsonify({
                'success': False,
                'error': 'TTS服務不可用'
            }), 503

        language_code = LANGUAGE_MAP.get(target_language, 'en-US')
        print(f"[DEBUG][/process-video-stream] mapped language_code={language_code}")

        def generate():
            if use_cache:
                # 從緩存串流返回
                cache_path = get_cache_dir(video_id, target_language)
                audio_segments = load_audio_from_cache(video_id, target_language)
                
                if audio_segments:
                    # 計算總時長
                    total_duration = 0
                    if audio_segments:
                        last_segment = max(audio_segments, key=lambda x: x.get('endTime', 0))
                        total_duration = last_segment.get('endTime', 0)
                    
                    # 發送頭部信息
                    header = json.dumps({
                        'type': 'header',
                        'success': True,
                        'videoId': video_id,
                        'targetLanguage': target_language,
                        'totalTranscriptSegments': len(audio_segments),
                        'totalDuration': total_duration,
                        'fromCache': True
                    }) + '\n'
                    yield header
                    
                    # 按順序發送每個片段
                    for segment in sorted(audio_segments, key=lambda x: x.get('index', 0)):
                        line = json.dumps({
                            'type': 'segment',
                            'segment': segment
                        }) + '\n'
                        yield line
                        
                        # 發送進度更新（使用當前片段的結束時間）
                        progress_line = json.dumps({
                            'type': 'progress',
                            'currentTime': segment.get('endTime', 0),
                            'totalDuration': total_duration
                        }) + '\n'
                        yield progress_line
                    
                    # 結尾
                    tail = json.dumps({'type': 'done'}) + '\n'
                    yield tail
                    return
            
            # 緩存未命中，正常生成流程
            transcript = extract_video_transcript(video_id, target_language)
            if not transcript:
                error_line = json.dumps({
                    'type': 'error',
                    'message': '無法提取視頻字幕'
                }) + '\n'
                yield error_line
                return
            
            # 計算總時長（最後一個片段的結束時間）
            total_duration = 0
            if transcript:
                last_segment = transcript[-1]
                total_duration = last_segment['start'] + last_segment['duration']
            
            # 首先發送頭部信息
            header = json.dumps({
                'type': 'header',
                'success': True,
                'videoId': video_id,
                'targetLanguage': target_language,
                'totalTranscriptSegments': len(transcript),
                'totalDuration': total_duration,
                'fromCache': False
            }) + '\n'
            yield header

            # 使用持久化緩存目錄
            cache_dir = ensure_cache_dir(video_id, target_language)
            print(f"使用緩存目錄: {cache_dir}")
            
            for i, segment in enumerate(transcript):
                text = segment.get('text', '').strip()
                if not text:
                    continue
                clean_text = re.sub(r'<[^>]+>', '', text)
                audio_filename = f"segment_{i}.mp3"
                audio_path = os.path.join(cache_dir, audio_filename)
                
                # 檢查緩存
                if os.path.exists(audio_path):
                    print(f"使用緩存的音頻片段 {i}")
                else:
                    # 生成新音頻
                    ok = text_to_speech(clean_text, language_code, audio_path)
                    if not ok:
                        # 回報失敗的片段，但不中斷
                        err_line = json.dumps({
                            'type': 'segmentError',
                            'index': i,
                            'message': 'TTS轉換失敗'
                        }) + '\n'
                        yield err_line
                        continue
                
                try:
                    with open(audio_path, 'rb') as audio_file:
                        audio_data = base64.b64encode(audio_file.read()).decode('utf-8')
                    seg_obj = {
                        'index': i,
                        'text': clean_text,
                        'startTime': segment['start'],
                        'endTime': segment['start'] + segment['duration'],
                        'audioData': audio_data,
                        'audioUrl': f"data:audio/mp3;base64,{audio_data}"
                    }
                    line = json.dumps({
                        'type': 'segment',
                        'segment': seg_obj
                    }) + '\n'
                    yield line
                    
                    # 發送進度更新（使用當前片段的結束時間）
                    progress_line = json.dumps({
                        'type': 'progress',
                        'currentTime': seg_obj['endTime'],
                        'totalDuration': total_duration
                    }) + '\n'
                    yield progress_line
                except Exception as e:
                    err_line = json.dumps({
                        'type': 'segmentError',
                        'index': i,
                        'message': f'處理音頻文件時出錯: {str(e)}'
                    }) + '\n'
                    yield err_line

            # 保存元數據到緩存
            # 注意：這裡需要重新讀取所有片段來保存元數據
            # 為了簡化，我們在完成後保存
            try:
                audio_segments_for_cache = []
                for i, segment in enumerate(transcript):
                    audio_path = os.path.join(cache_dir, f"segment_{i}.mp3")
                    if os.path.exists(audio_path):
                        audio_segments_for_cache.append({
                            'index': i,
                            'text': re.sub(r'<[^>]+>', '', segment.get('text', '').strip()),
                            'startTime': segment['start'],
                            'endTime': segment['start'] + segment['duration']
                        })
                if audio_segments_for_cache:
                    save_to_cache(video_id, target_language, audio_segments_for_cache, len(transcript))
            except Exception as e:
                print(f"保存緩存元數據失敗: {e}")

            # 結尾
            tail = json.dumps({'type': 'done'}) + '\n'
            yield tail

        return Response(stream_with_context(generate()), mimetype='application/x-ndjson')
    except Exception as e:
        print(f"串流處理視頻時出錯: {e}")
        return jsonify({
            'success': False,
            'error': f'服務器錯誤: {str(e)}'
        }), 500

@app.route('/process-video', methods=['POST'])
def process_video():
    """
    處理YouTube視頻的主要端點（支持緩存）
    """
    try:
        data = request.get_json()
        video_id = data.get('videoId')
        target_language = data.get('targetLanguage', 'zh-CN')
        print(f"[DEBUG][/process-video] received targetLanguage={data.get('targetLanguage')} -> BEFORE override target_language={target_language}")
        target_language = 'zh'
        print(f"[DEBUG][/process-video] target_language overridden to={target_language}")
        
        if not video_id:
            return jsonify({
                'success': False,
                'error': '缺少視頻ID'
            }), 400
        
        print(f"處理視頻: {video_id}, 目標語言: {target_language}")
        
        # 檢查緩存
        cached_metadata = check_cache(video_id, target_language)
        if cached_metadata:
            print("使用緩存的音頻片段")
            audio_segments = load_audio_from_cache(video_id, target_language)
            if audio_segments:
                return jsonify({
                    'success': True,
                    'videoId': video_id,
                    'targetLanguage': target_language,
                    'audioSegments': audio_segments,
                    'totalSegments': len(audio_segments),
                    'fromCache': True
                })
        
        # 緩存未命中，提取字幕
        transcript = extract_video_transcript(video_id, target_language)
        if not transcript:
            return jsonify({
                'success': False,
                'error': '無法提取視頻字幕'
            }), 400
        
        print(f"成功提取 {len(transcript)} 個字幕片段")
        
        # 處理字幕並生成音頻（使用持久化存儲）
        audio_segments = process_video_transcript(transcript, target_language, video_id)
        if audio_segments is None:
            return jsonify({
                'success': False,
                'error': 'TTS服務不可用'
            }), 503
        if not audio_segments:
            # 如果完全失敗，返回錯誤
            return jsonify({
                'success': False,
                'error': '無法處理字幕數據'
            }), 400
        
        print(f"成功生成 {len(audio_segments)} 個音頻片段")
        
        # 保存到緩存
        save_to_cache(video_id, target_language, audio_segments, len(transcript))
        
        return jsonify({
            'success': True,
            'videoId': video_id,
            'targetLanguage': target_language,
            'audioSegments': audio_segments,
            'totalSegments': len(audio_segments),
            'fromCache': False
        })
        
    except Exception as e:
        print(f"處理視頻時出錯: {e}")
        return jsonify({
            'success': False,
            'error': f'服務器錯誤: {str(e)}'
        }), 500

@app.route('/health', methods=['GET'])
def health_check():
    """健康檢查端點"""
    return jsonify({
        'status': 'healthy',
        'tts_available': tts_client is not None
    })

@app.route('/', methods=['GET'])
def index():
    """根路徑"""
    return jsonify({
        'message': 'YouTube配音服務器運行中',
        'version': '1.0.0'
    })

if __name__ == '__main__':
    print("啟動YouTube配音服務器...")
    print("請確保已設置Google Cloud憑證")
    app.run(host='0.0.0.0', port=5000, debug=True)
