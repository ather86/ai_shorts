from pathlib import Path
from TTS.api import TTS
import subprocess

BASE = Path(__file__).resolve().parent

SCRIPT_FILE = BASE / "script.txt"
SAMPLES = BASE / "samples"
OUT = BASE / "output"
OUT.mkdir(exist_ok=True)

SPEAKER = SAMPLES / "speaker.wav"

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

def make_video(audio_wav: Path, out_mp4: Path):
    print("\n2) Creating video (1080x1920 black bg + voice)...")
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", "color=c=black:s=1080x1920:r=30",
        "-i", str(audio_wav),
        "-shortest",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        str(out_mp4)
    ]
    subprocess.run(cmd, check=True)

if __name__ == "__main__":
    if not SCRIPT_FILE.exists():
        raise FileNotFoundError(f"Missing {SCRIPT_FILE}. Create script.txt with your narration.")

    text = SCRIPT_FILE.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("script.txt is empty. Add narration text.")

    wav = OUT / "voice.wav"
    mp4 = OUT / "short.mp4"

    make_tts(text, wav)
    make_video(wav, mp4)

    print("\n✅ DONE!")
    print(f"Voice: {wav}")
    print(f"Video: {mp4}")
