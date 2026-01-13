# YouTube Dubbing Chrome Extension

[中文文檔](README_CH.md) | English

A Chrome extension that provides multilingual dubbing functionality for YouTube videos. It uses youtube-transcript-api to extract video subtitles and Google Cloud Text-to-Speech API to generate audio in target languages.

## Features

- 🎬 Automatic YouTube video subtitle extraction
- 🌍 Support for multiple languages (Chinese, English, Japanese, Korean, etc.)
- 🔄 Auto-translation: Automatically extracts and translates subtitles when target language subtitles are not available
- 🔊 High-quality speech synthesis using Google Cloud TTS
- ⏯️ Audio playback synchronized with video playback
- 📝 Real-time subtitle replacement: Automatically replaces original YouTube subtitles with translated text
- 🚀 Streaming processing: Audio segments are generated and returned in real-time, no need to wait for all segments to complete
- 📊 Real-time progress display: Shows dubbing processing progress with timestamps
- 🎛️ Simple and user-friendly interface
- 💾 Local audio caching: Generated audio is cached locally, no need to regenerate the same audio again

## Installation Instructions

### 1. Prerequisites

#### Install Python Dependencies
```bash
pip install -r requirements.txt
```

#### Set Up Google Cloud Credentials
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing project
3. Enable the Text-to-Speech API
4. Create a service account and download the JSON key file
5. Set the key file path to an environment variable:
   
   Method 1: Using environment variable
   ```bash
   export GOOGLE_APPLICATION_CREDENTIALS="/path/to/your/service-account-key.json"
   ```
   
   Method 2: Create a `.env` file (Recommended)
   
   Create a `.env` file in the project root directory with the following content:
   ```bash
   GOOGLE_APPLICATION_CREDENTIALS="/path/to/your/service-account-key.json"
   ```

### 2. Start the Backend Server

```bash
python server.py
```

The server will run on `http://localhost:5000`.

### 3. Install the Chrome Extension

1. Open Chrome browser
2. Go to `chrome://extensions/`
3. Enable "Developer mode"
4. Click "Load unpacked"
5. Select this project directory
6. The extension will be installed and displayed in the extensions list

## Usage

1. Navigate to any YouTube video page
2. Click the extension icon in the browser toolbar
3. Select the target language
4. Click "Start Dubbing"
5. The system will automatically:
   - Extract video subtitles (auto-translate if target language subtitles are not available)
   - Stream generate dubbing audio (segments become available progressively, no need to wait for all to complete)
   - Display processing progress (timestamp progress)
6. Play the video, and the dubbing will automatically play in sync
7. Original subtitles will be automatically replaced with translated text

## Supported Languages

- Chinese (Simplified) - zh-CN
- Chinese (Traditional) - zh-TW
- Chinese (Cantonese) - yue
- English - en
- Japanese - ja
- Korean - ko
- Spanish - es
- French - fr
- German - de

## Project Structure

```
dubbing-chrome-extension/
├── manifest.json          # Chrome extension configuration file
├── popup.html             # Popup window HTML
├── popup.js               # Popup window JavaScript
├── content.js             # Content script
├── background.js          # Background script
├── styles.css             # Style file
├── server.py              # Python backend server
├── requirements.txt       # Python dependencies
├── env_example.txt        # Environment variables example
└── README.md              # Documentation
```

## Technical Architecture

### Frontend (Chrome Extension)
- **manifest.json**: Defines extension permissions and configuration
- **popup.html/js**: User interface and language selection
- **content.js**: Runs on YouTube pages
  - Streaming: Uses ReadableStream to read NDJSON formatted stream data
  - Audio queue: Intelligent audio queue management for seamless playback
  - Dynamic synchronization: Detects manual seeks and automatically adjusts audio playback
  - Subtitle replacement: Uses MutationObserver to replace original YouTube subtitles in real-time
  - Handles video playback and audio synchronization
- **background.js**: Background service, manages extension state

### Backend (Python Server)
- **Flask**: Web framework
- **youtube-transcript-api**: Extracts YouTube subtitles
- **googletrans**: Auto-translates subtitles when original video doesn't have target language subtitles
- **Google Cloud TTS**: Text-to-speech service
- **CORS**: Handles cross-origin requests
- **Local Caching**: Audio files are cached locally for faster response times and reduced API calls
- **Streaming API**: `/process-video-stream` endpoint supports NDJSON format streaming responses for real-time segment-by-segment generation and return

## Troubleshooting

### Common Issues

1. **Unable to Extract Subtitles**
   - Ensure the video has subtitles available
   - Check network connection
   - Some videos may not have public subtitles

2. **TTS Service Failure**
   - Check Google Cloud credentials setup
   - Ensure Text-to-Speech API is enabled
   - Check service account permissions

3. **Audio Out of Sync**
   - Refresh the page to restart
   - Check video playback status
   - Ensure the backend server is running

### Debug Mode

Add the debug parameter when starting the server:
```bash
python server.py --debug
```

## Development Notes

### Adding New Language Support

1. Add language mapping in `LANGUAGE_MAP` in `server.py`
2. Add new language option in `popup.html` language dropdown
3. Ensure Google Cloud TTS supports the language

### Customize Voice Parameters

Modify the `text_to_speech` function in `server.py`:
- Change voice name (Wavenet-A, Wavenet-B, etc.)
- Adjust voice gender
- Modify audio encoding format

## License

MIT License

## Contributing

Issues and Pull Requests are welcome!

## Notes

- This extension is for learning and research purposes only
- Please comply with YouTube's terms of service
- Google Cloud TTS service may incur charges
- Some videos may not be processable due to copyright restrictions

