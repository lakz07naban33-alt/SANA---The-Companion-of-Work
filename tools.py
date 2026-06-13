import os
import sys
import subprocess
import shutil
import datetime
import threading
import time
import platform
import requests
import schedule

import config

# ---------------- APP LAUNCHER ----------------

# Common aliases mapped to platform-specific commands
_APP_ALIASES = {
    "chrome": {
        "win": ["start", "chrome"],
        "darwin": ["open", "-a", "Google Chrome"],
        "linux": ["google-chrome"],
    },
    "firefox": {
        "win": ["start", "firefox"],
        "darwin": ["open", "-a", "Firefox"],
        "linux": ["firefox"],
    },
    "notepad": {
        "win": ["notepad"],
        "darwin": ["open", "-a", "TextEdit"],
        "linux": ["gedit"],
    },
    "spotify": {
        "win": ["start", "spotify"],
        "darwin": ["open", "-a", "Spotify"],
        "linux": ["spotify"],
    },
    "calculator": {
        "win": ["calc"],
        "darwin": ["open", "-a", "Calculator"],
        "linux": ["gnome-calculator"],
    },
    "vscode": {
        "win": ["code"],
        "darwin": ["open", "-a", "Visual Studio Code"],
        "linux": ["code"],
    },
    "terminal": {
        "win": ["start", "cmd"],
        "darwin": ["open", "-a", "Terminal"],
        "linux": ["gnome-terminal"],
    },
    "file explorer": {
        "win": ["explorer"],
        "darwin": ["open", "."],
        "linux": ["xdg-open", "."],
    },
}


def _platform_key():
    s = sys.platform
    if s.startswith("win"):
        return "win"
    if s == "darwin":
        return "darwin"
    return "linux"


def open_app(app_name: str) -> str:
    """Open a local desktop application by friendly name."""
    if not app_name:
        return "Tell me which app to open."

    key = app_name.strip().lower()
    plat = _platform_key()

    # Direct alias
    if key in _APP_ALIASES:
        cmd = _APP_ALIASES[key][plat]
        try:
            if plat == "win":
                subprocess.Popen(" ".join(cmd), shell=True)
            else:
                subprocess.Popen(cmd)
            return f"Opening {app_name}."
        except Exception as e:
            return f"Could not open {app_name}: {e}"

    # Fallback — try direct binary
    binary = shutil.which(key)
    if binary:
        try:
            subprocess.Popen([binary])
            return f"Opening {app_name}."
        except Exception as e:
            return f"Could not open {app_name}: {e}"

    # Windows shell fallback
    if plat == "win":
        try:
            subprocess.Popen(f"start {key}", shell=True)
            return f"Opening {app_name}."
        except Exception as e:
            return f"Could not open {app_name}: {e}"

    return f"I could not find {app_name} on this system."


# ---------------- WEB SEARCH ----------------

def web_search(query: str) -> str:
    """Search the web via Serper.dev and return a concise summary."""
    if not query:
        return "What should I search for?"
    try:
        r = requests.post(
            "https://google.serper.dev/search",
            headers={
                "X-API-KEY": config.SERPER_API_KEY,
                "Content-Type": "application/json",
            },
            json={"q": query, "num": 5},
            timeout=10,
        )
        data = r.json()
    except Exception as e:
        return f"Search failed: {e}"

    # Prefer answer box / knowledge graph
    if "answerBox" in data:
        ab = data["answerBox"]
        return ab.get("answer") or ab.get("snippet") or ab.get("title", "")
    if "knowledgeGraph" in data:
        kg = data["knowledgeGraph"]
        return kg.get("description") or kg.get("title", "")

    organic = data.get("organic", [])
    if organic:
        top = organic[0]
        return f"{top.get('title', '')}. {top.get('snippet', '')}"
    return "I found no useful results."


# ---------------- WEATHER ----------------

def get_weather(city: str = None) -> str:
    city = (city or config.CITY).strip()
    try:
        r = requests.get(
            "https://api.openweathermap.org/data/2.5/weather",
            params={
                "q": city,
                "appid": config.WEATHER_API_KEY,
                "units": "metric",
            },
            timeout=10,
        )
        d = r.json()
        if str(d.get("cod")) != "200":
            return f"I could not get weather for {city}."
        temp = round(d["main"]["temp"])
        desc = d["weather"][0]["description"]
        return f"It's {temp} degrees Celsius in {city} with {desc}."
    except Exception as e:
        return f"Weather lookup failed: {e}"


# ---------------- TIME & DATE ----------------

def get_time() -> str:
    return datetime.datetime.now().strftime("It's %I:%M %p.")


def get_date() -> str:
    return datetime.datetime.now().strftime("Today is %A, %B %d, %Y.")


# ---------------- MEDIA CONTROL ----------------

def media_play_pause() -> str:
    try:
        import pyautogui
        pyautogui.press("playpause")
        return "Toggled playback."
    except Exception as e:
        return f"Media control failed: {e}"


def media_next() -> str:
    try:
        import pyautogui
        pyautogui.press("nexttrack")
        return "Skipped to next track."
    except Exception as e:
        return f"Media control failed: {e}"


def media_prev() -> str:
    try:
        import pyautogui
        pyautogui.press("prevtrack")
        return "Went to previous track."
    except Exception as e:
        return f"Media control failed: {e}"


def volume_up() -> str:
    try:
        import pyautogui
        for _ in range(5):
            pyautogui.press("volumeup")
        return "Volume up."
    except Exception as e:
        return f"Volume control failed: {e}"


def volume_down() -> str:
    try:
        import pyautogui
        for _ in range(5):
            pyautogui.press("volumedown")
        return "Volume down."
    except Exception as e:
        return f"Volume control failed: {e}"


# ---------------- TYPE TEXT ----------------

def type_text(text: str) -> str:
    if not text:
        return "Tell me what to type."
    try:
        import pyautogui
        time.sleep(0.5)
        pyautogui.typewrite(text, interval=0.02)
        return "Typed it."
    except Exception as e:
        return f"Typing failed: {e}"


# ---------------- REMINDERS ----------------

_reminders_started = False


def _reminder_loop():
    while True:
        schedule.run_pending()
        time.sleep(1)


def _ensure_loop():
    global _reminders_started
    if not _reminders_started:
        t = threading.Thread(target=_reminder_loop, daemon=True)
        t.start()
        _reminders_started = True


_reminder_callback = None


def set_reminder_callback(cb):
    """Called by sana_main to deliver reminders via TTS + UI."""
    global _reminder_callback
    _reminder_callback = cb


def set_reminder(text: str, minutes: int) -> str:
    if minutes <= 0:
        return "Give me a positive number of minutes."
    _ensure_loop()

    def fire(message=text):
        if _reminder_callback:
            _reminder_callback(f"Reminder: {message}")
        return schedule.CancelJob

    schedule.every(minutes).minutes.do(fire).tag("reminder")
    return f"Reminder set for {minutes} minutes from now."


# ---------------- YOUTUBE ----------------

def play_youtube(query: str) -> str:
    if not query:
        return "What should I play on YouTube?"
    try:
        import urllib.request
        import urllib.parse
        import re
        import webbrowser
        encoded = urllib.parse.urlencode({"search_query": query})
        html = urllib.request.urlopen("https://www.youtube.com/results?" + encoded)
        video_ids = re.findall(r"watch\?v=(\S{11})", html.read().decode())
        if video_ids:
            url = "https://www.youtube.com/watch?v=" + video_ids[0]
            webbrowser.open(url)
            return f"Playing {query} on YouTube."
        else:
            webbrowser.open("https://www.youtube.com/results?" + encoded)
            return f"Searching YouTube for {query}."
    except Exception as e:
        return f"Failed to play on YouTube: {e}"
