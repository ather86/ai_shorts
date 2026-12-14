"""Data models for Markaz Content Intelligence.

Defines the typed representations for YouTube/channel metrics, analysis results,
and structured comparison reports.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, TypedDict


class RetentionPoint(TypedDict):
    """A normalized audience-retention point.

    Both values use percentage points: 65.5 means 65.5 percent.
    """
    elapsed_percentage: float
    audience_percentage: float


@dataclass
class VideoMetrics:
    """Detailed performance metrics for a single YouTube video.
    
    All numeric metrics representing analytical quantities beyond raw public counts
    are optional, defaulting to None to explicitly represent unavailable/missing data.
    ``impressions_ctr``, ``average_percentage_viewed``, and retention percentages
    use percentage points consistently: 10.0 means 10%, never 0.10.

    ``views``, ``likes``, and ``comments`` are one consistent count scope per
    provider response. The current model does not carry a scope field; providers
    must not silently mix lifetime public counts with date-scoped Analytics counts.
    """
    video_id: str
    title: str
    published_at: datetime | str
    duration_seconds: float
    views: int
    is_short: bool
    is_public: bool
    likes: Optional[int] = None
    comments: Optional[int] = None
    watch_time_hours: Optional[float] = None
    average_view_duration_seconds: Optional[float] = None
    average_percentage_viewed: Optional[float] = None  # Percentage points: 65.5 means 65.5%
    impressions: Optional[int] = None
    impressions_ctr: Optional[float] = None  # Percentage points: 5.2 means 5.2%
    subscribers_gained: Optional[int] = None
    traffic_sources: Optional[dict[str, float]] = None
    retention_data: Optional[list[RetentionPoint]] = None

    def __post_init__(self) -> None:
        """Reject non-canonical percentage representations at the model boundary."""
        for field_name in ("average_percentage_viewed", "impressions_ctr"):
            value = getattr(self, field_name)
            if value is not None and not 0.0 <= value <= 100.0:
                raise ValueError(f"{field_name} must be percentage points between 0 and 100")
        if self.retention_data is not None:
            for point in self.retention_data:
                if not 0.0 <= point["elapsed_percentage"] <= 100.0:
                    raise ValueError("retention elapsed_percentage must be between 0 and 100")
                if not 0.0 <= point["audience_percentage"] <= 100.0:
                    raise ValueError("retention audience_percentage must be between 0 and 100")


@dataclass
class ChannelSnapshot:
    """High-level snapshot captured at a timezone-aware UTC instant.

    The channel count fields remain required for backward compatibility. A provider
    that cannot obtain one should fail rather than invent a value; optional channel
    statistics can be added in a future version if real API behavior requires it.
    """
    captured_at: datetime
    subscriber_count: int
    public_video_count: int
    total_views: int
    videos: list[VideoMetrics] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Require snapshot capture timestamps to be timezone-aware UTC."""
        if self.captured_at.tzinfo is None or self.captured_at.utcoffset() is None:
            raise ValueError("captured_at must be timezone-aware UTC")
        if self.captured_at.utcoffset() != timezone.utc.utcoffset(self.captured_at):
            raise ValueError("captured_at must use UTC")


@dataclass
class ScoreBreakdown:
    """Granular components explaining how video performance is measured."""
    packaging_score: Optional[float] = None
    engagement_score: Optional[float] = None
    viewer_response_score: Optional[float] = None
    discovery_score: Optional[float] = None
    composite_score: Optional[float] = None
    derivation_details: dict[str, str] = field(default_factory=dict)


@dataclass
class AnalysisResult:
    """Insights and individual score breakdown derived from a video's metrics."""
    video_id: str
    performance_score: Optional[float]
    strengths: list[str] = field(default_factory=list)
    weaknesses: list[str] = field(default_factory=list)
    missing_metrics: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    component_scores: Optional[ScoreBreakdown] = None


@dataclass
class ComparisonReport:
    """Structured comparison report between a baseline video and comparator videos."""
    baseline_video: VideoMetrics
    comparison_videos: list[VideoMetrics]
    metric_comparison: dict[str, Any]
    strongest_signals: list[str] = field(default_factory=list)
    weakest_signals: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    confidence_notes: list[str] = field(default_factory=list)
