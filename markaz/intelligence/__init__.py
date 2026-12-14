"""Markaz Content Intelligence package.

Provides deterministic YouTube video and channel content analysis. Exposes typed models,
evaluation score calculation logic, and comparative reporting engines.
"""
from __future__ import annotations

from markaz.intelligence.models import (
    VideoMetrics,
    ChannelSnapshot,
    ScoreBreakdown,
    AnalysisResult,
    ComparisonReport
)
from markaz.intelligence.models import RetentionPoint
from markaz.intelligence.scoring import calculate_video_scores
from markaz.intelligence.provider import (
    AnalyticsQuery,
    AnalyticsProviderError,
    AnalyticsProviderNotConfiguredError,
    AnalyticsProviderUnavailableError,
    MARKAZ_SHORT_MAX_DURATION_SECONDS,
    classify_is_short,
    YouTubeAnalyticsProvider,
    MockYouTubeAnalyticsProvider,
)
from markaz.intelligence.analyzer import (
    analyze_single_video,
    compare_videos,
    generate_human_readable_report
)

__all__ = [
    "VideoMetrics",
    "ChannelSnapshot",
    "ScoreBreakdown",
    "AnalysisResult",
    "ComparisonReport",
    "RetentionPoint",
    "calculate_video_scores",
    "AnalyticsQuery",
    "AnalyticsProviderError",
    "AnalyticsProviderNotConfiguredError",
    "AnalyticsProviderUnavailableError",
    "MARKAZ_SHORT_MAX_DURATION_SECONDS",
    "classify_is_short",
    "YouTubeAnalyticsProvider",
    "MockYouTubeAnalyticsProvider",
    "analyze_single_video",
    "compare_videos",
    "generate_human_readable_report"
]
