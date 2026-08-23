"""Markaz video rendering module.

Provides video rendering functionality for creating vertical shorts.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Final


class RenderError(Exception):
    """Base exception for rendering errors."""
    pass


def _validate_path(path: Path) -> None:
    """Validate that path exists and is a file."""
    if not path.exists():
        raise RenderError(f"Input file does not exist: {path}")
    if not path.is_file():
        raise RenderError(f"Input path is not a file: {path}")


def _validate_dimensions(width: int, height: int) -> None:
    """Validate that dimensions are positive integers."""
    if width <= 0:
        raise RenderError("Width must be positive")
    if height <= 0:
        raise RenderError("Height must be positive")


def validate_media_output(
    path: Path,
    expected_width: int = 1080,
    expected_height: int = 1920,
    expected_video_codec: str = "h264",
    expected_audio_codec: str = "aac",
    expected_pix_fmt: str = "yuv420p"
) -> None:
    """
    Strong validation of media file properties using ffprobe JSON format.

    Args:
        path: Path to the media file
        expected_width: Expected width of video stream
        expected_height: Expected height of video stream
        expected_video_codec: Expected video codec name (e.g. h264)
        expected_audio_codec: Expected audio codec name (e.g. aac)
        expected_pix_fmt: Expected pixel format (e.g. yuv420p)

    Raises:
        RenderError: If any expectation is not met or file is unreadable
    """
    if not path.exists():
        raise RenderError(f"Output file {path} was not created")
    
    cmd = [
        "ffprobe",
        "-v", "error",
        "-print_format", "json",
        "-show_streams",
        "-show_format",
        str(path)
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
        raise RenderError(f"Output file is not readable by ffprobe: {e.stderr.strip()}")
        
    try:
        data = json.loads(result.stdout)
    except Exception as e:
        raise RenderError(f"Failed to parse ffprobe JSON output: {e}")
        
    streams = data.get("streams", [])
    format_info = data.get("format", {})
    
    # Check output duration > 0
    duration_str = format_info.get("duration")
    if not duration_str:
        for s in streams:
            if s.get("duration"):
                duration_str = s.get("duration")
                break
    
    if not duration_str:
        raise RenderError("Could not determine output duration")
        
    try:
        duration = float(duration_str)
    except ValueError:
        raise RenderError(f"Invalid duration value: {duration_str}")
        
    if duration <= 0:
        raise RenderError(f"Output duration {duration} is not > 0")
        
    has_video = False
    has_audio = False
    
    for s in streams:
        codec_type = s.get("codec_type")
        if codec_type == "video":
            has_video = True
            
            # Verify width
            width = s.get("width")
            if width != expected_width:
                raise RenderError(f"Video width {width} != expected {expected_width}")
                
            # Verify height
            height = s.get("height")
            if height != expected_height:
                raise RenderError(f"Video height {height} != expected {expected_height}")
                
            # Verify video codec
            codec_name = s.get("codec_name")
            if codec_name != expected_video_codec:
                raise RenderError(f"Video codec {codec_name} != expected {expected_video_codec}")
                
            # Verify pixel format
            pix_fmt = s.get("pix_fmt")
            if pix_fmt != expected_pix_fmt:
                raise RenderError(f"Pixel format {pix_fmt} != expected {expected_pix_fmt}")
                
        elif codec_type == "audio":
            has_audio = True
            
            # Verify audio codec
            codec_name = s.get("codec_name")
            if codec_name != expected_audio_codec:
                raise RenderError(f"Audio codec {codec_name} != expected {expected_audio_codec}")
                
    if not has_video:
        raise RenderError("Output does not contain a video stream")
        
    if not has_audio:
        raise RenderError("Output does not contain an audio stream")


def render_vertical_short(
    input_path: str | Path,
    output_path: str | Path,
    width: int = 1080,
    height: int = 1920,
    position: str = "center",
    overwrite: bool = False
) -> Path:
    """
    Render a video to 9:16 vertical format (1080x1920 by default).

    Uses a cover + crop strategy. Supports landscape and portrait inputs.

    Args:
        input_path: Path to source video file
        output_path: Path where rendered video will be saved
        width: Target width (default 1080)
        height: Target height (default 1920)
        position: Crop / focal position alignment ("center", "left", "right")
        overwrite: Overwrite destination file if already exists

    Returns:
        Path to the rendered video

    Raises:
        RenderError: For validation or processing errors
    """
    input_path = Path(input_path)
    output_path = Path(output_path)
    
    # Validate inputs
    _validate_path(input_path)
    _validate_dimensions(width, height)
    
    if position not in ("center", "left", "right"):
        raise RenderError(f"Invalid position alignment: '{position}'. Must be 'center', 'left', or 'right'")
        
    if output_path.exists() and not overwrite:
        raise RenderError(f"Output file already exists: {output_path}")
        
    # Map crop alignment positions
    position_x_map = {
        "left": "0",
        "center": "(in_w-out_w)/2",
        "right": "in_w-out_w"
    }
    x_expr = position_x_map[position]
    
    # Cover + Crop Video Filter graph expression
    vf_filter = (
        f"scale=w='trunc(max({width},iw*{height}/ih)/2)*2':h='trunc(max({height},ih*{width}/iw)/2)*2',"
        f"crop={width}:{height}:{x_expr}:(in_h-out_h)/2"
    )
    
    # Build ffmpeg command
    cmd = [
        "ffmpeg",
        "-y" if overwrite else "-n",
        "-hide_banner",
        "-loglevel", "error",
        "-i", str(input_path),
        "-vf", vf_filter,
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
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
        raise RenderError(f"FFmpeg rendering failed: {e.stderr.strip()}")
    
    # Validate output properties strictly
    validate_media_output(
        path=output_path,
        expected_width=width,
        expected_height=height,
        expected_video_codec="h264",
        expected_audio_codec="aac",
        expected_pix_fmt="yuv420p"
    )
    
    return output_path