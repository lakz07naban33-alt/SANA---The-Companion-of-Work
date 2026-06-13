import sys
import os

# Add sana path
sys.path.append("d:/SANA_VoiceAssistant/sana")

from memory import Memory
from brain import Brain

m = Memory()
b = Brain(m)
b._ensure_model()
print("Sending 'open chrome' to brain...")
raw = b._generate([
    {"role": "system", "content": "You are SANA, a voice-first AI desktop assistant. Be brief, calm, and direct.\n\nRULES:\n- Reply in at most 2 short spoken sentences. Never use bullet points or markdown.\n- When a tool is needed, output EXACTLY ONE line starting with \"ACTION:\" followed by JSON.\n- If no tool is needed, just reply directly in plain text.\n- Never say \"As an AI\". Address the user naturally.\n\nAVAILABLE TOOLS (use ACTION line exactly as shown):\n- Open an app:      ACTION: {\"tool\":\"open_app\",\"args\":{\"app_name\":\"chrome\"}}\n\nEXAMPLES:\nUser: hey open chrome\nSANA: ACTION: {\"tool\":\"open_app\",\"args\":{\"app_name\":\"chrome\"}}\n"},
    {"role": "user", "content": "open chrome"}
], max_new_tokens=120)

print(f"RAW OUTPUT:\n{repr(raw)}\n")

import re
import json

match = re.search(r"ACTION:\s*(\{.*\})", raw, re.IGNORECASE)
print("ORIGINAL REGEX MATCH:", match)
if match:
    print("ORIGINAL GROUP 1:", repr(match.group(1)))
    try:
        j = json.loads(match.group(1))
        print("JSON PARSED SUCCESSFULLY:", j)
    except Exception as e:
        print("JSON PARSE ERROR:", e)

match2 = re.search(r"ACTION:.*?(\{.*?\})", raw, re.IGNORECASE | re.DOTALL)
print("NEW REGEX MATCH:", match2)
if match2:
    print("NEW GROUP 1:", repr(match2.group(1)))
    try:
        j = json.loads(match2.group(1))
        print("JSON PARSED SUCCESSFULLY:", j)
    except Exception as e:
        print("JSON PARSE ERROR:", e)
