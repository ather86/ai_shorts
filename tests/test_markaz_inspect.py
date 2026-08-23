"""Test for video metadata inspection module.

Validates structured outputs, missing files, or validation constraint triggers.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from markaz.inspect import InspectionError, inspect_video


def create_mock_video_with_properties(
    path: Path,
    duration: int = 15,
    width: int = 1920,
    height: int = 1080,
    has_audio: bool = True
) -> None:
    """Helper fixture setup to generate test source files with custom metadata specs."""
    cmd = [
        "ffmpeg",
        "-y",
        "-f", "lavfi",
        "-i", f"color=size={width}x{height}:rate=30:duration={duration}"
    ]
    if has_audio:
        cmd.extend([
            "-f", "lavfi",
            "-i", f"sine=frequency=1000:duration={duration}"
        ])
    
    cmd.extend([
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p"
    ])
    if has_audio:
        cmd.extend([
            "-c:a", "aac",
            "-b:a", "128k"
        ])
        
    cmd.append(str(path))
    
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg mock video generation failed: {result.stderr}")


def test_missing_file_lookup():
    """Test that inspection fails correctly on nonexistent file path input."""
    with pytest.raises(InspectionError):
        inspect_video("completely_fictional_movie.mp4")


def test_metadata_structural_integrity(tmp_path: Path):
    """Test standard landscape inspection mapping details are complete and precise."""
    input_video = tmp_path / "landscape_test.mp4"
    create_mock_video_with_properties(
        path=input_video,
        duration=12,
        width=1920,
        height=1080,
        has_audio=True
    )
    
    meta = inspect_video(input_video)
    
    assert Path(meta.path) == input_video.resolve()
    assert abs(meta.duration - 12.0) < 0.5
    assert meta.width == 1920
    assert meta.height == 1080
    assert meta.video_codec == "h264"
    assert meta.audio_codec == "aac"
    assert meta.pixel_format == "yuv420p"
    assert meta.fps == 30.0
    assert meta.has_audio is True


def test_no_audio_stream_inspection(tmp_path: Path):
    """Test stream verification parses video with zero audio gracefully."""
    input_video = tmp_path / "silent_test.mp4"
    create_mock_video_with_properties(
        path=input_video,
        duration=5,
        width=640,
        height=480,
        has_audio=False
    )
    
    meta = inspect_video(input_video)
    
    assert meta.has_audio is False
    assert meta.audio_codec is None
