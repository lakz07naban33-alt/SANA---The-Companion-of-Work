import os
os.environ["HF_HUB_ETAG_TIMEOUT"] = "60"
os.environ["HF_HUB_DOWNLOAD_TIMEOUT"] = "60"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["HF_HUB_DISABLE_SYMLINKS"] = "1"
os.environ["HF_HUB_DISABLE_XET"] = "1"

import asyncio
import queue
import threading
import time
import numpy as np
import sounddevice as sd
from transformers import pipeline

import config

class Ears:
    """
    Continuous mic capture -> Local Hugging Face Whisper ASR.
    Wake-word loop: listens for 'hey sana'; once heard, captures the next
    utterance and delivers it as a command via on_command callback.
    """

    def __init__(self, on_state, on_transcript, on_command):
        self.on_state = on_state            # async(state_str)
        self.on_transcript = on_transcript  # async(text)
        self.on_command = on_command        # async(text)

        self._loop = None
        self._running = False
        self._mode = "wake"                 # 'wake' | 'command'
        self._command_buffer = []
        self._stop_event = asyncio.Event()

        # Load local Whisper model
        print("[ears] Loading Whisper model (this may take a moment on first run)...")
        # openai/whisper-tiny.en is ~150MB and extremely fast locally on CPU
        self.asr_pipeline = pipeline(
            "automatic-speech-recognition", 
            model="openai/whisper-tiny.en"
        )
        print("[ears] Whisper model loaded successfully.")

    # ---------- Public API ----------
    async def run(self):
        self._loop = asyncio.get_running_loop()
        self._running = True
        await self.on_state("idle")
        await self._start_stream()

    async def stop(self):
        self._running = False
        self._stop_event.set()

    # ---------- Internals ----------
    async def _start_stream(self):
        audio_q = queue.Queue()

        def mic_callback(indata, frames, time_info, status):
            if status:
                pass
            audio_q.put(indata.copy())

        process_q = queue.Queue()

        def stream_thread():
            # Dynamic Voice Activity Detection (VAD) calibration
            print("[ears] Calibrating microphone... Please stay quiet for 1 second.")
            baseline = []
            for _ in range(10):
                try:
                    chunk = audio_q.get(timeout=1.0)
                    baseline.append(np.sqrt(np.mean(chunk**2)))
                except queue.Empty:
                    pass
            
            if baseline:
                avg_noise = np.mean(baseline)
                THRESHOLD = max(0.001, avg_noise * 4.0) # 4x noise floor
                print(f"[ears] Calibration done. Threshold: {THRESHOLD:.5f} (Noise: {avg_noise:.5f})")
            else:
                THRESHOLD = 0.005
                
            SILENCE_LIMIT = 1.0  # seconds of silence to consider speech ended
            
            is_speaking = False
            silence_timer = 0.0
            speech_buffer = []
            # Pre-roll to avoid cutting off the first syllable
            pre_roll = queue.Queue(maxsize=5) # 500ms pre-roll at 100ms blocks
            
            with sd.InputStream(
                samplerate=16000,
                channels=1,
                dtype="float32",
                callback=mic_callback,
                blocksize=int(16000 * 0.1), # 100ms blocks
            ):
                print("[ears] Local mic listening loop started.")
                while self._running:
                    try:
                        chunk = audio_q.get(timeout=0.2)
                        rms = np.sqrt(np.mean(chunk**2))
                        
                        if not is_speaking:
                            if pre_roll.full():
                                pre_roll.get()
                            pre_roll.put(chunk)
                            
                            if rms > THRESHOLD:
                                is_speaking = True
                                silence_timer = 0.0
                                speech_buffer = list(pre_roll.queue)
                                print("[ears] Speech detected...")
                        else:
                            speech_buffer.append(chunk)
                            if rms < THRESHOLD:
                                silence_timer += 0.1
                                if silence_timer > SILENCE_LIMIT:
                                    # Process speech block
                                    is_speaking = False
                                    audio_data = np.concatenate(speech_buffer).flatten()
                                    speech_buffer = []
                                    pre_roll.queue.clear()
                                    
                                    if len(audio_data) > 16000 * 0.5: # At least 0.5s
                                        # Send to ASR thread instead of running directly in audio stream thread
                                        process_q.put(audio_data)
                            else:
                                silence_timer = 0.0
                    except queue.Empty:
                        continue
                    except Exception as e:
                        print(f"[ears] stream error: {e}")
                        break

        def asr_thread():
            while self._running:
                try:
                    audio_data = process_q.get(timeout=0.5)
                    try:
                        result = self.asr_pipeline({"raw": audio_data, "sampling_rate": 16000})
                        text = result.get("text", "").strip()
                        if text:
                            if self._loop and self._loop.is_running():
                                asyncio.run_coroutine_threadsafe(
                                    self._handle_transcript(text, is_final=True), self._loop
                                )
                    except Exception as model_e:
                        print(f"[ears] ASR Error: {model_e}")
                except queue.Empty:
                    pass

        threading.Thread(target=stream_thread, daemon=True).start()
        threading.Thread(target=asr_thread, daemon=True).start()

        # Keep coroutine alive until stop
        try:
            await self._stop_event.wait()
        except asyncio.CancelledError:
            pass

    async def _handle_transcript(self, text: str, is_final: bool):
        lower = text.lower()
        cleaned = "".join(c for c in lower if c.isalnum() or c.isspace())

        if self._mode == "wake":
            # Send transcript to UI
            await self.on_transcript(text)
            if config.WAKE_WORD in cleaned or "hey sana" in cleaned or "sana" in cleaned:
                # Strip wake word if there's leftover text
                idx = lower.find("sana")
                leftover = text[idx + 4:].strip(" ,.!?")
                self._mode = "command"
                self._command_buffer = []
                await self.on_state("listening")
                
                if len(leftover) > 2:
                    # User said "hey sana what is the time" in one chunk
                    await self._finalize_command(leftover)
        else:
            # command capture mode
            await self.on_transcript(text)
            if is_final:
                self._command_buffer.append(text)
                full = " ".join(self._command_buffer).strip()
                if full:
                    await self._finalize_command(full)

    async def _finalize_command(self, text: str):
        self._mode = "wake"
        self._command_buffer = []
        await self.on_state("thinking")
        await self.on_command(text)
