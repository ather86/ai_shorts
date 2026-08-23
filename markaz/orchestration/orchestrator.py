"""Abstract base or helper functions for Composio orchestrator layer mapping.

Mainatins clean decouplings between Google Drive transports and localized processing loops.
"""
from __future__ import annotations

import json
import shutil
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from ..production import create_production_short, inspect_video


class OrchestrationError(Exception):
    """Base exception for orchestrations, source downloads or upload validation failures."""
    pass


@dataclass(frozen=True)
class OrchestrationResult:
    """Carries local file states and output details."""
    source_local_path: str
    output_local_path: str
    output_duration: float
    output_width: int
    output_height: int


class MarkazOrchestrator:
    """
    Decoupled orchestrator handling S3 artifact downloads, short rendering stages, and validation.

    This class provides a clean programmatic boundary. The agent calls Composio tools, receives
    artifact URLs or maps folders, and passes them here for safe staging and processing.
    """

    def __init__(self, temp_dir: str | Path | None = None) -> None:
        """
        Initialize orchestrator with an optional staging directory anchor.

        Args:
            temp_dir: Parent directory context for staging operations
        """
        self.temp_dir = Path(temp_dir) if temp_dir else None

    def fetch_downloaded_artifact(self, artifact_url: str, filename: str, target_dir: Path) -> Path:
        """
        Download a temporary file from an S3 URL into the staging directory.

        Args:
            artifact_url: Temporary S3 download URL from GOOGLEDRIVE_DOWNLOAD_FILE
            filename: Target file name (e.g. video.mp4)
            target_dir: Local staging directory

        Returns:
            Path resolving to the locally staged source file
        """
        local_src = target_dir / filename
        try:
            # Using urllib stream chunking to handle large files reliably
            with urllib.request.urlopen(artifact_url, timeout=30) as response:
                with open(local_src, "wb") as f_out:
                    shutil.copyfileobj(response, f_out)
        except Exception as e:
            raise OrchestrationError(f"Failed to fetch downloaded S3 artifact from URL: {e}") from e
            
        if not local_src.exists() or local_src.stat().st_size == 0:
            raise OrchestrationError(f"Downloaded artifact is empty or missing: {local_src}")
            
        return local_src

    def process_staged_video(
        self,
        artifact_url: str,
        filename: str,
        start_seconds: float,
        duration_seconds: float,
        position: str = "center",
        overwrite: bool = True
    ) -> OrchestrationResult:
        """
        Run the complete pipeline end-to-end within a secure, transient staging workspace.

        Args:
            artifact_url: URL reference to fetch the source video from
            filename: Name of the video (including file extension)
            start_seconds: Clip crop segment start timestamp
            duration_seconds: Crop duration length in seconds
            position: Fitting alignment focal crop positioning
            overwrite: Flag forcing output file generation overrides

        Returns:
            OrchestrationResult containing processed paths and parameters

        Raises:
            OrchestrationError: If staging or pipeline execution fails
        """
        # Build clean temporary folder outside the source repository tree
        parent_stage = self.temp_dir if self.temp_dir else Path(tempfile.gettempdir())
        
        # Safe isolation directory
        with tempfile.TemporaryDirectory(prefix="markaz_stage_", dir=parent_stage) as workspace:
            workspace_path = Path(workspace)
            
            # Step 1: Download files from S3 artifact URL
            try:
                staged_src = self.fetch_downloaded_artifact(artifact_url, filename, workspace_path)
            except Exception as e:
                raise OrchestrationError(f"Staging download artifact failed: {e}") from e
                
            # Step 2: Establish isolated local output file target path
            output_short_name = f"short_{Path(filename).stem}.mp4"
            staged_dst = workspace_path / "outputs" / output_short_name
            
            # Step 3: Call deterministic production engine
            try:
                meta = create_production_short(
                    input_path=staged_src,
                    output_path=staged_dst,
                    start_seconds=start_seconds,
                    duration_seconds=duration_seconds,
                    position=position,
                    overwrite=overwrite
                )
            except Exception as e:
                raise OrchestrationError(f"Orchestrated rendering engine process failed: {e}") from e
                
            # Copy final local output out from the temporary workspace if successful
            final_persistent_dst = parent_stage / output_short_name
            try:
                final_persistent_dst.parent.mkdir(parents=True, exist_ok=True)
                if final_persistent_dst.exists() and not overwrite:
                    raise OrchestrationError(f"Persistent output destination already exists: {final_persistent_dst}")
                shutil.copy2(staged_dst, final_persistent_dst)
            except Exception as e:
                raise OrchestrationError(f"Failed to copy final short output out of workspace: {e}") from e
                
            return OrchestrationResult(
                source_local_path=str(staged_src),
                output_local_path=str(final_persistent_dst),
                output_duration=meta.duration,
                output_width=meta.width,
                output_height=meta.height
            )

    def verify_remote_upload(self, file_metadata: dict, expected_filename: str) -> bool:
        """
        Post-upload helper confirming that upload target assertions match expectations.

        Ensures file exists, size is valid, and correct metadata formats.

        Args:
            file_metadata: Metadata dict returned from GOOGLEDRIVE_GET_FILE_METADATA
            expected_filename: Expected filename on Google Drive

        Returns:
            Boolean representing verification success status
        """
        if not file_metadata:
            return False
            
        file_id = file_metadata.get("id")
        name = file_metadata.get("name")
        mime_type = file_metadata.get("mimeType")
        size_str = file_metadata.get("size", "0")
        
        try:
            size = int(size_str)
        except ValueError:
            size = 0
            
        if not file_id:
            return False
        if name != expected_filename:
            return False
        if mime_type != "video/mp4":
            return False
        if size <= 0:
            return False
            
        return True
