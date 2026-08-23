"""Unit tests for Composio and agent orchestrator tracking systems.

Validates S3 artifact parsing, staging workspaces, processes, and verification loops.
"""
from __future__ import annotations

import tempfile
import urllib.request
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from markaz.orchestration import MarkazOrchestrator, OrchestrationError


@pytest.fixture
def mock_urlopen():
    """Mocks standard urllib urlopen connections to capture download packets."""
    with patch("urllib.request.urlopen") as mock_url:
        mock_response = MagicMock()
        mock_response.read.side_effect = [b"mock video data packet stream", b""]
        mock_response.__enter__.return_value = mock_response
        # Copy-fileobj handles loops via sequential stream packets
        mock_url.return_value = mock_response
        yield mock_url


def test_download_s3_artifact_locally(mock_urlopen, tmp_path: Path):
    """Test that S3 artifact fetch streams correct packets to disk."""
    orchestrator = MarkazOrchestrator()
    staged_file = orchestrator.fetch_downloaded_artifact(
        artifact_url="https://s3.amazonaws.com/temporary-composio-video.mp4",
        filename="source_video.mp4",
        target_dir=tmp_path
    )
    
    assert staged_file.exists()
    assert staged_file.name == "source_video.mp4"
    assert staged_file.read_bytes() == b"mock video data packet stream"


def test_download_failed_connection(tmp_path: Path):
    """Test that connection error unblocks the pipeline by raising OrchestrationError."""
    orchestrator = MarkazOrchestrator()
    with pytest.raises(OrchestrationError):
        # Providing incorrect URL protocol triggers native client errors
        orchestrator.fetch_downloaded_artifact(
            artifact_url="invalid-host-protocol://error_segment",
            filename="source_video.mp4",
            target_dir=tmp_path
        )


def test_verify_remote_upload_parameters():
    """Test verification checks succeed only against valid API dictionary entries."""
    orchestrator = MarkazOrchestrator()
    
    valid_record = {
        "id": "1y86fdHJ9as_GD_nodeID",
        "name": "short_Dilon_Mein_Khwab_Jage.mp4",
        "mimeType": "video/mp4",
        "size": "1537248"
    }
    
    invalid_name_record = {
        "id": "1y86fdHJ9as_GD_nodeID",
        "name": "unrelated_video.mp4",
        "mimeType": "video/mp4",
        "size": "1537248"
    }
    
    invalid_mimetype_record = {
        "id": "1y86fdHJ9as_GD_nodeID",
        "name": "short_Dilon_Mein_Khwab_Jage.mp4",
        "mimeType": "application/json",
        "size": "100"
    }
    
    assert orchestrator.verify_remote_upload(valid_record, "short_Dilon_Mein_Khwab_Jage.mp4") is True
    assert orchestrator.verify_remote_upload(invalid_name_record, "short_Dilon_Mein_Khwab_Jage.mp4") is False
    assert orchestrator.verify_remote_upload(invalid_mimetype_record, "short_Dilon_Mein_Khwab_Jage.mp4") is False


@patch("markaz.orchestration.orchestrator.create_production_short")
def test_full_orchestrated_processing_flow(mock_production, mock_urlopen, tmp_path: Path):
    """Test full staging download -> local render process orchestrator workflow."""
    # Mock return values for production renderer step
    mock_meta = MagicMock()
    mock_meta.duration = 10.0
    mock_meta.width = 1080
    mock_meta.height = 1920
    mock_production.return_value = mock_meta
    
    # Side-effect mimicking create_production_short creating the output file
    def side_effect(input_path, output_path, **kwargs):
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"final short video content")
        return mock_meta
        
    mock_production.side_effect = side_effect
    
    # Run orchestrator within an isolated temporary staging location
    orchestrator = MarkazOrchestrator(temp_dir=tmp_path)
    result = orchestrator.process_staged_video(
        artifact_url="https://s3.temporary-composio.mp4",
        filename="source_video.mp4",
        start_seconds=10.0,
        duration_seconds=15.0,
        position="center"
    )
    
    assert Path(result.output_local_path).exists()
    assert result.output_duration == 10.0
    assert result.output_width == 1080
    assert result.output_height == 1920
    mock_production.assert_called_once()
