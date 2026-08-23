from pathlib import Path
from TTS.api import TTS
import subprocess
import random
import json
import datetime
import srt
import textwrap

# -------------------------
# Paths / folders
# -------------------------
BASE = Path(__file__).resolve().parent
SCRIPT_FILE = BASE / "script.txt"

SAMPLES = BASE / "samples"
BROLL = BASE / "broll"
MUSIC = BASE / "music"   # <-- add bg music mp3 files here
OUT = BASE / "output"
OUT.mkdir(exist_ok=True)

SPEAKER = SAMPLES / "speaker.wav"

VOICE_WAV = OUT / "voice.wav"
RAW_MP4 = OUT / "raw.mp4"
SUBS_SRT = OUT / "subs.srt"
FINAL_MP4 = OUT / "short_final.mp4"

# -------------------------
# Config (edit anytime)
# -------------------------
VIDEO_W, VIDEO_H = 1080, 1920
FPS = 30

TITLE_ENABLED = True
WATERMARK_ENABLED = True
MUSIC_ENABLED = True

# Subtitle style
SUB_FONT_SIZE = 36
SUB_MARGIN_V = 140

# Music volume (0.0 - 1.0)
MUSIC_VOLUME = 0.12  # 12% volume (good under voice)

# Watermark text
WATERMARK_TEXT = "Ather | Elena AI"
WATERMARK_FONT_SIZE = 28

# -------------------------
# Helpers
# -------------------------
def run(cmd):
    print("\n>>> " + " ".join(map(str, cmd)))
    subprocess.run(cmd, check=True)

def get_duration_sec(media_path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        str(media_path)
    ]
    out = subprocess.check_output(cmd).decode("utf-8")
    data = json.loads(out)
    return float(data["format"]["duration"])

def pick_file(folder: Path, exts: tuple[str, ...]) -> Path:
    if not folder.exists():
        raise FileNotFoundError(f"Missing folder: {folder}")
    files = []
    for e in exts:
        files += list(folder.glob(f"*{e}"))
    if not files:
        raise FileNotFoundError(f"No files found in {folder} with exts {exts}")
    return random.choice(files)

def pick_broll() -> Path:
    return pick_file(BROLL, (".mp4", ".mov", ".mkv"))

def pick_music() -> Path:
    return pick_file(MUSIC, (".mp3", ".wav", ".m4a"))

def ffmpeg_escape_path(p: Path) -> str:
    # Works for subtitles and general ffmpeg filter usage
    s = str(p.resolve()).replace("\\", "/")
    s = s.replace(":/", "\\:/")  # escape drive colon for ffmpeg filters
    return s

def safe_drawtext(s: str) -> str:
    """
    Make text safe for ffmpeg drawtext:
    - escape ':' and "'"
    """
    s = s.replace("\\", "\\\\")
    s = s.replace(":", "\\:")
    s = s.replace("'", "\\'")
    return s

def wrap_title(text: str, width=26) -> str:
    # Multi-line title looks great for shorts
    return "\\n".join(textwrap.wrap(text, width=width))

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
# 2) Visual generation (B-roll) + optional BG Music
# -------------------------
def make_video_from_broll(broll_clip: Path, audio_wav: Path, out_mp4: Path):
    duration = get_duration_sec(audio_wav)

    print(f"\n2) Visuals: Using B-roll clip: {broll_clip.name}")
    print(f"   Audio duration: {duration:.2f}s")

    # base filters for vertical format
    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"

    if MUSIC_ENABLED:
        music_file = pick_music()
        print(f"   🎵 Background music: {music_file.name}")

        run([
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", str(broll_clip),
            "-i", str(audio_wav),
            "-stream_loop", "-1", "-i", str(music_file),
            "-t", str(duration),
            "-vf", vf,
            # mix voice + music
            "-filter_complex",
            f"[2:a]volume={MUSIC_VOLUME}[bg];"
            f"[1:a][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-map", "0:v:0",
            "-map", "[aout]",
            "-r", str(FPS),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            str(out_mp4)
        ])
    else:
        run([
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", str(broll_clip),
            "-i", str(audio_wav),
            "-t", str(duration),
            "-vf", vf,
            "-r", str(FPS),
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
    segments, _info = model.transcribe(str(audio_wav), language="en", vad_filter=True)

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
# 4) Burn subtitles + title + watermark
# -------------------------
def finalize_video(video_in: Path, srt_file: Path, out_mp4: Path, title: str):
    print("\n4) Adding title + watermark + subtitles...")

    # subtitles path must be escaped for ffmpeg
    srt_path = ffmpeg_escape_path(srt_file)

    subtitle_style = (
        f"FontName=Arial,"
        f"FontSize={SUB_FONT_SIZE},"
        "PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,"
        "BorderStyle=3,"
        "BackColour=&H80000000,"
        "Outline=2,"
        "Shadow=0,"
        "Alignment=2,"
        f"MarginV={SUB_MARGIN_V}"
    )

    filters = []

    # Title at top
    if TITLE_ENABLED and title:
        title_wrapped = wrap_title(title, width=26)
        title_text = safe_drawtext(title_wrapped)
        filters.append(
            "drawtext="
            f"text='{title_text}':"
            "font=Arial:"
            "fontsize=60:"
            "fontcolor=white:"
            "x=(w-text_w)/2:"
            "y=120:"
            "box=1:boxcolor=black@0.55:boxborderw=25"
        )

    # Watermark
    if WATERMARK_ENABLED:
        wm = safe_drawtext(WATERMARK_TEXT)
        filters.append(
            "drawtext="
            f"text='{wm}':"
            "font=Arial:"
            f"fontsize={WATERMARK_FONT_SIZE}:"
            "fontcolor=white@0.85:"
            "x=w-text_w-40:"
            "y=h-text_h-40:"
            "box=1:boxcolor=black@0.35:boxborderw=12"
        )

    # Subtitles
    filters.append(f"subtitles='{srt_path}':force_style='{subtitle_style}'")

    vf = ",".join(filters)

    run([
        "ffmpeg", "-y",
        "-i", str(video_in),
        "-vf", vf,
        "-c:a", "copy",
        str(out_mp4)
    ])

# -------------------------
# MAIN
# -------------------------
if __name__ == "__main__":
    if not SCRIPT_FILE.exists():
        raise FileNotFoundError(f"Missing {SCRIPT_FILE}. Create script.txt with your narration.")

    if not BROLL.exists():
        raise FileNotFoundError(f"Missing folder: {BROLL}")

    if MUSIC_ENABLED and not MUSIC.exists():
        raise FileNotFoundError(f"Missing folder: {MUSIC} (create it and add .mp3 background music files)")

    text = SCRIPT_FILE.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("script.txt is empty. Add narration text.")

    # Title = first line of script
    first_line = text.splitlines()[0].strip() if text.splitlines() else "AI Shorts"

    # 1) Voice
    make_tts(text, VOICE_WAV)

    # 2) Visuals + optional music
    clip = pick_broll()
    make_video_from_broll(clip, VOICE_WAV, RAW_MP4)

    # 3) Subtitles
    generate_subtitles(VOICE_WAV, SUBS_SRT, model_size="base")

    # 4) Title + watermark + subtitles
    finalize_video(RAW_MP4, SUBS_SRT, FINAL_MP4, title=first_line)

    print("\n🎉 FINAL PIPELINE COMPLETE!")
    print(f"Voice:      {VOICE_WAV}")
    print(f"Raw Video:  {RAW_MP4}")
    print(f"Subtitles:  {SUBS_SRT}")
    print(f"Final MP4:  {FINAL_MP4}")
