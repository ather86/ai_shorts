"""Test for clip extraction functionality.

Tests validate input validation, duration handling, and successful extraction.
"""
import json
import subprocess
from pathlib import Path

import pytest

from markaz.clip import ClipError, extract_clip


def create_test_video(path: Path, duration_seconds: int = 60) -> None:
    """Create a simple test video with audio stream using ffmpeg."""
    cmd = [
        "ffmpeg",
        "-y",
        "-f", "lavfi",
        "-i", f"color=size=1280x720:rate=30:duration={duration_seconds}",
        "-f", "lavfi",
        "-i", f"sine=frequency=1000:duration={duration_seconds}",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        str(path)
    ]
    
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Failed to create test video: {result.stderr}")


def test_invalid_input_path():
    """Test that invalid input path raises ClipError."""
    with pytest.raises(ClipError):
        extract_clip(
            input_path="nonexistent.mp4",
            output_path="output.mp4",
            start_seconds=0,
            duration_seconds=10
        )


def test_invalid_start_time():
    """Test that negative start time raises ClipError."""
    with pytest.raises(ClipError):
        create_test_video(Path("test_input.mp4"))
        extract_clip(
            input_path="test_input.mp4",
            output_path="output.mp4",
            start_seconds=-5,
            duration_seconds=10
        )


def test_invalid_duration():
    """Test that non-positive duration raises ClipError."""
    with pytest.raises(ClipError):
        create_test_video(Path("test_input.mp4"))
        extract_clip(
            input_path="test_input.mp4",
            output_path="output.mp4",
            start_seconds=10,
            duration_seconds=0
        )


def test_duration_exceeds_source():
    """Test that duration extending beyond source is clipped, not an error."""
    create_test_video(Path("short.mp4"), duration_seconds=30)
    extracted = extract_clip(
        input_path="short.mp4",
        output_path="output_clipped.mp4",
        start_seconds=25,
        duration_seconds=10  # Would exceed 30s
    )
    assert extracted.exists()
    # Should be clipped to 5s (30-25)
    info = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", "output_clipped.mp4"],
        capture_output=True,
        text=True
    )
    data = json.loads(info.stdout)
    duration = float(data.get("format", {}).get("duration", 0))
    assert duration <= 5.5  # Allow tiny overhead


def test_successful_extraction():
    """Test successful clip extraction."""
    create_test_video(Path("test_input.mp4"), duration_seconds=60)
    extracted = extract_clip(
        input_path="test_input.mp4",
        output_path="output_success.mp4",
        start_seconds=10,
        duration_seconds=20
    )
    assert extracted.exists()
    assert extracted.stat().st_size > 0
