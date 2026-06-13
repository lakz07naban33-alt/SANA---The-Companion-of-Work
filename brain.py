"""
SANA Brain — Local LLM via HuggingFace Transformers
Uses Qwen2.5-0.5B-Instruct for zero API limits.
Tool dispatch via JSON-intent parsing (no fragile OpenAI function-calling).
"""
import os
os.environ["HF_HUB_ETAG_TIMEOUT"] = "60"
os.environ["HF_HUB_DOWNLOAD_TIMEOUT"] = "60"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["HF_HUB_DISABLE_SYMLINKS"] = "1"
os.environ["HF_HUB_DISABLE_XET"] = "1"
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"

import json
import re
import threading

import config
import tools
from memory import Memory

# ──────────────────────────────────────────────
#  System prompt — tells the model how to call tools
# ──────────────────────────────────────────────
SYSTEM_PROMPT = """You are SANA, a voice-first AI desktop assistant. Be brief, calm, and direct.

RULES:
- Reply in at most 2 short spoken sentences. Never use bullet points or markdown.
- When a tool is needed, output EXACTLY ONE line starting with "ACTION:" followed by JSON.
- If no tool is needed, just reply directly in plain text.
- Never say "As an AI". Address the user naturally.

AVAILABLE TOOLS (use ACTION line exactly as shown):
- Open an app:      ACTION: {"tool":"open_app","args":{"app_name":"chrome"}}
- Web search:       ACTION: {"tool":"web_search","args":{"query":"latest AI news"}}
- Weather:          ACTION: {"tool":"get_weather","args":{"city":"Chennai"}}
- Current time:     ACTION: {"tool":"get_time","args":{}}
- Today's date:     ACTION: {"tool":"get_date","args":{}}
- Play/Pause media: ACTION: {"tool":"media_play_pause","args":{}}
- Next track:       ACTION: {"tool":"media_next","args":{}}
- Previous track:   ACTION: {"tool":"media_prev","args":{}}
- Volume up:        ACTION: {"tool":"volume_up","args":{}}
- Volume down:      ACTION: {"tool":"volume_down","args":{}}
- Type text:        ACTION: {"tool":"type_text","args":{"text":"hello world"}}
- Play on YouTube:  ACTION: {"tool":"play_youtube","args":{"query":"never gonna give you up"}}
- Set reminder:     ACTION: {"tool":"set_reminder","args":{"text":"drink water","minutes":10}}

EXAMPLES:
User: hey open chrome
SANA: ACTION: {"tool":"open_app","args":{"app_name":"chrome"}}

User: what time is it
SANA: ACTION: {"tool":"get_time","args":{}}

User: tell me a joke
SANA: Why don't scientists trust atoms? Because they make up everything.

User: weather in Mumbai
SANA: ACTION: {"tool":"get_weather","args":{"city":"Mumbai"}}
"""

# Tool function dispatch map
TOOL_FUNCS = {
    "open_app":        lambda args: tools.open_app(args.get("app_name", "")),
    "web_search":      lambda args: tools.web_search(args.get("query", "")),
    "get_weather":     lambda args: tools.get_weather(args.get("city")),
    "get_time":        lambda args: tools.get_time(),
    "get_date":        lambda args: tools.get_date(),
    "media_play_pause": lambda args: tools.media_play_pause(),
    "media_next":      lambda args: tools.media_next(),
    "media_prev":      lambda args: tools.media_prev(),
    "volume_up":       lambda args: tools.volume_up(),
    "volume_down":     lambda args: tools.volume_down(),
    "type_text":       lambda args: tools.type_text(args.get("text", "")),
    "play_youtube":    lambda args: tools.play_youtube(args.get("query", "")),
    "set_reminder":    lambda args: tools.set_reminder(
        args.get("text", ""), int(args.get("minutes", 0))
    ),
}


def _strip_markdown(text: str) -> str:
    text = re.sub(r"[*_`#>]+", "", text or "")
    text = re.sub(r"\n+", " ", text).strip()
    return text


def _parse_action(text: str):
    """
    Look for a line like:
        ACTION: {"tool": "open_app", "args": {"app_name": "chrome"}}
    Returns (tool_name, args_dict) or (None, None).
    """
    if "ACTION:" not in text.upper():
        return None, None
        
    start = text.find('{')
    end = text.rfind('}')
    
    if start != -1 and end != -1 and end > start:
        json_str = text[start:end+1]
        try:
            payload = json.loads(json_str)
            if "tool" in payload:
                return payload.get("tool"), payload.get("args", {})
        except Exception:
            pass
            
    return None, None


class Brain:
    """
    Local LLM brain using Qwen2.5-0.5B-Instruct.
    Model is lazy-loaded on first call so startup stays fast.
    """

    def __init__(self, memory: Memory):
        self.memory = memory
        self._pipe = None
        self._lock = threading.Lock()

    def _ensure_model(self):
        pass  # No local model to load

    def _generate(self, messages: list, max_new_tokens: int = 200) -> str:
        """Run the Groq API model and return its text output."""
        import requests
        
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {config.GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        data = {
            "model": getattr(config, "LLM_MODEL", "llama-3.3-70b-versatile"),
            "messages": messages,
            "max_tokens": max_new_tokens,
            "temperature": 0.35
        }
        
        response = requests.post(url, headers=headers, json=data, timeout=15)
        response.raise_for_status()
        
        return response.json()["choices"][0]["message"]["content"].strip()

    def think(self, user_text: str) -> str:
        """Process user input, execute any tool, and return spoken reply."""
        with self._lock:
            self._ensure_model()

        self.memory.add_user(user_text)

        # Build message list: system + rolling history
        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + list(
            self.memory.history
        )

        # ── First pass: let model decide tool or direct reply ──────────────
        try:
            raw = self._generate(messages, max_new_tokens=120)
        except Exception as e:
            reply = f"Sorry, my local brain hit an error: {e}"
            self.memory.add_assistant(reply)
            return reply

        tool_name, tool_args = _parse_action(raw)

        if tool_name and tool_name in TOOL_FUNCS:
            # Execute the tool
            try:
                tool_result = TOOL_FUNCS[tool_name](tool_args or {})
            except Exception as e:
                tool_result = f"Tool error: {e}"

            # ── Second pass: ask model to confirm in natural speech ─────────
            confirm_messages = messages + [
                {"role": "assistant", "content": raw},
                {
                    "role": "user",
                    "content": (
                        f"[Tool result: {tool_result}] "
                        "Now confirm what you just did in ONE short spoken sentence."
                    ),
                },
            ]
            try:
                reply = self._generate(confirm_messages, max_new_tokens=80)
                # Strip any stray ACTION lines from confirmation
                reply = re.sub(r"ACTION:.*", "", reply).strip()
            except Exception:
                reply = tool_result  # fall back to raw tool output

        else:
            # No tool needed — use the direct response
            reply = re.sub(r"ACTION:.*", "", raw).strip()

        reply = _strip_markdown(reply)
        if not reply:
            reply = "Done."

        self.memory.add_assistant(reply)
        return reply
