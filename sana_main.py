"""
SANA — Smart AI Networked Assistant
Main entry point: starts WebSocket bridge, opens 3D sphere UI in browser,
runs continuous Deepgram STT with wake-word detection, routes commands
through Groq LLM brain with tool-calling, speaks responses via ElevenLabs.
"""
import os
os.environ["HF_HUB_ETAG_TIMEOUT"] = "60"
os.environ["HF_HUB_DOWNLOAD_TIMEOUT"] = "60"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["HF_HUB_DISABLE_SYMLINKS"] = "1"
os.environ["HF_HUB_DISABLE_XET"] = "1"

import asyncio
import json
import threading
import warnings

# Suppress all library warnings
warnings.filterwarnings("ignore")

import transformers
transformers.logging.set_verbosity_error()

# Import HF pipelines first to prevent PyTorch/PyArrow DLL collisions on Windows
from voice import Voice
from ears import Ears

import websockets

import config
import ui
from memory import Memory
from brain import Brain
import tools


class Sana:
    def __init__(self):
        self.memory = Memory(max_messages=10)
        self.brain = Brain(self.memory)
        self.voice = Voice()
        self.clients = set()
        self.loop = None
        self.ears = None

    # ---------- WebSocket bridge ----------
    async def _ws_handler(self, websocket):
        self.clients.add(websocket)
        try:
            await self._send_to_clients({"type": "ready"})
            async for raw in websocket:
                try:
                    msg = json.loads(raw)
                    if msg.get("type") == "command" and msg.get("text", "").strip():
                        asyncio.ensure_future(self.on_command(msg["text"].strip()))
                except Exception:
                    pass
        finally:
            self.clients.discard(websocket)

    async def _send_to_clients(self, payload: dict):
        if not self.clients:
            return
        msg = json.dumps(payload)
        dead = []
        for c in list(self.clients):
            try:
                await c.send(msg)
            except Exception:
                dead.append(c)
        for d in dead:
            self.clients.discard(d)

    # ---------- Callbacks for Ears ----------
    async def on_state(self, state: str):
        await self._send_to_clients({"type": "state", "state": state})

    async def on_transcript(self, text: str):
        await self._send_to_clients({"type": "transcript", "text": text})

    async def on_command(self, text: str):
        await self._send_to_clients({"type": "command", "text": text})

        # Run LLM in a thread so we don't block the asyncio loop
        reply = await asyncio.to_thread(self.brain.think, text)

        await self._send_to_clients({"type": "reply", "text": reply})
        await self._send_to_clients({"type": "state", "state": "speaking"})

        # Speak in a thread
        await asyncio.to_thread(self.voice.speak, reply)

        await self._send_to_clients({"type": "state", "state": "idle"})

    # ---------- Reminder bridge ----------
    def _reminder_fired(self, message: str):
        async def _push():
            await self._send_to_clients({"type": "reply", "text": message})
            await self._send_to_clients({"type": "state", "state": "speaking"})
            await asyncio.to_thread(self.voice.speak, message)
            await self._send_to_clients({"type": "state", "state": "idle"})
        if self.loop:
            asyncio.run_coroutine_threadsafe(_push(), self.loop)

    # ---------- Lifecycle ----------
    async def run(self):
        self.loop = asyncio.get_running_loop()
        tools.set_reminder_callback(self._reminder_fired)

        server = await websockets.serve(self._ws_handler, config.WS_HOST, config.WS_PORT)
        print(f"[sana] WebSocket bridge on ws://{config.WS_HOST}:{config.WS_PORT}")

        # Open the sphere UI in browser
        url = ui.open_sphere_ui()
        print(f"[sana] UI opened at {url}")

        # Give the browser a moment to connect
        await asyncio.sleep(1.0)
        await self._send_to_clients({
            "type": "reply",
            "text": "SANA online. Say 'Hey SANA' to begin.",
        })

        # Greet
        await asyncio.to_thread(self.voice.speak, "SANA online. Say hey SANA to begin.")

        # Start ears (blocks until stop)
        self.ears = Ears(self.on_state, self.on_transcript, self.on_command)
        try:
            await self.ears.run()
        finally:
            server.close()
            await server.wait_closed()


def main():
    sana = Sana()
    try:
        asyncio.run(sana.run())
    except KeyboardInterrupt:
        print("\n[sana] Shutting down.")


if __name__ == "__main__":
    main()
