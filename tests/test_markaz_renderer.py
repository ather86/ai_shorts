"""Test for renderer functionality.

Tests validate vertical rendering, focal alignment positions, and media expectations.
"""
import json
import subprocess
import tempfile
from pathlib import Path

import pytest

from markaz.renderer import RenderError, render_vertical_short


def create_test_video(path: Path) -> None:
    """Create a simple 16:9 landscape test video with standard H264 video and AAC audio."""
    cmd = [
        "ffmpeg",
        "-y",
        "-f", "lavfi",
        "-i", "color=size=1280x720:rate=30:duration=10",
        "-f", "lavfi",
        "-i", "sine=frequency=1000:duration=10",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        str(path)
    ]
    
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Failed to create test video: {result.stderr}")


def test_invalid_dimensions():
    """Test that invalid dimensions raise RenderError."""
    with pytest.raises(RenderError):
        create_test_video(Path("test_input.mp4"))
        render_vertical_short(
            input_path="test_input.mp4",
            output_path="output.mp4",
            width=0,
            height=1920,
            overwrite=True
        )


def test_invalid_position_alignment():
    """Test that invalid position keyword alignment raises RenderError."""
    with pytest.raises(RenderError):
        create_test_video(Path("test_input.mp4"))
        render_vertical_short(
            input_path="test_input.mp4",
            output_path="output.mp4",
            position="invalid_alignment",
            overwrite=True
        )


def test_successful_rendering_and_focal_alignments():
    """Test successful vertical rendering across various alignments using cover + crop."""
    for alignment in ("center", "left", "right"):
        with tempfile.TemporaryDirectory() as temp_dir:
            input_path = Path(temp_dir) / "input.mp4"
            output_path = Path(temp_dir) / "output.mp4"
            
            create_test_video(input_path)
            
            render_vertical_short(
                input_path=input_path,
                output_path=output_path,
                width=1080,
                height=1920,
                position=alignment,
                overwrite=True
            )
            
            assert output_path.exists()
            assert output_path.stat().st_size > 0
            
            # Retrieve stream details using ffprobe JSON
            cmd_probe = [
                "ffprobe",
                "-v", "error",
                "-print_format", "json",
                "-show_streams",
                "-show_format",
                str(output_path)
            ]
            result = subprocess.run(cmd_probe, capture_output=True, text=True)
            assert result.returncode == 0
            
            data = json.loads(result.stdout)
            streams = data.get("streams", [])
            
            has_video = False
            has_audio = False
            
            for stream in streams:
                codec_type = stream.get("codec_type")
                if codec_type == "video":
                    has_video = True
                    assert stream.get("width") == 1080
                    assert stream.get("height") == 1920
                    assert stream.get("codec_name") == "h264"
                    assert stream.get("pix_fmt") == "yuv420p"
                elif codec_type == "audio":
                    has_audio = True
                    assert stream.get("codec_name") == "aac"
                    
            assert has_video
            assert has_audio
            
            duration_str = data.get("format", {}).get("duration")
            assert duration_str is not None
            assert float(duration_str) > 0
