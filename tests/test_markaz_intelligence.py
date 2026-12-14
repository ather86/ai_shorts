"""Unit tests for Markaz Content Intelligence module.

Covers scoring rules, missing metric exclusions, classifications,
zero limits, comparative logic, and deterministic outputs.
All execution is strictly offline with synthetic fixtures.
"""
from __future__ import annotations

import subprocess
import sys
import unittest
from datetime import datetime, timezone
from markaz.intelligence.models import VideoMetrics, ChannelSnapshot
from markaz.intelligence.scoring import calculate_video_scores
from markaz.intelligence.analyzer import (
    analyze_single_video,
    compare_videos,
    generate_human_readable_report,
    MockYouTubeAnalyticsProvider
)


# ---------------------------------------------------------------------------
# Named synthetic fixtures
# ---------------------------------------------------------------------------

def fixture_tera_hi_raha() -> VideoMetrics:
    """Synthetic fixture representing 'Tera Hi Raha' for offline testing."""
    return VideoMetrics(
        video_id="tera_hi_raha",
        title="Tera Hi Raha - Single",
        published_at=datetime(2026, 1, 15, 12, 0),
        duration_seconds=300.0,
        views=50000,
        is_short=False,
        is_public=True,
        likes=2000,
        comments=100,
        watch_time_hours=2500.0,
        average_view_duration_seconds=180.0,
        average_percentage_viewed=60.0,
        impressions=500000,
        impressions_ctr=10.0,
        subscribers_gained=500,
        traffic_sources={"Browse Features": 25000.0, "YouTube Search": 15000.0, "External": 10000.0}
    )


def fixture_dilon_mein_khwab_jage() -> VideoMetrics:
    """Synthetic fixture representing 'Dilon Mein Khwab Jage' for offline testing."""
    return VideoMetrics(
        video_id="dilon_mein_khwab_jage",
        title="Dilon Mein Khwab Jage",
        published_at=datetime(2026, 2, 10, 14, 30),
        duration_seconds=280.0,
        views=5000,
        is_short=False,
        is_public=True,
        likes=100,
        comments=10,
        watch_time_hours=100.0,
        average_view_duration_seconds=144.0,
        average_percentage_viewed=40.0,
        impressions=100000,
        impressions_ctr=5.0,
        subscribers_gained=20,
        traffic_sources={"External": 3000.0, "Direct": 2000.0}
    )


def synthetic_video_metrics(**overrides) -> VideoMetrics:
    """Factory for a generic synthetic VideoMetrics with sensible defaults."""
    defaults = dict(
        video_id="synth_v1",
        title="Synthetic Test Video",
        published_at=datetime(2026, 6, 1),
        duration_seconds=120.0,
        views=1000,
        is_short=False,
        is_public=True,
        likes=40,
        comments=5,
        watch_time_hours=4.0,
        average_view_duration_seconds=60.0,
        average_percentage_viewed=50.0,
        impressions=10000,
        impressions_ctr=5.5,
        subscribers_gained=10,
        traffic_sources={"Browse Features": 500.0, "External": 500.0}
    )
    defaults.update(overrides)
    return VideoMetrics(**defaults)


def mock_channel_snapshot(*videos: VideoMetrics) -> ChannelSnapshot:
    """Returns a synthetic ChannelSnapshot wrapping the supplied videos."""
    return ChannelSnapshot(
        captured_at=datetime(2026, 8, 24),
        subscriber_count=5000,
        public_video_count=len(videos),
        total_views=sum(v.views for v in videos),
        videos=list(videos)
    )


# ---------------------------------------------------------------------------
# Test cases
# ---------------------------------------------------------------------------

class TestMarkazIntelligence(unittest.TestCase):
    """Offline unit tests for content intelligence scoring and comparative analysis."""

    def test_complete_metric_set_long_form(self) -> None:
        """1. Complete metric set: all components should be computed for long-form."""
        video = synthetic_video_metrics(
            video_id="lf_complete",
            views=1000,
            likes=100,
            comments=10,
            watch_time_hours=100.0,
            average_view_duration_seconds=300.0,
            average_percentage_viewed=50.0,
            impressions=10000,
            impressions_ctr=10.0,
            subscribers_gained=20,
            traffic_sources={"Browse Features": 500.0, "YouTube Search": 300.0, "Direct": 200.0}
        )
        scores = calculate_video_scores(video)

        self.assertIsNotNone(scores.packaging_score)
        self.assertIsNotNone(scores.engagement_score)
        self.assertIsNotNone(scores.viewer_response_score)
        self.assertIsNotNone(scores.discovery_score)
        self.assertIsNotNone(scores.composite_score)
        self.assertTrue(scores.packaging_score >= 95.0)
        self.assertTrue(scores.engagement_score >= 95.0)
        self.assertTrue(scores.viewer_response_score >= 95.0)

    def test_missing_ctr(self) -> None:
        """2. Missing CTR: packaging component must be excluded; flagged in missing_metrics."""
        video = synthetic_video_metrics(impressions_ctr=None)
        scores = calculate_video_scores(video)
        self.assertIsNone(scores.packaging_score)
        self.assertIn("Packaging Score is excluded", scores.derivation_details["Packaging"])

        analysis = analyze_single_video(video)
        self.assertIn("impressions_ctr", analysis.missing_metrics)

    def test_missing_retention(self) -> None:
        """3. Missing retention: engagement still computes from other sub-components; APV flagged."""
        video = synthetic_video_metrics(average_percentage_viewed=None)
        scores = calculate_video_scores(video)
        self.assertIsNotNone(scores.engagement_score)

        analysis = analyze_single_video(video)
        self.assertIn("average_percentage_viewed", analysis.missing_metrics)

    def test_missing_watch_time(self) -> None:
        """4. Missing watch_time_hours: engagement still computes from APV/AVD; WTH flagged."""
        video = synthetic_video_metrics(watch_time_hours=None)
        scores = calculate_video_scores(video)
        self.assertIsNotNone(scores.engagement_score)

        analysis = analyze_single_video(video)
        self.assertIn("watch_time_hours", analysis.missing_metrics)

    def test_short_vs_long_form_classification(self) -> None:
        """5. Benchmark shift: same AVD scores higher for Shorts than Long-form."""
        short_video = synthetic_video_metrics(
            video_id="s_vid", is_short=True, duration_seconds=30.0,
            average_view_duration_seconds=20.0,
            average_percentage_viewed=None, watch_time_hours=None
        )
        long_video = synthetic_video_metrics(
            video_id="lf_vid", is_short=False, duration_seconds=300.0,
            average_view_duration_seconds=20.0,
            average_percentage_viewed=None, watch_time_hours=None
        )
        short_scores = calculate_video_scores(short_video)
        long_scores = calculate_video_scores(long_video)
        self.assertTrue(short_scores.engagement_score > long_scores.engagement_score)

    def test_zero_view_video(self) -> None:
        """6. Zero views: viewer response must be excluded, not crash."""
        video = synthetic_video_metrics(views=0, likes=0, comments=0, subscribers_gained=0)
        scores = calculate_video_scores(video)
        self.assertIsNone(scores.viewer_response_score)
        self.assertIn("Views is 0", scores.derivation_details["Viewer Response"])

    def test_zero_impression_video(self) -> None:
        """7. Zero impressions: packaging score must be 0.0, not crash."""
        video = synthetic_video_metrics(impressions=0, impressions_ctr=10.0)
        scores = calculate_video_scores(video)
        self.assertEqual(scores.packaging_score, 0.0)

    def test_comparison_of_two_videos(self) -> None:
        """8. Compare two fully populated videos using named fixtures."""
        v1 = fixture_tera_hi_raha()
        v2 = fixture_dilon_mein_khwab_jage()

        report = compare_videos([v1, v2])
        self.assertEqual(report.baseline_video.video_id, "tera_hi_raha")
        self.assertEqual(len(report.comparison_videos), 1)

        outperform_signals = [s for s in report.strongest_signals if "outperformed" in s]
        self.assertTrue(len(outperform_signals) > 0)

        text_report = generate_human_readable_report(report)
        self.assertIn("MARKAZ CONTENT INTELLIGENCE", text_report)
        self.assertIn("SUPPORTED SIGNALS", text_report)

    def test_comparison_with_incomplete_metrics(self) -> None:
        """9. Comparison where CTR is absent on both videos: flagged as insufficient data."""
        v1 = fixture_tera_hi_raha()
        v2 = fixture_dilon_mein_khwab_jage()
        v1 = VideoMetrics(**{**v1.__dict__, "impressions_ctr": None, "impressions": None})
        v2 = VideoMetrics(**{**v2.__dict__, "impressions_ctr": None, "impressions": None})

        report = compare_videos([v1, v2])
        ctr_notes = [n for n in report.confidence_notes if "CTR" in n or "click-through" in n]
        self.assertTrue(len(ctr_notes) > 0)
        self.assertTrue(any("Insufficient data" in note for note in ctr_notes))

    def test_deterministic_scoring(self) -> None:
        """10. Identical inputs must always produce identical outputs."""
        video = synthetic_video_metrics()
        score1 = calculate_video_scores(video)
        score2 = calculate_video_scores(video)

        self.assertEqual(score1.packaging_score, score2.packaging_score)
        self.assertEqual(score1.engagement_score, score2.engagement_score)
        self.assertEqual(score1.viewer_response_score, score2.viewer_response_score)
        self.assertEqual(score1.composite_score, score2.composite_score)

    def test_mock_provider_and_network_boundary(self) -> None:
        """11. MockYouTubeAnalyticsProvider operates fully offline with no external calls."""
        v1 = synthetic_video_metrics()
        snapshot = mock_channel_snapshot(v1)

        provider = MockYouTubeAnalyticsProvider(snapshot)
        retrieved = provider.get_channel_snapshot()
        self.assertEqual(retrieved.subscriber_count, snapshot.subscriber_count)

        fetched = provider.get_video_metrics(v1.video_id)
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.title, v1.title)

        missing = provider.get_video_metrics("nonexistent_id")
        self.assertIsNone(missing)

    def test_cli_no_provider_does_not_output_synthetic_metrics(self) -> None:
        """12. CLI must display no-provider message and zero synthetic metric values."""
        result = subprocess.run(
            [sys.executable, "-m", "markaz", "intelligence"],
            capture_output=True,
            text=True
        )
        self.assertEqual(result.returncode, 0)
        output = result.stdout

        self.assertIn("No live YouTube analytics provider is configured", output)
        self.assertIn("No synthetic metrics will be displayed", output)

        # These values must never appear in the no-provider production CLI output
        for forbidden in ["45,000", "450,000", "2,250", "55.5%", "12,000", "50,000"]:
            self.assertNotIn(forbidden, output, msg=f"Synthetic value '{forbidden}' found in CLI output.")


class TestMarkazIntelligence(unittest.TestCase):
    """Offline unit tests for content intelligence scoring and comparative analysis."""

    def test_complete_metric_set_long_form(self) -> None:
        """1. Test scoring with a completely populated metric set for long-form."""
        video = VideoMetrics(
            video_id="lf_complete",
            title="Sujood Devotion Long-form",
            published_at=datetime(2026, 5, 1),
            duration_seconds=600.0,  # 10m
            views=1000,
            is_short=False,
            is_public=True,
            likes=100,  # 10% (excellent)
            comments=10,  # 1% (excellent)
            watch_time_hours=100.0,
            average_view_duration_seconds=300.0,  # 5m
            average_percentage_viewed=50.0,  # 50% (excellent)
            impressions=10000,
            impressions_ctr=10.0,  # 10% (excellent)
            subscribers_gained=20,  # 2% (excellent)
            traffic_sources={
                "Browse Features": 500.0,
                "YouTube Search": 300.0,
                "Direct": 200.0
            }
        )
        scores = calculate_video_scores(video)
        
        self.assertIsNotNone(scores.packaging_score)
        self.assertIsNotNone(scores.engagement_score)
        self.assertIsNotNone(scores.viewer_response_score)
        self.assertIsNotNone(scores.discovery_score)
        self.assertIsNotNone(scores.composite_score)
        
        # Check exceptional thresholds hit approx 100
        self.assertTrue(scores.packaging_score >= 95.0)
        self.assertTrue(scores.engagement_score >= 95.0)
        self.assertTrue(scores.viewer_response_score >= 95.0)

    def test_missing_ctr(self) -> None:
        """2. Test scoring when impressions_ctr or impressions are missing."""
        video = VideoMetrics(
            video_id="missing_ctr",
            title="Title Test",
            published_at="2026-05-01T12:00:00",
            duration_seconds=200.0,
            views=500,
            is_short=False,
            is_public=True,
            impressions=2000,
            impressions_ctr=None  # CTR missing
        )
        
        scores = calculate_video_scores(video)
        self.assertIsNone(scores.packaging_score)
        self.assertIn("Packaging Score is excluded", scores.derivation_details["Packaging"])
        
        analysis = analyze_single_video(video)
        self.assertIn("impressions_ctr", analysis.missing_metrics)

    def test_missing_retention(self) -> None:
        """3. Test scoring with missing retention (average_percentage_viewed)."""
        video = VideoMetrics(
            video_id="missing_ret",
            title="Title Test",
            published_at=datetime.now(),
            duration_seconds=120.0,
            views=100,
            is_short=False,
            is_public=True,
            average_view_duration_seconds=60.0,
            average_percentage_viewed=None,  # missing retention
            watch_time_hours=5.0
        )
        scores = calculate_video_scores(video)
        # Engagement score compiles because other components (AVD, Watch Time) are available
        self.assertIsNotNone(scores.engagement_score)
        
        analysis = analyze_single_video(video)
        self.assertIn("average_percentage_viewed", analysis.missing_metrics)

    def test_missing_watch_time(self) -> None:
        """4. Test scoring with missing watch_time_hours."""
        video = VideoMetrics(
            video_id="missing_wt",
            title="Title Test",
            published_at=datetime.now(),
            duration_seconds=120.0,
            views=100,
            is_short=False,
            is_public=True,
            average_view_duration_seconds=60.0,
            average_percentage_viewed=50.0,
            watch_time_hours=None  # missing watch time
        )
        scores = calculate_video_scores(video)
        self.assertIsNotNone(scores.engagement_score)
        
        analysis = analyze_single_video(video)
        self.assertIn("watch_time_hours", analysis.missing_metrics)

    def test_short_vs_long_form_classification(self) -> None:
        """5. Test benchmark shifting for Shorts vs Long-form videos."""
        # AVD of 20 seconds is extremely strong for a Short (target 25s) -> 80 score
        # but very weak for a Long-form video (target 300s) -> 6 score
        short_video = VideoMetrics(
            video_id="s_vid",
            title="Short Cut",
            published_at=datetime.now(),
            duration_seconds=30.0,
            views=100,
            is_short=True,
            is_public=True,
            average_view_duration_seconds=20.0
        )
        
        long_video = VideoMetrics(
            video_id="lf_vid",
            title="Long Feature",
            published_at=datetime.now(),
            duration_seconds=300.0,
            views=100,
            is_short=False,
            is_public=True,
            average_view_duration_seconds=20.0
        )
        
        short_scores = calculate_video_scores(short_video)
        long_scores = calculate_video_scores(long_video)
        
        self.assertTrue(short_scores.engagement_score > long_scores.engagement_score)

    def test_zero_view_video(self) -> None:
        """6. Test robust handling of zero-view videos to prevent ZeroDivisionError."""
        video = VideoMetrics(
            video_id="zero_views",
            title="Unseen Masterpiece",
            published_at=datetime.now(),
            duration_seconds=180.0,
            views=0,  # Zero views
            is_short=False,
            is_public=True,
            likes=0,
            comments=0,
            subscribers_gained=0
        )
        # Should not crash on Division by Zero
        scores = calculate_video_scores(video)
        self.assertIsNone(scores.viewer_response_score)
        self.assertIn("Views is 0", scores.derivation_details["Viewer Response"])

    def test_zero_impression_video(self) -> None:
        """7. Test robust handling of zero-impression videos."""
        video = VideoMetrics(
            video_id="zero_impressions",
            title="Shadowbanned",
            published_at=datetime.now(),
            duration_seconds=180.0,
            views=0,
            is_short=False,
            is_public=True,
            impressions=0,
            impressions_ctr=10.0
        )
        scores = calculate_video_scores(video)
        self.assertEqual(scores.packaging_score, 0.0)

    def test_comparison_of_two_videos(self) -> None:
        """8. Test comparing two fully populated videos."""
        v1 = VideoMetrics(
            video_id="tera_hi_raha",
            title="Tera Hi Raha - Single",
            published_at=datetime.now(),
            duration_seconds=300.0,
            views=50000,
            is_short=False,
            is_public=True,
            likes=2000,
            comments=100,
            watch_time_hours=2500.0,
            average_percentage_viewed=60.0,
            impressions=500000,
            impressions_ctr=10.0,
            subscribers_gained=500,
            traffic_sources={"Browse Features": 1.0}
        )
        v2 = VideoMetrics(
            video_id="dilon_mein_khwab_jage",
            title="Dilon Mein Khwab Jage",
            published_at=datetime.now(),
            duration_seconds=300.0,
            views=5000,
            is_short=False,
            is_public=True,
            likes=100,
            comments=10,
            watch_time_hours=100.0,
            average_percentage_viewed=40.0,
            impressions=100000,
            impressions_ctr=5.0,
            subscribers_gained=20,
            traffic_sources={"External": 1.0}
        )
        
        report = compare_videos([v1, v2])
        self.assertEqual(report.baseline_video.video_id, "tera_hi_raha")
        self.assertEqual(len(report.comparison_videos), 1)
        
        # Verify signals capture the views outperformed assertion
        views_signal = [s for s in report.strongest_signals if "outperformed" in s]
        self.assertTrue(len(views_signal) > 0)
        
        # Generate and check human-readable string
        text_report = generate_human_readable_report(report)
        self.assertIn("MARKAZ CONTENT INTELLIGENCE", text_report)
        self.assertIn("SUPPORTED SIGNALS", text_report)

    def test_comparison_with_incomplete_metrics(self) -> None:
        """9. Test comparing videos where one has incomplete metrics."""
        v1 = VideoMetrics(
            video_id="tera_hi_raha",
            title="Tera Hi Raha",
            published_at=datetime.now(),
            duration_seconds=300.0,
            views=40000,
            is_short=False,
            is_public=True,
            likes=1600,
            impressions_ctr=None  # Missing CTR
        )
        v2 = VideoMetrics(
            video_id="dilon_mein_khwab_jage",
            title="Dilon Mein Khwab Jage",
            published_at=datetime.now(),
            duration_seconds=300.0,
            views=2000,
            is_short=False,
            is_public=True,
            likes=50,
            impressions_ctr=None  # Missing CTR
        )
        
        report = compare_videos([v1, v2])
        # Assert click-through rate (CTR) is flagged as insufficient data
        ctr_notes = [n for n in report.confidence_notes if "click-through" in n or "CTR" in n]
        self.assertTrue(len(ctr_notes) > 0)
        self.assertTrue(any("Insufficient data" in note for note in ctr_notes))

    def test_deterministic_scoring(self) -> None:
        """10. Verify that scoring is perfectly deterministic across identical calls."""
        video = VideoMetrics(
            video_id="det_test",
            title="Deterministic Clip",
            published_at=datetime.now(),
            duration_seconds=120.0,
            views=1000,
            is_short=False,
            is_public=True,
            likes=40,
            comments=5,
            watch_time_hours=4.0,
            average_percentage_viewed=45.0,
            impressions=10000,
            impressions_ctr=5.5
        )
        score1 = calculate_video_scores(video)
        score2 = calculate_video_scores(video)
        
        self.assertEqual(score1.packaging_score, score2.packaging_score)
        self.assertEqual(score1.engagement_score, score2.engagement_score)
        self.assertEqual(score1.viewer_response_score, score2.viewer_response_score)
        self.assertEqual(score1.composite_score, score2.composite_score)

    def test_mock_provider_and_network_boundary(self) -> None:
        """11. Verify that the analytics provider logic makes absolutely no external network calls."""
        v1 = VideoMetrics(
            video_id="v1", title="Test 1", published_at=datetime.now(),
            duration_seconds=100, views=10, is_short=False, is_public=True
        )
        snapshot = ChannelSnapshot(
            captured_at=datetime.now(timezone.utc),
            subscriber_count=100,
            public_video_count=1,
            total_views=10,
            videos=[v1]
        )
        
        provider = MockYouTubeAnalyticsProvider(snapshot)
        retrieved_snapshot = provider.get_channel_snapshot()
        self.assertEqual(retrieved_snapshot.subscriber_count, 100)
        
        retrieved_v1 = provider.get_video_metrics("v1")
        self.assertIsNotNone(retrieved_v1)
        self.assertEqual(retrieved_v1.title, "Test 1")
        
        # Empty / non-existing video ID should return None rather than perform action
        non_existent = provider.get_video_metrics("v2")
        self.assertIsNone(non_existent)
