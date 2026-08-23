"""Markaz clip extraction module.

Provides deterministic video segment extraction functionality.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Final


class ClipError(Exception):
    """Base exception for clip extraction errors."""
    pass


def _validate_path(path: Path) -> None:
    """Validate that path exists and is a file."""
    if not path.exists():
        raise ClipError(f"Input file does not exist: {path}")
    if not path.is_file():
        raise ClipError(f"Input path is not a file: {path}")


def _validate_seconds(start: float, duration: float) -> None:
    """Validate start and duration parameters."""
    if start < 0:
        raise ClipError("Start time must be >= 0")
    if duration <= 0:
        raise ClipError("Duration must be > 0")


def _get_source_duration(video_path: Path) -> float:
    """Get source video duration using ffprobe JSON output."""
    cmd = [
        "ffprobe",
        "-v", "error",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(video_path)
    ]
    
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True
        )
        data = json.loads(result.stdout)
        format_info = data.get("format", {})
        duration_str = format_info.get("duration")
        if duration_str:
            return float(duration_str)
            
        streams = data.get("streams", [])
        for s in streams:
            if s.get("duration"):
                return float(s.get("duration"))
                
        raise ClipError("No duration found in ffprobe output")
    except subprocess.CalledProcessError as e:
        raise ClipError(f"Failed to probe video: {e.stderr.strip()}")
    except (ValueError, json.JSONDecodeError) as e:
        raise ClipError(f"Invalid duration format from ffprobe: {e}")


def extract_clip(
    input_path: str | Path,
    output_path: str | Path,
    start_seconds: float,
    duration_seconds: float
) -> Path:
    """
    Extract a video segment from input_path and save to output_path.

    Args:
        input_path: Path to source video file
        output_path: Path where extracted clip will be saved
        start_seconds: Start time in seconds (>= 0)
        duration_seconds: Duration in seconds (> 0)

    Returns:
        Path to the extracted clip

    Raises:
        ClipError: For validation or processing errors
    """
    input_path = Path(input_path)
    output_path = Path(output_path)
    
    # Validate inputs
    _validate_path(input_path)
    _validate_seconds(start_seconds, duration_seconds)
    
    # Get source duration
    source_duration = _get_source_duration(input_path)
    
    # Validate time range
    end_time = start_seconds + duration_seconds
    if start_seconds >= source_duration:
        raise ClipError(
            f"Start time ({start_seconds}s) exceeds source duration ({source_duration}s)"
        )
    if end_time > source_duration:
        # Option: clipping to remaining duration (approach a)
        actual_duration = source_duration - start_seconds
        if actual_duration <= 0:
            raise ClipError(
                f"Start time ({start_seconds}s) leaves no room for duration "
                f"({duration_seconds}s) in source video of {source_duration}s"
            )
        duration_seconds = actual_duration
        # Note: Documented approach - clip to remaining duration
    
    # Build ffmpeg command
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "error",
        "-ss", str(start_seconds),
        "-i", str(input_path),
        "-t", str(duration_seconds),
        "-c:v", "libx264",
        "-c:a", "aac",
        "-preset", "veryfast",
        "-crf", "23",
        "-pix_fmt", "yuv420p",
        str(output_path)
    ]
    
    try:
        subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True
        )
    except subprocess.CalledProcessError as e:
        raise ClipError(f"FFmpeg extraction failed: {e.stderr.strip()}")
    
    return output_path