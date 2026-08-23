"""Markaz storage abstraction package.

Enables decoupled list, read, and write boundaries for media management.
"""
from .base import StorageError, StorageProvider
from .local import LocalStorage

__all__ = [
    "StorageError",
    "StorageProvider",
    "LocalStorage",
]