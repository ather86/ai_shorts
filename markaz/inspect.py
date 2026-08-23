"""Video metadata inspection module.

Queries video properties using ffprobe JSON format.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


class InspectionError(Exception):
    """Base exception for metadata inspection errors."""
    pass


@dataclass(frozen=True)
class VideoMetadata:
    """Structured immutable representation of video properties."""
    path: str
    duration: float
    width: int
    height: int
    video_codec: str
    audio_codec: str | None
    pixel_format: str
    fps: float
    has_audio: bool


def inspect_video(input_path: str | Path) -> VideoMetadata:
    """
    Inspect properties and stream info of a video file.

    Args:
        input_path: Target video file path

    Returns:
        Structured VideoMetadata object

    Raises:
        InspectionError: If file validation or ffprobe query fails
    """
    input_path = Path(input_path)
    
    # Validate file exist
    if not input_path.exists():
        raise InspectionError(f"Input file does not exist: {input_path}")
    if not input_path.is_file():
        raise InspectionError(f"Input path is not a file: {input_path}")
        
    # Validate ffprobe availability
    if not shutil.which("ffprobe"):
        raise InspectionError("ffprobe executable was not found in system PATH")
        
    cmd = [
        "ffprobe",
        "-v", "error",
        "-print_format", "json",
        "-show_streams",
        "-show_format",
        str(input_path)
    ]
    
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True
        )
    except subprocess.CalledProcessError as e:
        raise InspectionError(f"ffprobe lookup failed: {e.stderr.strip()}")
        
    try:
        data = json.loads(result.stdout)
    except Exception as e:
        raise InspectionError(f"Failed to parse ffprobe output JSON: {e}")
        
    streams = data.get("streams", [])
    format_info = data.get("format", {})
    
    video_stream = None
    audio_stream = None
    
    for s in streams:
        codec_type = s.get("codec_type")
        if codec_type == "video" and not video_stream:
            video_stream = s
        elif codec_type == "audio" and not audio_stream:
            audio_stream = s
            
    # At least one video stream must exist
    if not video_stream:
        raise InspectionError(f"No video streams found in input: {input_path}")
        
    # Extract Duration
    duration_str = format_info.get("duration")
    if not duration_str and video_stream:
        duration_str = video_stream.get("duration")
    
    if not duration_str:
        raise InspectionError("Could not determine duration from video format data")
        
    try:
        duration = float(duration_str)
    except ValueError as e:
        raise InspectionError(f"Invalid duration parsed: {duration_str}") from e
        
    # Video details
    width = video_stream.get("width", 0)
    height = video_stream.get("height", 0)
    video_codec = video_stream.get("codec_name", "unknown")
    pixel_format = video_stream.get("pix_fmt", "unknown")
    
    # Calculate FPS
    r_frame_rate = video_stream.get("r_frame_rate", "0/0")
    fps = 0.0
    if "/" in r_frame_rate:
        try:
            num, den = map(int, r_frame_rate.split("/"))
            if den != 0:
                fps = round(num / den, 3)
        except ValueError:
            pass
            
    # Audio details
    has_audio = audio_stream is not None
    audio_codec = audio_stream.get("codec_name") if has_audio else None
    
    return VideoMetadata(
        path=str(input_path.resolve()),
        duration=duration,
        width=width,
        height=height,
        video_codec=video_codec,
        audio_codec=audio_codec,
        pixel_format=pixel_format,
        fps=fps,
        has_audio=has_audio
    )
