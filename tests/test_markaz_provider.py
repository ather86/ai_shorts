"""Unit tests for the YouTubeAnalyticsProvider protocol and failure semantics.

Tests provider protocol compliance, channel snapshot and video metrics retrieval,
failure semantics, and integration with the Phase 4A intelligence analyzer.
All tests run completely offline with synthetic fixtures.
"""
from __future__ import annotations

import unittest
from datetime import date, datetime, timezone
from typing import Optional

from markaz.intelligence.models import ChannelSnapshot, VideoMetrics
from markaz.intelligence.provider import (
    AnalyticsProviderError,
    AnalyticsProviderNotConfiguredError,
    AnalyticsProviderUnavailableError,
    AnalyticsQuery,
    MockYouTubeAnalyticsProvider,
    YouTubeAnalyticsProvider,
    classify_is_short,
)
from markaz.intelligence.analyzer import analyze_single_video, compare_videos


def _create_synthetic_video(video_id: str, title: str, views: int) -> VideoMetrics:
    """Helper to create a synthetic VideoMetrics object for provider tests."""
    return VideoMetrics(
        video_id=video_id,
        title=title,
        published_at=datetime(2026, 7, 1),
        duration_seconds=180.0,
        views=views,
        is_short=False,
        is_public=True,
        likes=int(views * 0.04),
        comments=int(views * 0.005),
        watch_time_hours=views * 0.05,
        average_view_duration_seconds=90.0,
        average_percentage_viewed=50.0,
        impressions=views * 10,
        impressions_ctr=6.0,
        subscribers_gained=int(views * 0.01),
        traffic_sources={"Browse Features": 0.6, "Search": 0.4}
    )


def _create_synthetic_snapshot() -> ChannelSnapshot:
    """Helper to create a synthetic ChannelSnapshot for provider tests."""
    v1 = _create_synthetic_video("vid_1", "Tera Hi Raha - Track", 20000)
    v2 = _create_synthetic_video("vid_2", "Dilon Mein Khwab Jage - Track", 5000)
    v3 = _create_synthetic_video("vid_3", "Catalogue Piece", 1000)
    return ChannelSnapshot(
        captured_at=datetime(2026, 8, 24, tzinfo=timezone.utc),
        subscriber_count=3500,
        public_video_count=3,
        total_views=26000,
        videos=[v1, v2, v3]
    )


class TestYouTubeAnalyticsProviderContract(unittest.TestCase):
    """Tests for the YouTubeAnalyticsProvider protocol contract."""

    def test_protocol_runtime_check(self) -> None:
        """Verify that MockYouTubeAnalyticsProvider satisfies the runtime checkable protocol."""
        provider = MockYouTubeAnalyticsProvider(_create_synthetic_snapshot())
        self.assertIsInstance(provider, YouTubeAnalyticsProvider)

    def test_custom_duck_typed_provider(self) -> None:
        """Verify a custom class implementing the protocol satisfies YouTubeAnalyticsProvider."""
        class CustomProvider:
            def get_channel_snapshot(self) -> ChannelSnapshot:
                return _create_synthetic_snapshot()

            def get_video_metrics(self, video_id: str) -> Optional[VideoMetrics]:
                return _create_synthetic_video(video_id, "Custom Video", 100)

            def get_video_metrics_batch(self, video_ids: list[str]) -> list[VideoMetrics]:
                return [_create_synthetic_video(vid, f"Custom {vid}", 100) for vid in video_ids]

        custom = CustomProvider()
        self.assertIsInstance(custom, YouTubeAnalyticsProvider)

    def test_successful_channel_snapshot_retrieval(self) -> None:
        """Verify successful retrieval of a ChannelSnapshot."""
        snapshot = _create_synthetic_snapshot()
        provider = MockYouTubeAnalyticsProvider(snapshot)
        result = provider.get_channel_snapshot()

        self.assertEqual(result.subscriber_count, 3500)
        self.assertEqual(result.public_video_count, 3)
        self.assertEqual(result.total_views, 26000)
        self.assertEqual(len(result.videos), 3)

    def test_successful_single_video_retrieval(self) -> None:
        """Verify successful retrieval of individual video metrics."""
        snapshot = _create_synthetic_snapshot()
        provider = MockYouTubeAnalyticsProvider(snapshot)

        video = provider.get_video_metrics("vid_1")
        self.assertIsNotNone(video)
        self.assertEqual(video.video_id, "vid_1")
        self.assertEqual(video.title, "Tera Hi Raha - Track")
        self.assertEqual(video.views, 20000)

        missing = provider.get_video_metrics("non_existent_id")
        self.assertIsNone(missing)

    def test_successful_multi_video_retrieval(self) -> None:
        """Verify batch retrieval preserves order, omits missing IDs, and repeats duplicates."""
        snapshot = _create_synthetic_snapshot()
        provider = MockYouTubeAnalyticsProvider(snapshot)

        videos = provider.get_video_metrics_batch(["vid_3", "vid_unknown", "vid_1", "vid_3"])
        self.assertEqual([v.video_id for v in videos], ["vid_3", "vid_1", "vid_3"])

    def test_analytics_query_validation(self) -> None:
        """Verify date-range requests distinguish scoped Analytics data from totals."""
        query = AnalyticsQuery(date(2026, 1, 1), date(2026, 1, 31))
        provider = MockYouTubeAnalyticsProvider(_create_synthetic_snapshot())
        self.assertEqual(provider.get_channel_snapshot(query).subscriber_count, 3500)
        with self.assertRaises(ValueError):
            AnalyticsQuery(date(2026, 2, 1), date(2026, 1, 31))
        with self.assertRaises(ValueError):
            AnalyticsQuery(date(2026, 1, 1), None)

    def test_canonical_percentage_and_retention_units(self) -> None:
        """Verify percentage points are canonical and retention points have a stable shape."""
        video = _create_synthetic_video("units", "Units", 100)
        video.impressions_ctr = 10.0
        video.average_percentage_viewed = 65.5
        video.retention_data = [
            {"elapsed_percentage": 0.0, "audience_percentage": 100.0},
            {"elapsed_percentage": 50.0, "audience_percentage": 65.5},
        ]
        self.assertEqual(video.impressions_ctr, 10.0)
        self.assertEqual(video.average_percentage_viewed, 65.5)
        self.assertEqual(video.retention_data[1]["audience_percentage"], 65.5)
        with self.assertRaises(ValueError):
            VideoMetrics(
                video_id="invalid",
                title="Invalid",
                published_at=datetime(2026, 7, 1),
                duration_seconds=30.0,
                views=1,
                is_short=False,
                is_public=True,
                impressions_ctr=100.1,
            )
        with self.assertRaises(ValueError):
            VideoMetrics(
                video_id="invalid_retention",
                title="Invalid retention",
                published_at=datetime(2026, 7, 1),
                duration_seconds=30.0,
                views=1,
                is_short=True,
                is_public=True,
                retention_data=[{"elapsed_percentage": 50.0, "audience_percentage": 100.1}],
            )

    def test_markaz_short_classification_policy(self) -> None:
        """Verify the explicit 60-second Markaz policy and negative-duration validation."""
        self.assertTrue(classify_is_short(60.0))
        self.assertFalse(classify_is_short(60.01))
        with self.assertRaises(ValueError):
            classify_is_short(-1.0)

    def test_naive_snapshot_timestamp_rejected(self) -> None:
        """Verify captured_at must be timezone-aware UTC."""
        with self.assertRaises(ValueError):
            ChannelSnapshot(
                captured_at=datetime(2026, 8, 24),
                subscriber_count=1,
                public_video_count=0,
                total_views=0,
            )

    def test_provider_not_configured_behavior(self) -> None:
        """Verify that accessing an unconfigured provider raises AnalyticsProviderNotConfiguredError."""
        provider_none = MockYouTubeAnalyticsProvider(None)
        with self.assertRaises(AnalyticsProviderNotConfiguredError):
            provider_none.get_channel_snapshot()

        with self.assertRaises(AnalyticsProviderNotConfiguredError):
            provider_none.get_video_metrics("vid_1")

        with self.assertRaises(AnalyticsProviderNotConfiguredError):
            provider_none.get_video_metrics_batch(["vid_1"])

        provider_unconfigured = MockYouTubeAnalyticsProvider(_create_synthetic_snapshot(), is_configured=False)
        with self.assertRaises(AnalyticsProviderNotConfiguredError):
            provider_unconfigured.get_channel_snapshot()

    def test_provider_unavailable_behavior(self) -> None:
        """Verify that provider service unavailability raises AnalyticsProviderUnavailableError."""
        provider = MockYouTubeAnalyticsProvider(_create_synthetic_snapshot(), is_available=False)
        with self.assertRaises(AnalyticsProviderUnavailableError):
            provider.get_channel_snapshot()

        with self.assertRaises(AnalyticsProviderUnavailableError):
            provider.get_video_metrics("vid_1")

        with self.assertRaises(AnalyticsProviderUnavailableError):
            provider.get_video_metrics_batch(["vid_1"])

    def test_exception_hierarchy(self) -> None:
        """Verify exception inheritance relationships."""
        self.assertTrue(issubclass(AnalyticsProviderNotConfiguredError, AnalyticsProviderError))
        self.assertTrue(issubclass(AnalyticsProviderUnavailableError, AnalyticsProviderError))
        self.assertTrue(issubclass(AnalyticsProviderError, Exception))

    def test_compatibility_with_intelligence_analyzer(self) -> None:
        """Verify Phase 4A analyzer functions seamlessly consume data from the provider contract."""
        snapshot = _create_synthetic_snapshot()
        provider = MockYouTubeAnalyticsProvider(snapshot)

        # Single video analysis from provider output
        video_1 = provider.get_video_metrics("vid_1")
        self.assertIsNotNone(video_1)
        single_result = analyze_single_video(video_1)
        self.assertEqual(single_result.video_id, "vid_1")
        self.assertIsNotNone(single_result.performance_score)

        # Batch comparison from provider output
        all_videos = provider.get_video_metrics_batch(["vid_1", "vid_2", "vid_3"])
        report = compare_videos(all_videos)
        self.assertEqual(report.baseline_video.video_id, "vid_1")
        self.assertEqual(len(report.comparison_videos), 2)
        self.assertTrue(len(report.strongest_signals) > 0)
