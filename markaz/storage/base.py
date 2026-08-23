"""Abstract base class define storage interfaces.

Ensures media engine acts completely agnostic to underlying storage layers.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class StorageError(Exception):
    """Base exception for all storage engine adapters."""
    pass


class StorageProvider(ABC):
    """Immutable interface enforcing storage adapter constraints."""

    @abstractmethod
    def list_files(self, folder: str | Path) -> list[str]:
        """
        List all file paths present under the target directory location.

        Args:
            folder: Root target lookup directory path string

        Returns:
            List of matching file paths as string paths

        Raises:
            StorageError: On connection, retrieval, or filesystem failure
        """
        pass

    @abstractmethod
    def download_file(self, source: str | Path, destination: str | Path) -> Path:
        """
        Download/copy remote storage item onto local destination file.

        Args:
            source: Source path on the storage provider
            destination: Target local saving destination path

        Returns:
            Path resolving to the locally downloaded file

        Raises:
            StorageError: On access or connection failures
        """
        pass

    @abstractmethod
    def upload_file(self, source: str | Path, destination: str | Path) -> str:
        """
        Upload/copy local video asset onto target remote storage path.

        Args:
            source: Local source file path
            destination: Remote target saving folder/file path

        Returns:
            String path representing remote uploaded file resource location

        Raises:
            StorageError: On write or permission failures
        """
        pass

    @abstractmethod
    def file_exists(self, path: str | Path) -> bool:
        """
        Assert if a path exists under the current storage provider.

        Args:
            path: Target storage path search

        Returns:
            Boolean representing if the asset exists
        """
        pass
