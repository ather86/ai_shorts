"""Data models for Markaz Content Intelligence.

Defines the typed representations for YouTube/channel metrics, analysis results,
and structured comparison reports.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class VideoMetrics:
    """Detailed performance metrics for a single YouTube video.
    
    All numeric metrics representing analytical quantities beyond raw public counts
    are optional, defaulting to None to explicitly represent unavailable/missing data.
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
    average_percentage_viewed: Optional[float] = None  # e.g. 65.5 for 65.5% or 0.655
    impressions: Optional[int] = None
    impressions_ctr: Optional[float] = None  # e.g. 5.2 for 5.2% or 0.052
    subscribers_gained: Optional[int] = None
    traffic_sources: Optional[dict[str, float]] = None
    retention_data: Optional[list[dict[str, Any]]] = None


@dataclass
class ChannelSnapshot:
    """High-level snapshot of YouTube channel performance at a point in time."""
    captured_at: datetime
    subscriber_count: int
    public_video_count: int
    total_views: int
    videos: list[VideoMetrics] = field(default_factory=list)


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
