import numpy as np
from transformers import pipeline

print("Loading Whisper...")
asr_pipeline = pipeline("automatic-speech-recognition", model="openai/whisper-tiny.en")
print("Whisper loaded.")

# Create 1 second of dummy audio
audio_data = np.zeros(16000, dtype=np.float32)

print("Running Whisper on dummy audio...")
result = asr_pipeline({"raw": audio_data, "sampling_rate": 16000})
print("Result:", result)
print("Done.")
