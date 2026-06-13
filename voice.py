import io
import os
os.environ["HF_HUB_ETAG_TIMEOUT"] = "60"
os.environ["HF_HUB_DOWNLOAD_TIMEOUT"] = "60"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["HF_HUB_DISABLE_SYMLINKS"] = "1"
os.environ["HF_HUB_DISABLE_XET"] = "1"

import tempfile
import threading
import numpy as np
import torch
import soundfile as sf
from transformers import SpeechT5Processor, SpeechT5ForTextToSpeech, SpeechT5HifiGan
import config

class Voice:
    """Hugging Face SpeechT5 TTS with pyttsx3 offline fallback."""

    def __init__(self):
        self._lock = threading.Lock()
        self._pyttsx_engine = None
        self._pygame_ready = False
        
        # Hugging Face models (lazy loading)
        self._processor = None
        self._model = None
        self._vocoder = None
        self._speaker_embeddings = None

    def _ensure_hf_models(self):
        if self._processor is None:
            print("[voice] Loading SpeechT5 models... (This might take a moment on first run)")
            try:
                processor = SpeechT5Processor.from_pretrained("microsoft/speecht5_tts")
                model = SpeechT5ForTextToSpeech.from_pretrained("microsoft/speecht5_tts")
                vocoder = SpeechT5HifiGan.from_pretrained("microsoft/speecht5_hifigan")
                
                # Load speaker embedding (x-vector for voice characteristics)
                speaker_embeddings = self._load_speaker_embedding()
                
                # Only assign after everything succeeds
                self._processor = processor
                self._model = model
                self._vocoder = vocoder
                self._speaker_embeddings = speaker_embeddings
                print("[voice] SpeechT5 models loaded successfully.")
            except Exception as e:
                # Reset so next call retries from scratch
                self._processor = None
                self._model = None
                self._vocoder = None
                self._speaker_embeddings = None
                raise e

    def _load_speaker_embedding(self):
        """Download speaker xvector directly from HF Hub (avoids broken datasets library)."""
        cache_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".speaker_embedding.npy")
        
        if os.path.exists(cache_path):
            print("[voice] Loading cached speaker embedding...")
            return torch.tensor(np.load(cache_path)).unsqueeze(0)
        
        try:
            from huggingface_hub import hf_hub_download
            print("[voice] Downloading speaker embedding from HuggingFace Hub...")
            path = hf_hub_download(
                repo_id="Matthijs/cmu-arctic-xvectors",
                filename="default/validation/0000.parquet",
                repo_type="dataset",
                revision="refs/convert/parquet",
            )
            import pyarrow.parquet as pq
            table = pq.read_table(path)
            xvector = np.array(table.column("xvector")[7306].as_py(), dtype=np.float32)
            np.save(cache_path, xvector)
            print("[voice] Speaker embedding downloaded and cached.")
            return torch.tensor(xvector).unsqueeze(0)
        except Exception as e:
            print(f"[voice] Could not download xvector ({e}), using random embedding.")
            # Random embedding still produces intelligible (though generic) speech
            embedding = torch.randn(1, 512)
            return embedding

    # ---------- Hugging Face SpeechT5 ----------
    def _hf_tts(self, text: str) -> bytes:
        self._ensure_hf_models()
        
        inputs = self._processor(text=text, return_tensors="pt")
        
        # Generate speech
        speech = self._model.generate_speech(inputs["input_ids"], self._speaker_embeddings, vocoder=self._vocoder)
        
        # Convert generated speech to WAV bytes
        wav_io = io.BytesIO()
        sf.write(wav_io, speech.numpy(), samplerate=16000, format='WAV', subtype='PCM_16')
        wav_io.seek(0)
        return wav_io.read()

    def _play_audio_bytes(self, audio_bytes: bytes):
        import pygame
        if not self._pygame_ready:
            pygame.mixer.init(frequency=16000)
            self._pygame_ready = True
            
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
        tmp.write(audio_bytes)
        tmp.flush()
        tmp.close()
        try:
            pygame.mixer.music.load(tmp.name)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(20)
        finally:
            try:
                os.unlink(tmp.name)
            except Exception:
                pass

    # ---------- pyttsx3 fallback ----------
    def _ensure_pyttsx(self):
        if self._pyttsx_engine is None:
            import pyttsx3
            eng = pyttsx3.init()
            eng.setProperty("rate", 185)
            # Try to pick a female voice
            for v in eng.getProperty("voices"):
                name = (v.name or "").lower()
                if "female" in name or "zira" in name or "samantha" in name:
                    eng.setProperty("voice", v.id)
                    break
            self._pyttsx_engine = eng
        return self._pyttsx_engine

    def _pyttsx_speak(self, text: str):
        eng = self._ensure_pyttsx()
        eng.say(text)
        eng.runAndWait()

    # ---------- Public ----------
    def speak(self, text: str):
        if not text:
            return
        with self._lock:
            try:
                # Truncate text if it's too long, SpeechT5 has a limit (around 600 chars typically)
                # For a simple local assistant, we'll process up to ~500 chars per chunk if necessary,
                # but let's try the whole text first, truncating to safe limits.
                safe_text = text[:500] 
                audio = self._hf_tts(safe_text)
                self._play_audio_bytes(audio)
            except Exception as e:
                print(f"[voice] Hugging Face TTS failed ({e}); using pyttsx3 fallback.")
                try:
                    self._pyttsx_speak(text)
                except Exception as e2:
                    print(f"[voice] pyttsx3 also failed: {e2}")
