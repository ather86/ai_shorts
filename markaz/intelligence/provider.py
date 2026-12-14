"""YouTube Analytics Provider contract and failure semantics.

Defines the decoupled protocol boundary for external analytics ingestion,
along with standard provider exception hierarchies.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional, Protocol, runtime_checkable

from markaz.intelligence.models import ChannelSnapshot, VideoMetrics


MARKAZ_SHORT_MAX_DURATION_SECONDS = 60.0


def classify_is_short(duration_seconds: float) -> bool:
    """Apply the deterministic Markaz short-form policy."""
    if duration_seconds < 0:
        raise ValueError("duration_seconds must not be negative")
    return duration_seconds <= MARKAZ_SHORT_MAX_DURATION_SECONDS


@dataclass(frozen=True)
class AnalyticsQuery:
    """Optional inclusive date range for date-scoped Analytics metrics.

    ``None`` means the provider may return current/lifetime public totals. A
    concrete range identifies Analytics metrics calculated for that range.
    """
    start_date: Optional[date] = None
    end_date: Optional[date] = None

    def __post_init__(self) -> None:
        if (self.start_date is None) != (self.end_date is None):
            raise ValueError("start_date and end_date must be supplied together")
        if self.start_date is not None and self.end_date is not None:
            if self.end_date < self.start_date:
                raise ValueError("end_date must not precede start_date")


class AnalyticsProviderError(Exception):
    """Base exception for all analytics provider errors."""
    pass


class AnalyticsProviderNotConfiguredError(AnalyticsProviderError):
    """Raised when an analytics provider is accessed without valid configuration."""
    pass


class AnalyticsProviderUnavailableError(AnalyticsProviderError):
    """Raised when an analytics provider service is unreachable or unavailable."""
    pass


@runtime_checkable
class YouTubeAnalyticsProvider(Protocol):
    """Protocol interface defining the contract for YouTube Analytics data ingestion.
    
    Acts as a clean, decoupled boundary between external data sources and
    the deterministic Markaz Content Intelligence analysis engine.
    """
    def get_channel_snapshot(self, query: Optional[AnalyticsQuery] = None) -> ChannelSnapshot:
        """Retrieve a high-level snapshot of the channel and its video metrics.
        
        Raises:
            AnalyticsProviderNotConfiguredError: If provider configuration is missing.
            AnalyticsProviderUnavailableError: If the underlying service is unreachable.
            AnalyticsProviderError: If metric retrieval fails.
        """
        ...

    def get_video_metrics(
        self, video_id: str, query: Optional[AnalyticsQuery] = None
    ) -> Optional[VideoMetrics]:
        """Fetch normalized analytics metrics for a specific video ID.
        
        Returns:
            VideoMetrics if found, None if the video does not exist in the dataset.
            
        Raises:
            AnalyticsProviderNotConfiguredError: If provider configuration is missing.
            AnalyticsProviderUnavailableError: If the underlying service is unreachable.
            AnalyticsProviderError: If metric retrieval fails.
        """
        ...

    def get_video_metrics_batch(
        self, video_ids: list[str], query: Optional[AnalyticsQuery] = None
    ) -> list[VideoMetrics]:
        """Fetch normalized analytics metrics for a batch of video IDs.
        
        Returns:
            List of VideoMetrics for all matched video IDs, in requested order.
            Unknown IDs are omitted. Duplicate requested IDs produce duplicate
            entries in the corresponding positions.
            
        Raises:
            AnalyticsProviderNotConfiguredError: If provider configuration is missing.
            AnalyticsProviderUnavailableError: If the underlying service is unreachable.
            AnalyticsProviderError: If metric retrieval fails.
        """
        ...


class MockYouTubeAnalyticsProvider:
    """In-memory deterministic provider satisfying YouTubeAnalyticsProvider protocol.
    
    Used for offline testing and verifying provider contract compliance
    without external network calls, tokens, or credentials.
    """
    def __init__(
        self,
        snapshot: Optional[ChannelSnapshot] = None,
        is_configured: bool = True,
        is_available: bool = True
    ) -> None:
        self.snapshot = snapshot
        self.is_configured = is_configured
        self.is_available = is_available

    def get_channel_snapshot(self, query: Optional[AnalyticsQuery] = None) -> ChannelSnapshot:
        if not self.is_configured or self.snapshot is None:
            raise AnalyticsProviderNotConfiguredError("Mock analytics provider is not configured.")
        if not self.is_available:
            raise AnalyticsProviderUnavailableError("Mock analytics provider service is unavailable.")
        return self.snapshot

    def get_video_metrics(
        self, video_id: str, query: Optional[AnalyticsQuery] = None
    ) -> Optional[VideoMetrics]:
        if not self.is_configured or self.snapshot is None:
            raise AnalyticsProviderNotConfiguredError("Mock analytics provider is not configured.")
        if not self.is_available:
            raise AnalyticsProviderUnavailableError("Mock analytics provider service is unavailable.")
        for video in self.snapshot.videos:
            if video.video_id == video_id:
                return video
        return None

    def get_video_metrics_batch(
        self, video_ids: list[str], query: Optional[AnalyticsQuery] = None
    ) -> list[VideoMetrics]:
        if not self.is_configured or self.snapshot is None:
            raise AnalyticsProviderNotConfiguredError("Mock analytics provider is not configured.")
        if not self.is_available:
            raise AnalyticsProviderUnavailableError("Mock analytics provider service is unavailable.")
        matched: list[VideoMetrics] = []
        for vid in video_ids:
            item = self.get_video_metrics(vid, query=query)
            if item is not None:
                matched.append(item)
        return matched
