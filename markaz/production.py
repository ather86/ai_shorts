"""Production-ready vertical Short generator.

Combines inspection, segment clipping, vertical reframing, and media validations.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from .clip import extract_clip
from .inspect import VideoMetadata, inspect_video
from .renderer import render_vertical_short, validate_media_output


class ProductionError(Exception):
    """Base exception for production short errors."""
    pass


def create_production_short(
    input_path: str | Path,
    output_path: str | Path,
    start_seconds: float,
    duration_seconds: float,
    position: str = "center",
    overwrite: bool = False
) -> VideoMetadata:
    """
    Orchestrate video inspection, segment clipping, 9:16 rendering, and full output validation.

    Outputs a production-grade 1080x1920, H.264/AAC faststart MP4 file.

    Args:
        input_path: Source video file path
        output_path: Target short video saving path
        start_seconds: Segment start boundary in seconds (>= 0)
        duration_seconds: Target clip range duration (> 0)
        position: Crop alignment focal position ("center", "left", "right")
        overwrite: Overwrite destination file if already exists

    Returns:
        Structured VideoMetadata object for the saved short video

    Raises:
        ProductionError: If validation, extraction, or rendering fails
    """
    input_path = Path(input_path)
    output_path = Path(output_path)
    
    # Check directory existence / create automatically
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        raise ProductionError(f"Failed to create output directory: {e}") from e
        
    # Overwrite check before starting expensive sub-stages
    if output_path.exists() and not overwrite:
        raise ProductionError(f"Output file already exists: {output_path}. Use overwrite=True to change.")
        
    # Step 1: Inspect Source Video
    try:
        source_meta = inspect_video(input_path)
    except Exception as e:
        raise ProductionError(f"Source video inspection failed: {e}") from e
        
    # Step 2 & 3: Run pipeline safe in temporary directory workspace
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir_path = Path(temp_dir)
        intermediate_clip = temp_dir_path / "extracted_segment.mp4"
        
        # Slicing Clip Segment via clip.py
        try:
            extract_clip(
                input_path=input_path,
                output_path=intermediate_clip,
                start_seconds=start_seconds,
                duration_seconds=duration_seconds
            )
        except Exception as e:
            raise ProductionError(f"Segment extraction stage failed: {e}") from e
            
        # Vertical Scale & Crop via renderer.py
        try:
            render_vertical_short(
                input_path=intermediate_clip,
                output_path=output_path,
                width=1080,
                height=1920,
                position=position,
                overwrite=overwrite
            )
        except Exception as e:
            raise ProductionError(f"Reframing/Rendering stage failed: {e}") from e
            
    # Step 4: Strict Output Validation via renderer.py module
    try:
        validate_media_output(
            path=output_path,
            expected_width=1080,
            expected_height=1920,
            expected_video_codec="h264",
            expected_audio_codec="aac",
            expected_pix_fmt="yuv420p"
        )
    except Exception as e:
        # Cleanup incomplete output on assertion failure
        if output_path.exists():
            try:
                output_path.unlink()
            except IOError:
                pass
        raise ProductionError(f"Generated output validation check failed: {e}") from e
        
    # Return output metadata index properties
    try:
        return inspect_video(output_path)
    except Exception as e:
        raise ProductionError(f"Failed to load output metadata structure: {e}") from e
