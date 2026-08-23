from pathlib import Path
from TTS.api import TTS
import subprocess
import random
import json
import datetime
import srt

# -------------------------
# Paths / folders
# -------------------------
BASE = Path(__file__).resolve().parent
SCRIPT_FILE = BASE / "script.txt"

SAMPLES = BASE / "samples"
BROLL = BASE / "broll"
OUT = BASE / "output"
OUT.mkdir(exist_ok=True)

SPEAKER = SAMPLES / "speaker.wav"

VOICE_WAV = OUT / "voice.wav"
RAW_MP4 = OUT / "raw.mp4"
SUBS_SRT = OUT / "subs.srt"
FINAL_MP4 = OUT / "short_final.mp4"

# -------------------------
# Helpers
# -------------------------
def run(cmd):
    print("\n>>> " + " ".join(map(str, cmd)))
    subprocess.run(cmd, check=True)

def get_duration_sec(media_path: Path) -> float:
    """Get duration of audio/video using ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        str(media_path)
    ]
    out = subprocess.check_output(cmd).decode("utf-8")
    data = json.loads(out)
    return float(data["format"]["duration"])

def pick_broll() -> Path:
    """Pick a random b-roll video from /broll folder."""
    if not BROLL.exists():
        raise FileNotFoundError(f"Missing folder: {BROLL} (create it and add mp4 clips)")
    clips = list(BROLL.glob("*.mp4")) + list(BROLL.glob("*.mov")) + list(BROLL.glob("*.mkv"))
    if not clips:
        raise FileNotFoundError(f"No clips found in {BROLL}. Add some mp4 vertical b-roll clips.")
    return random.choice(clips)

def ffmpeg_escape_sub_path(p: Path) -> str:
    """
    FFmpeg subtitles filter on Windows needs:
    - forward slashes
    - escaped drive colon (D\:/...)
    """
    s = str(p.resolve()).replace("\\", "/")
    s = s.replace(":/", "\\:/")  # escape drive colon
    return s

# -------------------------
# 1) TTS (XTTS v2)
# -------------------------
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

# -------------------------
# 2) Visual generation (B-roll)
# -------------------------
def make_video_from_broll(broll_clip: Path, audio_wav: Path, out_mp4: Path):
    duration = get_duration_sec(audio_wav)
    print(f"\n2) Visuals: Using B-roll clip: {broll_clip.name}")
    print(f"   Audio duration: {duration:.2f}s")

    run([
        "ffmpeg", "-y",
        "-stream_loop", "-1",
        "-i", str(broll_clip),
        "-i", str(audio_wav),
        "-t", str(duration),
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        "-r", "30",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(out_mp4)
    ])

# -------------------------
# 3) Subtitles with Faster-Whisper
# -------------------------
def generate_subtitles(audio_wav: Path, out_srt: Path, model_size="base"):
    print("\n3) Generating subtitles with Faster-Whisper...")
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device="cpu", compute_type="int8")

    segments, _info = model.transcribe(
        str(audio_wav),
        language="en",
        vad_filter=True
    )

    subs = []
    idx = 1
    for seg in segments:
        start = datetime.timedelta(seconds=float(seg.start))
        end = datetime.timedelta(seconds=float(seg.end))
        txt = seg.text.strip()

        if txt:
            subs.append(srt.Subtitle(index=idx, start=start, end=end, content=txt))
            idx += 1

    out_srt.write_text(srt.compose(subs), encoding="utf-8")
    print(f"   ✅ SRT saved: {out_srt}")

# -------------------------
# 4) Burn subtitles into video (Shorts-friendly style)
# -------------------------
def burn_subtitles(video_in: Path, srt_file: Path, video_out: Path):
    print("\n4) Burning subtitles into video...")

    srt_path = ffmpeg_escape_sub_path(srt_file)

    # Shorts-friendly readable captions:
    # - smaller font
    # - background box
    # - thin outline
    # - positioned above bottom UI
    style = (
        "FontName=Arial,"
        "FontSize= 16,"
        "PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,"
        "BorderStyle=3,"              # box style
        "BackColour=&H80000000,"      # semi-transparent black background
        "Outline=2,"
        "Shadow=0,"
        "Alignment=2,"
        "MarginV=140"
    )

    run([
        "ffmpeg", "-y",
        "-i", str(video_in),
        "-vf", f"subtitles='{srt_path}':force_style='{style}'",
        "-c:a", "copy",
        str(video_out)
    ])

# -------------------------
# MAIN
# -------------------------
if __name__ == "__main__":
    if not SCRIPT_FILE.exists():
        raise FileNotFoundError(f"Missing {SCRIPT_FILE}. Create script.txt with your narration.")

    text = SCRIPT_FILE.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("script.txt is empty. Add narration text.")

    # 1) Voice
    make_tts(text, VOICE_WAV)

    # 2) Visuals
    clip = pick_broll()
    make_video_from_broll(clip, VOICE_WAV, RAW_MP4)

    # 3) Subtitles
    generate_subtitles(VOICE_WAV, SUBS_SRT, model_size="base")

    # 4) Burn subtitles
    burn_subtitles(RAW_MP4, SUBS_SRT, FINAL_MP4)

    print("\n🎉 PIPELINE COMPLETE!")
    print(f"Voice:      {VOICE_WAV}")
    print(f"Raw Video:  {RAW_MP4}")
    print(f"Subtitles:  {SUBS_SRT}")
    print(f"Final MP4:  {FINAL_MP4}")
