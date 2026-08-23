from pathlib import Path
from TTS.api import TTS
import subprocess
import random
import json

BASE = Path(__file__).resolve().parent

SCRIPT_FILE = BASE / "script.txt"
SAMPLES = BASE / "samples"
BROLL = BASE / "broll"
OUT = BASE / "output"
OUT.mkdir(exist_ok=True)

SPEAKER = SAMPLES / "speaker.wav"

VOICE_WAV = OUT / "voice.wav"
FINAL_MP4 = OUT / "short.mp4"


def run(cmd):
    print("\n>>> " + " ".join(map(str, cmd)))
    subprocess.run(cmd, check=True)


def get_audio_duration_sec(wav_path: Path) -> float:
    # Use ffprobe to get audio duration
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        str(wav_path)
    ]
    out = subprocess.check_output(cmd).decode("utf-8")
    data = json.loads(out)
    return float(data["format"]["duration"])


def make_tts(text: str, out_wav: Path):
    if not SPEAKER.exists():
        raise FileNotFoundError(f"Missing speaker sample: {SPEAKER}")

    print("\n1) Generating voice (XTTS v2 on CPU)...")
    tts = TTS(model_name="tts_models/multilingual/multi-dataset/xtts_v2", progress_bar=False)
    tts.to("cpu")

    tts.tts_to_file(
        text=text,
        speaker_wav=str(SPEAKER),
        language="en",
        file_path=str(out_wav),
    )


def pick_broll() -> Path:
    if not BROLL.exists():
        raise FileNotFoundError(f"Missing folder: {BROLL} (create it and add some mp4 clips)")

    clips = list(BROLL.glob("*.mp4")) + list(BROLL.glob("*.mov")) + list(BROLL.glob("*.mkv"))
    if not clips:
        raise FileNotFoundError(f"No video files found in {BROLL}. Add mp4 vertical clips.")

    return random.choice(clips)


def make_video_from_broll(broll_clip: Path, audio_wav: Path, out_mp4: Path):
    duration = get_audio_duration_sec(audio_wav)
    print(f"\n2) Visual generation: Using B-roll clip: {broll_clip.name}")
    print(f"   Audio duration: {duration:.2f}s")

    # Make B-roll match vertical shorts format and trim/loop to audio duration
    # -stream_loop -1 repeats video infinitely
    run([
        "ffmpeg", "-y",
        "-stream_loop", "-1",
        "-i", str(broll_clip),
        "-i", str(audio_wav),
        "-t", str(duration),
        "-vf",
        "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        "-r", "30",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(out_mp4)
    ])


if __name__ == "__main__":
    if not SCRIPT_FILE.exists():
        raise FileNotFoundError(f"Missing {SCRIPT_FILE}. Create script.txt with your narration.")

    text = SCRIPT_FILE.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("script.txt is empty. Add narration text.")

    # 1) Voice
    make_tts(text, VOICE_WAV)

    # 2) Visuals (B-roll)
    clip = pick_broll()
    make_video_from_broll(clip, VOICE_WAV, FINAL_MP4)

    print("\n✅ DONE PIPELINE OUTPUT!")
    print(f"Voice: {VOICE_WAV}")
    print(f"Video: {FINAL_MP4}")
