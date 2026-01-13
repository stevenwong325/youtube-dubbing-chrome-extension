# Quick Start Guide

## 🚀 5-Minute Quick Setup

### Step 1: Install Python Dependencies
```bash
pip install -r requirements.txt
```

### Step 2: Set Up Google Cloud Credentials
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project and enable Text-to-Speech API
3. Create a service account and download the JSON key file
4. Set the environment variable:
   ```bash
   export GOOGLE_APPLICATION_CREDENTIALS="/path/to/your/key.json"
   ```

### Step 3: Start the Server
```bash
./start_server.sh
```
or
```bash
python server.py
```

### Step 4: Install Chrome Extension
1. Open `chrome://extensions/`
2. Enable "Developer mode"
3. Click "Load unpacked"
4. Select this project directory

### Step 5: Test the Functionality
1. Navigate to any YouTube video page
2. Click the extension icon
3. Select a language and click "Start Dubbing"
4. Play the video and enjoy the dubbing!

**Tip**: After the first audio generation, the system will cache the audio locally. When watching the same video next time, it will use the cache directly without regenerating, resulting in faster response times!

## 🔧 Troubleshooting

### Server Won't Start
- Check Python version (requires 3.8+)
- Ensure all dependencies are installed
- Check if port 5000 is already in use

### TTS Service Failure
- Verify Google Cloud credentials are correct
- Check API quota and billing settings
- Ensure network connection is normal

### Extension Not Working
- Check if the server is running
- Confirm you're using it on a YouTube video page
- Check browser console for error messages

## 📞 Need Help?

See the full [README.md](README.md) for detailed instructions.

