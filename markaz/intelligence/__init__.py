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
from markaz.intelligence.scoring import calculate_video_scores
from markaz.intelligence.analyzer import (
    YouTubeAnalyticsProvider,
    MockYouTubeAnalyticsProvider,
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
    "calculate_video_scores",
    "YouTubeAnalyticsProvider",
    "MockYouTubeAnalyticsProvider",
    "analyze_single_video",
    "compare_videos",
    "generate_human_readable_report"
]
