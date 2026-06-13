# SANA — Setup Guide

SANA (Smart AI Networked Assistant) is a local desktop voice assistant with a 3D blue dot-sphere UI (à la Jarvis). She listens for the wake word **"Hey SANA"**, transcribes your speech with a local Hugging Face Whisper model, thinks with Groq's Llama-3.3-70B, and replies in a calm female voice via a local Hugging Face SpeechT5 model (with offline `pyttsx3` fallback).

---

## 1. Install Python 3.11

Download from <https://www.python.org/downloads/release/python-3119/>.
On install, **tick "Add python.exe to PATH"** (Windows) or use Homebrew on macOS:

```bash
brew install python@3.11
```

Verify:

```bash
python --version    # Python 3.11.x
```

## 2. Install VS Code

Download from <https://code.visualstudio.com>. Install the **Python** extension by Microsoft.

## 3. Open the project

Unzip `SANA_VoiceAssistant.zip`, then in VS Code:

```
File → Open Folder…  → select the sana/ folder
```

## 4. Install dependencies

Open VS Code's integrated terminal (``Ctrl+` ``) inside the `sana/` folder, then:

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### Platform notes
- **Windows**: `sounddevice` & `pygame` install from wheels — no extra steps.
- **macOS**: grant Terminal/VS Code microphone permission in *System Settings → Privacy & Security → Microphone*. If `pyaudio`-style errors appear, run `brew install portaudio` then `pip install --force-reinstall sounddevice`.
- **Linux**: `sudo apt install portaudio19-dev libasound2-dev espeak ffmpeg`.

## 5. Add your API keys

All keys live in **one file** — `config.py`. The repo ships with the keys you provided already filled in. To rotate them later, open `config.py` and replace the values:

```python
GROQ_API_KEY      = "..."
SERPER_API_KEY    = "..."
WEATHER_API_KEY   = "..."
CITY              = "Chennai"
WAKE_WORD         = "hey sana"
LLM_MODEL         = "llama-3.3-70b-versatile"
```

Where to get keys (all free tier):
- Groq: <https://console.groq.com>
- Serper: <https://serper.dev>
- OpenWeatherMap: <https://openweathermap.org/api>

## 6. Run SANA

```bash
python sana_main.py
```

The 3D sphere UI opens in your default browser. Wait for the green connection dot (top-right) and the spoken greeting *"SANA online."* Then just speak:

> "**Hey SANA**, what's the weather in Chennai?"
> "**Hey SANA**, open Chrome."
> "**Hey SANA**, search for latest AI news."
> "**Hey SANA**, what time is it?"
> "**Hey SANA**, set a reminder to drink water in 10 minutes."
> "**Hey SANA**, play."  /  "**Hey SANA**, next track."

## 7. Capabilities

| Capability            | Trigger phrase examples                       |
|-----------------------|-----------------------------------------------|
| Open app              | "open Chrome", "open Spotify", "open VS Code" |
| Web search            | "search latest AI news"                       |
| Weather               | "weather in Mumbai"                           |
| Time / date           | "what time is it", "what's today's date"      |
| Media control         | "play", "pause", "next track", "previous"     |
| Volume                | "volume up", "volume down"                    |
| Dictation             | "type Hello world"                            |
| Reminders             | "remind me to call mom in 5 minutes"          |
| General Q&A           | Anything else — answered by Llama-3.3-70B     |
| Context memory        | Last 10 messages remembered automatically     |

## 8. UI states (the ring around the sphere)

| Ring colour       | Meaning             |
|-------------------|---------------------|
| Grey (idle)       | Waiting for wake word |
| Blue (pulsing)    | Listening to you    |
| Amber (spinning)  | Thinking            |
| Green (pulsing)   | Speaking            |

## 9. Troubleshooting

- **No mic input** — check OS microphone permission for your terminal/VS Code.
- **Browser opens but stays "disconnected"** — make sure `python sana_main.py` is running; the WebSocket runs on `ws://localhost:8765`.
- **First run delay** — the Hugging Face Whisper and SpeechT5 models will download weights (~750MB total) the first time you run SANA, which might cause a delay in starting up and the first spoken response.
- **Speech generation fails** — SANA automatically falls back to offline `pyttsx3`.
- **Wake word not heard** — speak clearly and pause briefly after "Hey SANA"; you can also say everything in one breath, e.g. "Hey SANA what's the time".

Enjoy your personal Jarvis. 🛰️
