"""Unit tests for the storage abstraction layer.

Verifies LocalStorage behaviors under missing directories, copies, and existence parameters.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from markaz.storage import LocalStorage, StorageError


def test_local_storage_file_exists_and_listing(tmp_path: Path):
    """Test LocalStorage assertion states and catalog indexing properties."""
    storage = LocalStorage(base_root=tmp_path)
    
    # Create test resources
    folder = tmp_path / "content"
    folder.mkdir()
    file_a = folder / "video1.mp4"
    file_b = folder / "video2.mp4"
    file_a.write_text("dummy track content a")
    file_b.write_text("dummy track content b")
    
    # Check assertions relative to base root
    assert storage.file_exists("content/video1.mp4") is True
    assert storage.file_exists("content/video_missing.mp4") is False
    
    # Check list indexing details
    files = storage.list_files("content")
    assert len(files) == 2
    assert any("video1.mp4" in f for p in files for f in [p])


def test_missing_directory_listing_error(tmp_path: Path):
    """Test that listing missing directory triggers StorageError exceptions."""
    storage = LocalStorage(base_root=tmp_path)
    with pytest.raises(StorageError):
        storage.list_files("completely_different_folder")


def test_upload_and_download_local_mechanism(tmp_path: Path):
    """Test safe simulated uploads and download actions executing correctly."""
    source_root = tmp_path / "src"
    target_root = tmp_path / "dst"
    source_root.mkdir()
    target_root.mkdir()
    
    local_source = source_root / "example.mp4"
    local_source.write_text("mock mp4 stream coding bytes")
    
    # Init storage anchor path
    storage = LocalStorage()
    
    # Test upload copy
    remote_target = target_root / "copied_target.mp4"
    uploaded_url = storage.upload_file(local_source, remote_target)
    assert Path(uploaded_url) == remote_target.resolve()
    assert remote_target.exists()
    assert remote_target.read_text() == "mock mp4 stream coding bytes"
    
    # Test download copy
    download_destination = source_root / "downloaded_target.mp4"
    downloaded_path = storage.download_file(remote_target, download_destination)
    assert downloaded_path.exists()
    assert downloaded_path.read_text() == "mock mp4 stream coding bytes"


def test_nonexistent_upload_target_error(tmp_path: Path):
    """Test that upload fails correctly with errors when source doesn't exist."""
    storage = LocalStorage()
    with pytest.raises(StorageError):
        storage.upload_file("imaginary_source_track.mp4", tmp_path / "dest.mp4")
