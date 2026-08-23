import json
import requests
import time
import os

COMFY_URL = "http://127.0.0.1:8188"
PROMPT_FILE = "D:/AI/ai_shorts/wan2_pipeline/kandinsky5_api_prompt.json"
OUTPUT_DIR = "D:/StabilityMatrix-win-x64/Data/Images/Text2Img/video"
PREFIX = "Kandinsky5_"

NEW_PROMPT_TEXT = "cinematic abstract b-roll, soft motion, professional, no text"

# 1. Load API prompt
with open(PROMPT_FILE, "r", encoding="utf-8") as f:
    prompt = json.load(f)

# 2. Update POSITIVE prompt text (node key = '12:7')
prompt["12:7"]["inputs"]["text"] = NEW_PROMPT_TEXT

# 3. Send to ComfyUI (disable cache to avoid black frames)
payload = {
    "prompt": prompt,
    "client_id": "wan2_api_test",
    "disable_cache": True
}

r = requests.post(f"{COMFY_URL}/prompt", json=payload)
r.raise_for_status()

print("Prompt sent. Waiting for video...")

# 4. Wait for new video
existing = set(os.listdir(OUTPUT_DIR))

while True:
    time.sleep(1)
    current = set(os.listdir(OUTPUT_DIR))
    new_files = [
        f for f in (current - existing)
        if f.startswith(PREFIX) and f.endswith(".mp4")
    ]
    if new_files:
        print("Generated:", new_files[0])
        break
