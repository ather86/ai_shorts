"""Test for production short pipeline workflows.

Validates complete end-to-end shorts creations, scale conversions, and exceptions.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from markaz.inspect import inspect_video
from markaz.production import ProductionError, create_production_short


def create_mock_source_16_9(path: Path, duration: int = 30) -> None:
    """Helper establishing raw source files with custom audio."""
    cmd = [
        "ffmpeg",
        "-y",
        "-f", "lavfi",
        "-i", f"color=size=1920x1080:rate=30:duration={duration}",
        "-f", "lavfi",
        "-i", f"sine=frequency=1000:duration={duration}",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        str(path)
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg generation failed: {result.stderr}")


def test_production_short_workflow(tmp_path: Path):
    """Test successful compilation of a short video using proper configurations."""
    input_video = tmp_path / "long_landscape.mp4"
    output_short = tmp_path / "final_short.mp4"
    
    create_mock_source_16_9(input_video, duration=35)
    
    # Process Short Segment
    meta = create_production_short(
        input_path=input_video,
        output_path=output_short,
        start_seconds=5.0,
        duration_seconds=15.0,
        position="center",
        overwrite=True
    )
    
    # Validation checks
    assert output_short.exists()
    assert meta.width == 1080
    assert meta.height == 1920
    assert meta.video_codec == "h264"
    assert meta.audio_codec == "aac"
    assert meta.pixel_format == "yuv420p"
    assert abs(meta.duration - 15.0) < 0.5
    assert meta.has_audio is True


def test_production_short_overwrite_protection(tmp_path: Path):
    """Test that overwrite exceptions trigger correctly when files clash."""
    input_video = tmp_path / "long_landscape.mp4"
    output_short = tmp_path / "clashing_file.mp4"
    
    create_mock_source_16_9(input_video, duration=10)
    
    # Mock pre-existing file
    output_short.write_text("pre-existing garbage content value")
    
    with pytest.raises(ProductionError):
        create_production_short(
            input_path=input_video,
            output_path=output_short,
            start_seconds=1.0,
            duration_seconds=3.0,
            position="center",
            overwrite=False  # Should refuse to overwrite
        )


def test_workflow_clean_temporary_folder(tmp_path: Path):
    """Test that temporary intermediate files are cleaned up on processing failures."""
    input_video = tmp_path / "invalid_input.mp4"
    output_short = tmp_path / "failure_short.mp4"
    
    # Create empty mock file that breaks ffprobe / ffmpeg steps
    input_video.write_text("completely corrupted video headers")
    
    with pytest.raises(ProductionError):
        create_production_short(
            input_path=input_video,
            output_path=output_short,
            start_seconds=0.0,
            duration_seconds=5.0,
            position="center",
            overwrite=True
        )
        
    assert not output_short.exists()
