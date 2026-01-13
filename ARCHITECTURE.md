# System Architecture

## Overall Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                    YouTube Dubbing System                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌────────────────────┐   ┌──────────────────┐   ┌────────────────┐ │
│  │  Chrome Extension  │   │  Python Backend  │   │ Google Cloud   │ │
│  │                    │   │                  │   │                │ │
│  │  ┌─────────────┐   │   │ ┌──────────────┐ │   │ ┌────────────┐ │ │
│  │  │   Popup UI  │   │   │ │ Flask Server │ │   │ │   TTS      │ │ │
│  │  │             │   │   │ │              │ │   │ │  Service   │ │ │
│  │  │ - Language  │   │   │ │ - Subtitle   │ │   │ │            │ │ │
│  │  │   Selection │   │   │ │   Extraction │ │   │ │ - Speech   │ │ │
│  │  │ - Control   │   │   │ │ - Audio      │ │   │ │   Synthesis│ │ │
│  │  │   Buttons   │   │   │ │   Generation │ │   │ │ - Multi-   │ │ │
│  │  └─────────────┘   │   │ │ - API        │ │   │ │   language │ │ │
│  │                    │   │ │   Endpoints  │ │   │ └────────────┘ │ │
│  │  ┌─────────────┐   │   │ └──────────────┘ │   │                │ │
│  │  │ Content     │   │   │                  │   │                │ │
│  │  │ Script      │   │   │ ┌──────────────┐ │   │                │ │
│  │  │             │   │   │ │YouTube API   │ │   │                │ │
│  │  │ - Video     │   │   │ │              │ │   │                │ │
│  │  │   Listening │   │   │ │ - Subtitle   │ │   │                │ │
│  │  │ - Audio     │   │   │ │   Extraction │ │   │                │ │
│  │  │   Sync      │   │   │ │ - Multi-     │ │   │                │ │
│  │  │ - Playback  │   │   │ │   language   │ │   │                │ │
│  │  │   Control   │   │   │ │ - Translation│ │   │                │ │
│  │  └─────────────┘   │   │ └──────────────┘ │   │                │ │
│  └────────────────────┘   └──────────────────┘   └────────────────┘ │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

## Data Flow

### Streaming Process Flow (Primary Method)

```
1. User Action (Select language and click start)
   ↓
2. Popup UI (Language Selection)
   ↓
3. Content Script (Get Video ID)
   ↓
4. Send request to /process-video-stream
   ↓
5. Python Server checks cache
   ├─ Cache hit → Stream return from cache
   └─ Cache miss ↓
6. YouTube Transcript API (Extract Subtitles)
   ↓
7. If no target language subtitles → googletrans auto-translate
   ↓
8. Process segment by segment (loop):
   ├─ Google Cloud TTS (Generate audio segment)
   ├─ Save to local cache
   ├─ Stream return immediately (NDJSON format)
   └─ Send progress update
   ↓
9. Content Script receives segments in real-time
   ├─ Add to playable queue
   ├─ Sync with video playback time
   └─ Replace original subtitles
   ↓
10. User hears dubbing in real-time (no need to wait for all to complete)
```

### Batch Process Flow (Alternative Method)

```
1-4. Same as above
   ↓
5. Send request to /process-video
   ↓
6-7. Same as above (Extract and translate subtitles)
   ↓
8. Generate all audio segments in batch
   ↓
9. Return complete result at once
   ↓
10. Content Script receives and plays
```

## Component Description

### Chrome Extension Components

#### manifest.json
- Defines extension permissions and configuration
- Specifies content scripts and background scripts
- Sets host permissions

#### popup.html/js
- User interface
- Language selection dropdown
- Start/Stop dubbing buttons
- Status display

#### content.js
- Runs on YouTube pages
- **Streaming**:
  - Uses Fetch API's ReadableStream to read NDJSON formatted responses
  - Real-time parsing and processing of audio segments
  - Supports canceling stream reading
- **Audio Management**:
  - Listens to video playback events (timeupdate, play, pause)
  - Intelligent audio queue system for seamless playback
  - Detects manual seeks and automatically resets audio state
  - Dynamically adjusts playback rate to maintain synchronization
- **Subtitle Replacement**:
  - Uses MutationObserver to listen for subtitle container changes
  - Real-time replacement of original subtitles with translated text
  - Periodic subtitle synchronization check (500ms interval)
- **Communicates with backend server**: Receives real-time audio data via streaming API

#### background.js
- Background service worker
- Manages extension state
- Handles tab update events

### Python Backend Components

#### server.py
- Flask web server
- Handles Chrome extension requests
- Coordinates subtitle extraction, translation, and TTS generation

#### Main API Endpoints
- `/process-video`: Batch processing endpoint
  - Extracts all subtitles at once
  - Generates all audio segments in batch
  - Returns complete audio segment list
  - Supports cache checking and loading

- `/process-video-stream`: Streaming processing endpoint (Recommended)
  - Uses Flask's `stream_with_context` for streaming responses
  - NDJSON (Newline Delimited JSON) format output
  - Segment-by-segment generation and real-time return
  - Sends real-time progress updates (progress events)
  - Supports cached streaming return
  - Error handling: Individual segment failures don't interrupt the entire process

- `/health`: Health check endpoint
  - Returns service status
  - Checks TTS client availability

- `/`: Root path information endpoint
  - Returns service version information

### External Services

#### YouTube Transcript API
- Extracts YouTube video subtitles
- Supports multiple languages
- Automatic and manual subtitles
- If target language subtitles are unavailable, attempts to extract other available languages

#### Google Translate (googletrans)
- Auto-translates subtitle text
- Supports long text chunked translation (handles 5000 character limit)
- Translates non-target language subtitles to target language

#### Google Cloud Text-to-Speech
- High-quality speech synthesis
- Supports multiple languages and voices
- Multiple audio format outputs

## Technical Features

### Frontend Technology
- Chrome Extension Manifest V3
- Native JavaScript (no framework dependencies)
- Responsive UI design
- Cross-origin request handling

### Backend Technology
- Python Flask framework
- RESTful API design
- Asynchronous processing support
- Error handling mechanisms

### Integration Technology
- **CORS cross-origin support**: Allows Chrome extension to access local server
- **Base64 audio encoding**: Audio data encoded in Base64 format for transmission
- **NDJSON streaming format**: Uses newline-delimited JSON format for streaming responses
- **ReadableStream API**: Frontend uses stream reading to process real-time data
- **Real-time audio synchronization**:
  - Precise synchronization based on video timestamps
  - Manual seek detection and automatic adjustment
  - Dynamic playback rate adjustment (up to 1.5x) to compensate for delays
- **MutationObserver**: Monitors DOM changes for real-time subtitle replacement
- **Multi-language support**: Automatically detects, extracts, and translates multiple language subtitles

## Security Considerations

- Secure storage of service account keys
- HTTPS communication (production environment)
- Input validation and sanitization
- Error message filtering

## Performance Optimization

- **Streaming processing**:
  - No need to wait for all audio generation to complete before playback starts
  - Segment-by-segment generation and return for smoother user experience
  - Reduces memory usage (no need to load all audio data simultaneously)
- **Local audio caching mechanism**:
  - Generated audio files are persisted locally
  - Same video and language configuration requires no regeneration
  - Significantly improves response times (especially on cache hits)
  - Cache structure: `audio_cache/{video_id}/{target_language}/`
- **Intelligent subtitle processing**:
  - Prioritizes target language original subtitles (no translation needed)
  - Only translates when necessary (reduces API calls)
  - Long text chunked translation handling (avoids API limitations)
- **Asynchronous processing**: Translation and TTS generation support asynchronous operations
- **Resource cleanup**: Automatically cleans up audio queues and listeners when dubbing stops

## Scalability

- Modular design
- Easy to add new languages
- Configurable voice parameters
- Support for custom TTS services

