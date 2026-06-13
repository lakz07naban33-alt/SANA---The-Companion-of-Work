# SANA — Smart AI Networked Assistant

A local, voice-first AI desktop assistant with a Jarvis-style 3D blue dot-sphere UI.

- Brain: **Groq Llama-3.3-70B** with tool calling
- Ears: **Hugging Face Whisper** local STT + "Hey SANA" wake word
- Voice: **Hugging Face SpeechT5** local TTS (pyttsx3 offline fallback)
- Tools: open apps, web search (Serper), weather (OpenWeatherMap), time/date, media control, reminders, dictation
- UI: Three.js sphere of 1400+ glowing dots, status ring, live transcript & reply

See `SETUP.md` for full installation steps. The only file you ever edit is `config.py`.

```bash
pip install -r requirements.txt
python sana_main.py
```



