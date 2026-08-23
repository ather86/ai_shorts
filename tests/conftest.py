"""Test fixtures for Markaz module.

Provides helper functions to create test videos.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Final


def create_test_video(
    output_path: Path,
    duration_seconds: float = 60.0,
    resolution: tuple[int, int] = (1280, 720),
    fps: int = 30
) -> None:
    """
    Create a simple test video with colored background and timecode.

    Args:
        output_path: Path where test video will be saved
        duration_seconds: Length of video in seconds
        resolution: (width, height) of video
        fps: Frames per second
    """
    width, height = resolution
    cmd = [
        "ffmpeg",
        "-y",  # Overwrite output
        "-f", "lavfi",
        "-i", f"color=size={width}x{height}:rate={fps}:duration={duration_seconds}",
        "-f", "lavfi",
        "-i", f"drawtext=text='Test Video':fontcolor=white:fontsize=24:x=(w-text_w)/2:y=(h-text_h)/2",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-r", str(fps),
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
        raise RuntimeError(f"Failed to create test video: {e.stderr.strip()}")


def create_test_video_with_audio(
    output_path: Path,
    duration_seconds: float = 60.0,
    resolution: tuple[int, int] = (1280, 720),
    fps: int = 30
) -> None:
    """
    Create a test video with audio tone.

    Args:
        output_path: Path where test video will be saved
        duration_seconds: Length of video in seconds
        resolution: (width, height) of video
        fps: Frames per second
    """
    width, height = resolution
    cmd = [
        "ffmpeg",
        "-y",
        "-f", "lavfi",
        "-i", f"color=size={width}x{height}:rate={fps}:duration={duration_seconds}",
        "-f", "lavfi",
        "-i", "sine=frequency=1000:duration={duration_seconds}",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-r", str(fps),
        "-c:a", "aac",
        "-b:a", "128k",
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
        raise RuntimeError(f"Failed to create test video with audio: {e.stderr.strip()}")