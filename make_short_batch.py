from pathlib import Path
from TTS.api import TTS
import subprocess
import random
import json
import datetime
import srt
import textwrap
import re

# -------------------------
# Paths / folders
# -------------------------
BASE = Path(__file__).resolve().parent

SCRIPTS_DIR = BASE / "scripts"   # <-- batch scripts go here
SAMPLES = BASE / "samples"
BROLL = BASE / "broll"
MUSIC = BASE / "music"
OUT = BASE / "output"
OUT.mkdir(exist_ok=True)

SPEAKER = SAMPLES / "speaker.wav"

# -------------------------
# Config
# -------------------------
VIDEO_W, VIDEO_H = 1080, 1920
FPS = 30

TITLE_ENABLED = True
WATERMARK_ENABLED = True
MUSIC_ENABLED = True

# Subtitle style
SUB_FONT_SIZE = 36
SUB_MARGIN_V = 140

# Music volume
MUSIC_VOLUME = 0.12

# Watermark text
WATERMARK_TEXT = "Ather | Elena AI"
WATERMARK_FONT_SIZE = 28

# Whisper model for subtitles
WHISPER_MODEL_SIZE = "base"  # tiny/base/small/medium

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
    s = str(p.resolve()).replace("\\", "/")
    s = s.replace(":/", "\\:/")
    return s

def safe_drawtext(s: str) -> str:
    s = s.replace("\\", "\\\\")
    s = s.replace(":", "\\:")
    s = s.replace("'", "\\'")
    return s

def wrap_title(text: str, width=26) -> str:
    return "\\n".join(textwrap.wrap(text, width=width))

def slugify_filename(name: str) -> str:
    name = re.sub(r"[^\w\-]+", "_", name.strip())
    name = re.sub(r"_+", "_", name)
    return name[:80] if len(name) > 80 else name

# -------------------------
# Whisper init once (for speed)
# -------------------------
_whisper_model = None
def get_whisper_model():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        print(f"\n[Init] Loading Faster-Whisper model: {WHISPER_MODEL_SIZE} (CPU)")
        _whisper_model = WhisperModel(WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")
    return _whisper_model

# -------------------------
# 1) TTS (XTTS)
# -------------------------
def make_tts(text: str, out_wav: Path):
    if not SPEAKER.exists():
        raise FileNotFoundError(f"Missing speaker sample: {SPEAKER}")

    print("  - Generating voice (XTTS v2 on CPU)...")
    tts = TTS(model_name="tts_models/multilingual/multi-dataset/xtts_v2", progress_bar=False)
    tts.to("cpu")

    tts.tts_to_file(
        text=text,
        speaker_wav=str(SPEAKER),
        language="en",
        file_path=str(out_wav),
    )

# -------------------------
# 2) Visuals (B-roll + optional bg music)
# -------------------------
def make_video_from_broll(broll_clip: Path, audio_wav: Path, out_mp4: Path):
    duration = get_duration_sec(audio_wav)
    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"

    if MUSIC_ENABLED:
        music_file = pick_music()
        print(f"  - B-roll: {broll_clip.name}")
        print(f"  - Music:  {music_file.name}")
        run([
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", str(broll_clip),
            "-i", str(audio_wav),
            "-stream_loop", "-1", "-i", str(music_file),
            "-t", str(duration),
            "-vf", vf,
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
        print(f"  - B-roll: {broll_clip.name}")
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
# 3) Subtitles (Faster-Whisper)
# -------------------------
def generate_subtitles(audio_wav: Path, out_srt: Path):
    print("  - Generating subtitles (Whisper)...")
    model = get_whisper_model()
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

# -------------------------
# 4) Final render: title + watermark + subs
# -------------------------
def finalize_video(video_in: Path, srt_file: Path, out_mp4: Path, title: str):
    print("  - Burning title + watermark + subtitles...")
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
# Process ONE script
# -------------------------
def process_script(script_path: Path):
    text = script_path.read_text(encoding="utf-8").strip()
    if not text:
        print(f"⚠️ Skipping empty script: {script_path.name}")
        return

    first_line = text.splitlines()[0].strip()
    title = first_line if first_line else "AI Shorts"

    base_name = script_path.stem  # 001
    safe_name = slugify_filename(base_name)

    voice_wav = OUT / f"{safe_name}_voice.wav"
    raw_mp4 = OUT / f"{safe_name}_raw.mp4"
    subs_srt = OUT / f"{safe_name}_subs.srt"
    final_mp4 = OUT / f"{safe_name}_final.mp4"

    print(f"\n==============================")
    print(f"Processing: {script_path.name}")
    print(f"Output:     {final_mp4.name}")
    print(f"==============================")

    # 1) voice
    make_tts(text, voice_wav)

    # 2) visuals
    clip = pick_broll()
    make_video_from_broll(clip, voice_wav, raw_mp4)

    # 3) subtitles
    generate_subtitles(voice_wav, subs_srt)

    # 4) final render
    finalize_video(raw_mp4, subs_srt, final_mp4, title=title)

    print(f"\n✅ DONE: {final_mp4}")

# -------------------------
# MAIN (Batch mode)
# -------------------------
if __name__ == "__main__":
    # sanity checks
    if not SCRIPTS_DIR.exists():
        raise FileNotFoundError(f"Missing {SCRIPTS_DIR}. Create it and add 001.txt, 002.txt...")

    if not SPEAKER.exists():
        raise FileNotFoundError(f"Missing speaker sample: {SPEAKER}")

    if not BROLL.exists():
        raise FileNotFoundError(f"Missing folder: {BROLL}")

    if MUSIC_ENABLED and not MUSIC.exists():
        raise FileNotFoundError(f"Missing folder: {MUSIC} (create it and add .mp3 music files)")

    script_files = sorted(SCRIPTS_DIR.glob("*.txt"))
    if not script_files:
        raise FileNotFoundError(f"No scripts found in {SCRIPTS_DIR}. Add 001.txt, 002.txt ...")

    print(f"\n🚀 Batch mode started. Found {len(script_files)} scripts.")

    for i, sp in enumerate(script_files, start=1):
        try:
            print(f"\n[{i}/{len(script_files)}]")
            process_script(sp)
        except Exception as e:
            print(f"\n❌ Failed script: {sp.name}")
            print(f"   Reason: {e}")

    print("\n🎉 BATCH COMPLETE! Check output folder:")
    print(f"   {OUT}")
