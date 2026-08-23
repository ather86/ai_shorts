import json
import requests
import time
import os

COMFY_URL = "http://127.0.0.1:8188"
WORKFLOW_FILE = "D:/AI/ai_shorts/wan2_pipeline/video_kandinsky5_t2v.json"
OUTPUT_DIR = "D:/StabilityMatrix-win-x64/Data/Images/Text2Img/video"
PREFIX = "Kandinsky5_"

PROMPT_TEXT = "cinematic abstract b-roll, soft motion, professional, no text"

# 1. Load workflow
with open(WORKFLOW_FILE, "r", encoding="utf-8") as f:
    workflow = json.load(f)

# 2. Replace POSITIVE prompt (node id = 7)
for node in workflow["definitions"]["subgraphs"][0]["nodes"]:
    if node["id"] == 7:
        node["widgets_values"][0] = PROMPT_TEXT
        break

# 3. Send to ComfyUI (CORRECT FORMAT)
payload = {
    "prompt": workflow,
    "client_id": "wan2_test"
}

r = requests.post(
    f"{COMFY_URL}/prompt",
    json=payload
)
r.raise_for_status()

print("Prompt sent. Waiting for video...")

# 4. Wait for NEW video file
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
