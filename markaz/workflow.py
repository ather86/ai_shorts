"""Markaz workflow module.

Orchestrates clip extraction and video rendering for creating shorts.
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Final

from .clip import extract_clip
from .renderer import render_vertical_short


class WorkflowError(Exception):
    """Base exception for workflow errors."""
    pass


def create_short(
    input_path: str | Path,
    output_path: str | Path,
    start_seconds: float,
    duration_seconds: float,
    position: str = "center",
    overwrite: bool = True
) -> Path:
    """
    Create a vertical short from a video segment.

    This function orchestrates:
    1. Extracts the specified segment from the input video
    2. Renders the extracted clip to 1080x1920 (9:16) format

    Args:
        input_path: Path to source video file
        output_path: Path where final short will be saved
        start_seconds: Start time in seconds (>= 0)
        duration_seconds: Duration in seconds (> 0)
        position: Crop / focal position alignment ("center", "left", "right")
        overwrite: Overwrite destination file if already exists

    Returns:
        Path to the rendered short video

    Raises:
        WorkflowError: For any processing errors
    """
    input_path = Path(input_path)
    output_path = Path(output_path)
    
    # Create temporary directory for intermediate files
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir_path = Path(temp_dir)
        
        # Step 1: Extract clip
        intermediate_clip = temp_dir_path / "intermediate_clip.mp4"
        try:
            extract_clip(
                input_path=input_path,
                output_path=intermediate_clip,
                start_seconds=start_seconds,
                duration_seconds=duration_seconds
            )
        except Exception as e:
            raise WorkflowError(f"Clip extraction failed: {e}") from e
        
        # Step 2: Render vertical short
        try:
            render_vertical_short(
                input_path=str(intermediate_clip),
                output_path=str(output_path),
                width=1080,
                height=1920,
                position=position,
                overwrite=overwrite
            )
        except Exception as e:
            raise WorkflowError(f"Rendering failed: {e}") from e
            
    return output_path