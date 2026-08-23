"""Local storage adapter implementation of StorageProvider.

Maintains basic filesystem operations conceptually modeled as generic uploads/downloads.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from .base import StorageError, StorageProvider


class LocalStorage(StorageProvider):
    """Storage adapter implementation operating on the local filesystem."""

    def __init__(self, base_root: str | Path | None = None) -> None:
        """
        Initialize LocalStorage with an optional base directory.

        Args:
            base_root: Optional directory context to anchor paths against
        """
        self.base_root = Path(base_root).resolve() if base_root else None

    def _resolve_path(self, path: str | Path) -> Path:
        """Helper to resolve paths relative to base root if set."""
        p = Path(path)
        if self.base_root and not p.is_absolute():
            return (self.base_root / p).resolve()
        return p.resolve()

    def list_files(self, folder: str | Path) -> list[str]:
        """
        List all file paths present under the target directory folder.

        Args:
            folder: Target folder folder paths lookup range

        Returns:
            List of matching file paths as absolute path strings
        """
        resolved_folder = self._resolve_path(folder)
        if not resolved_folder.exists():
            raise StorageError(f"Target folder does not exist: {resolved_folder}")
        if not resolved_folder.is_dir():
            raise StorageError(f"Target path is not a directory folder: {resolved_folder}")
            
        try:
            return [str(p.resolve()) for p in resolved_folder.iterdir() if p.is_file()]
        except Exception as e:
            raise StorageError(f"Failed to list local directory files: {e}") from e

    def download_file(self, source: str | Path, destination: str | Path) -> Path:
        """
        Download/copy remote storage item onto local destination file copy.

        Args:
            source: Source path on local storage copy
            destination: Path copying target

        Returns:
            Path resolving to destination location
        """
        resolved_src = self._resolve_path(source)
        resolved_dst = self._resolve_path(destination)
        
        if not resolved_src.exists():
            raise StorageError(f"Source file does not exist: {resolved_src}")
        if not resolved_src.is_file():
            raise StorageError(f"Source path is not a file: {resolved_src}")
            
        try:
            resolved_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(resolved_src, resolved_dst)
            return resolved_dst
        except Exception as e:
            raise StorageError(f"Filesystem copy download failed: {e}") from e

    def upload_file(self, source: str | Path, destination: str | Path) -> str:
        """
        Upload/copy local source video asset onto local path destination.

        Args:
            source: Local source file path
            destination: Local copying location

        Returns:
            Absolute destination path as string copy
        """
        resolved_src = self._resolve_path(source)
        resolved_dst = self._resolve_path(destination)
        
        if not resolved_src.exists():
            raise StorageError(f"Source upload target does not exist: {resolved_src}")
        if not resolved_src.is_file():
            raise StorageError(f"Source upload target is not a single file: {resolved_src}")
            
        try:
            resolved_dst.parent.mkdir(parents=True, exist_ok=True)
            # Safe copy handling for files vs complete paths
            target_file = resolved_dst / resolved_src.name if resolved_dst.is_dir() else resolved_dst
            shutil.copy2(resolved_src, target_file)
            return str(target_file.resolve())
        except Exception as e:
            raise StorageError(f"Filesystem copy upload failed: {e}") from e

    def file_exists(self, path: str | Path) -> bool:
        """
        Assert if a path exists under the local Storage adapter.

        Args:
            path: Target storage path search

        Returns:
            Boolean representing if file exists
        """
        try:
            return self._resolve_path(path).is_file()
        except Exception:
            return False
