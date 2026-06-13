import os
import requests
import time
import sys

repo = "Qwen/Qwen2.5-0.5B-Instruct"
base_url = f"https://huggingface.co/{repo}/resolve/main"

files = [
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.json"
]

out_dir = r"d:\SANA_VoiceAssistant\sana\models\Qwen2.5-0.5B-Instruct"
os.makedirs(out_dir, exist_ok=True)

for file in files:
    url = f"{base_url}/{file}"
    out_path = os.path.join(out_dir, file)
    
    current_size = 0
    if os.path.exists(out_path):
        current_size = os.path.getsize(out_path)
        
    print(f"Downloading {file} (Current size: {current_size} bytes)", flush=True)
    
    while True:
        resume_header = {}
        mode = 'wb'
        if current_size > 0:
            resume_header = {'Range': f'bytes={current_size}-'}
            mode = 'ab'

        try:
            with requests.get(url, headers=resume_header, stream=True, timeout=15) as r:
                if r.status_code == 416:
                    print(f"\n{file} already fully downloaded.", flush=True)
                    break
                
                r.raise_for_status()
                
                if r.status_code == 200 and current_size > 0:
                    mode = 'wb'
                    current_size = 0
                
                with open(out_path, mode) as f:
                    for chunk in r.iter_content(chunk_size=1024*1024): 
                        if chunk:
                            f.write(chunk)
                            current_size += len(chunk)
            break
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 416:
                break
            else:
                time.sleep(2)
        except Exception as e:
            time.sleep(2)

print("Tokenizer files processed!", flush=True)
