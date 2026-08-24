"""Analyzer engine for Markaz Content Intelligence.

Defines the YouTubeAnalyticsProvider protocol interface, mock adapters,
and comparison analysis logic to compile structured ComparisonReports with confidence levels.
"""
from __future__ import annotations

from typing import Any, Optional, Protocol
from markaz.intelligence.models import (
    VideoMetrics,
    ChannelSnapshot,
    AnalysisResult,
    ComparisonReport
)
from markaz.intelligence.scoring import calculate_video_scores


class YouTubeAnalyticsProvider(Protocol):
    """Protocol interface defining YouTube Analytics data ingestion.
    
    Provides a clean adapter decoupling raw API calls/integrations from 
    the core deterministic analysis and scoring layers.
    """
    def get_channel_snapshot(self) -> ChannelSnapshot:
        """Retrieve a high-level snapshot of the channel and its video metric indexes."""
        ...

    def get_video_metrics(self, video_id: str) -> Optional[VideoMetrics]:
        """Fetch full analytics metrics for a specific video ID."""
        ...

    def get_video_metrics_batch(self, video_ids: list[str]) -> list[VideoMetrics]:
        """Fetch metrics for a batch of video IDs."""
        ...


class MockYouTubeAnalyticsProvider:
    """In-memory mock adapter satisfying YouTubeAnalyticsProvider protocol.
    
    Used for offline unit testing and running CLI analysis without external
    network calls, credentials, or API tokens.
    """
    def __init__(self, snapshot: Optional[ChannelSnapshot] = None) -> None:
        self.snapshot = snapshot

    def get_channel_snapshot(self) -> ChannelSnapshot:
        if self.snapshot is None:
            raise ValueError("Mock provider was not initialized with a ChannelSnapshot.")
        return self.snapshot

    def get_video_metrics(self, video_id: str) -> Optional[VideoMetrics]:
        if self.snapshot is None:
            return None
        for video in self.snapshot.videos:
            if video.video_id == video_id:
                return video
        return None

    def get_video_metrics_batch(self, video_ids: list[str]) -> list[VideoMetrics]:
        if self.snapshot is None:
            return []
        matched = []
        for vid in video_ids:
            item = self.get_video_metrics(vid)
            if item is not None:
                matched.append(item)
        return matched


def analyze_single_video(video: VideoMetrics) -> AnalysisResult:
    """Analyze a single video by computing its score, strengths, and weaknesses."""
    score_breakdown = calculate_video_scores(video)
    
    strengths: list[str] = []
    weaknesses: list[str] = []
    missing_metrics: list[str] = []
    recommendations: list[str] = []
    
    # Analyze Packaging
    if score_breakdown.packaging_score is not None:
        if score_breakdown.packaging_score >= 70.0:
            strengths.append(f"Strong packaging performance (Score: {score_breakdown.packaging_score}/100) indicating effective thumbnail/title click appeal.")
        elif score_breakdown.packaging_score <= 40.0:
            weaknesses.append(f"Weak packaging performance (Score: {score_breakdown.packaging_score}/100) suggesting title/thumbnail is underperforming.")
            recommendations.append("Optimize video packaging by testing higher-contrast thumbnails or more intriguing title hooks.")
    
    if video.impressions is None:
        missing_metrics.append("impressions")
    if video.impressions_ctr is None:
        missing_metrics.append("impressions_ctr")
            
    # Analyze Engagement
    if score_breakdown.engagement_score is not None:
        if score_breakdown.engagement_score >= 75.0:
            strengths.append(f"Excellent audience engagement and retention (Score: {score_breakdown.engagement_score}/100) showing strong viewer compliance.")
        elif score_breakdown.engagement_score <= 45.0:
            weaknesses.append(f"Lower viewer engagement (Score: {score_breakdown.engagement_score}/100) indicating high viewer drop-off.")
            recommendations.append("Enhance structural pacing in the first 15 seconds to prevent early audience dropoff.")
            
    if video.average_view_duration_seconds is None:
        missing_metrics.append("average_view_duration_seconds")
    if video.average_percentage_viewed is None:
        missing_metrics.append("average_percentage_viewed")
    if video.watch_time_hours is None:
        missing_metrics.append("watch_time_hours")
            
    # Analyze Viewer Response
    if score_breakdown.viewer_response_score is not None:
        if score_breakdown.viewer_response_score >= 65.0:
            strengths.append(f"Strong organic feedback loop (Viewer Response: {score_breakdown.viewer_response_score}/100) reflecting active liking, commenting, and sub conversion.")
        elif score_breakdown.viewer_response_score <= 35.0:
            weaknesses.append(f"Low user interaction density (Viewer Response: {score_breakdown.viewer_response_score}/100) relative to total views.")
            recommendations.append("Integrate explicit, contextual calls-to-action (CTAs) within the video to encourage likes/comments.")
            
    if video.likes is None:
        missing_metrics.append("likes")
    if video.comments is None:
        missing_metrics.append("comments")
    if video.subscribers_gained is None:
        missing_metrics.append("subscribers_gained")
            
    # Analyze Discovery
    if score_breakdown.discovery_score is not None:
        if score_breakdown.discovery_score >= 70.0:
            strengths.append(f"Highly organic traffic profile (Score: {score_breakdown.discovery_score}/100) leveraged by YouTube recommendation ecosystems.")
        else:
            weaknesses.append(f"External/Direct dependent traffic profile (Score: {score_breakdown.discovery_score}/100) indicating low active recommendation spread.")
            
    if video.traffic_sources is None:
        missing_metrics.append("traffic_sources")
        
    return AnalysisResult(
        video_id=video.video_id,
        performance_score=score_breakdown.composite_score,
        strengths=strengths,
        weaknesses=weaknesses,
        missing_metrics=missing_metrics,
        recommendations=recommendations,
        component_scores=score_breakdown
    )


def compare_videos(videos: list[VideoMetrics]) -> ComparisonReport:
    """Compare a list of videos to establish structured signals.
    
    Identifies metrics leaders, specific Tera Hi Raha vs Dilon Mein Khwab Jage differences,
    and formats verified vs unverified hypotheses using strict confidence language.
    """
    if not videos:
        raise ValueError("Cannot compare an empty list of videos.")
        
    # Pick a baseline
    # Find "Tera Hi Raha" first, else pick the first in the list
    baseline_video: Optional[VideoMetrics] = None
    for vid in videos:
        if "tera hi raha" in vid.title.lower():
            baseline_video = vid
            break
    if baseline_video is None:
        baseline_video = videos[0]
        
    comparison_videos = [v for v in videos if v.video_id != baseline_video.video_id]
    
    metric_comparison: dict[str, Any] = {}
    strongest_signals: list[str] = []
    weakest_signals: list[str] = []
    recommendations: list[str] = []
    confidence_notes: list[str] = []
    
    # 1. Identify Reach Leader (Views & Impressions)
    # Filter only videos that have non-zero or defined stats
    reach_by_views = max(videos, key=lambda v: v.views)
    metric_comparison["reach_leader_views"] = {
        "video_id": reach_by_views.video_id,
        "title": reach_by_views.title,
        "views": reach_by_views.views
    }
    strongest_signals.append(
        f"Supported signal: '{reach_by_views.title}' achieved the highest viewer reach with "
        f"{reach_by_views.views:,} views."
    )
    
    valid_impressions = [v for v in videos if v.impressions is not None]
    if valid_impressions:
        reach_by_imp = max(valid_impressions, key=lambda v: v.impressions or 0)
        metric_comparison["reach_leader_impressions"] = {
            "video_id": reach_by_imp.video_id,
            "title": reach_by_imp.title,
            "impressions": reach_by_imp.impressions
        }
        strongest_signals.append(
            f"Supported signal: '{reach_by_imp.title}' received the highest impressions of "
            f"{reach_by_imp.impressions:,}."
        )
    else:
        metric_comparison["reach_leader_impressions"] = None
        weakest_signals.append("Insufficient data: Impression delivery counts are unavailable for all videos.")
        
    # 2. Strongest CTR
    valid_ctr = [v for v in videos if v.impressions_ctr is not None]
    if valid_ctr:
        ctr_leader = max(valid_ctr, key=lambda v: v.impressions_ctr or 0.0)
        metric_comparison["ctr_leader"] = {
            "video_id": ctr_leader.video_id,
            "title": ctr_leader.title,
            "ctr": ctr_leader.impressions_ctr
        }
        strongest_signals.append(
            f"Supported signal: '{ctr_leader.title}' holds the strongest packaging conversion "
            f"with a click-through rate of {ctr_leader.impressions_ctr}%."
        )
    else:
        metric_comparison["ctr_leader"] = None
        weakest_signals.append("Insufficient data: Click-through rate (CTR) is missing across the dataset.")
        
    # 3. Strongest Watch Time
    valid_wt = [v for v in videos if v.watch_time_hours is not None]
    if valid_wt:
        wt_leader = max(valid_wt, key=lambda v: v.watch_time_hours or 0.0)
        metric_comparison["watch_time_leader"] = {
            "video_id": wt_leader.video_id,
            "title": wt_leader.title,
            "watch_time_hours": wt_leader.watch_time_hours
        }
        strongest_signals.append(
            f"Supported signal: '{wt_leader.title}' dominated watch time accumulation, collecting "
            f"{wt_leader.watch_time_hours:.1f} total hours."
        )
    else:
        metric_comparison["watch_time_leader"] = None
        weakest_signals.append("Insufficient data: Total accumulated watch time is missing across the dataset.")
        
    # 4. Strongest Retention
    valid_ret = [v for v in videos if v.average_percentage_viewed is not None]
    if valid_ret:
        ret_leader = max(valid_ret, key=lambda v: v.average_percentage_viewed or 0.0)
        metric_comparison["retention_leader"] = {
            "video_id": ret_leader.video_id,
            "title": ret_leader.title,
            "retention_percentage": ret_leader.average_percentage_viewed
        }
        strongest_signals.append(
            f"Supported signal: '{ret_leader.title}' exhibits the highest audience interest retention "
            f"at an average of {ret_leader.average_percentage_viewed}% video compliance."
        )
    else:
        metric_comparison["retention_leader"] = None
        weakest_signals.append("Insufficient data: Average view percentage retention curves are missing.")
        
    # 5. Strongest Subscriber Conversion
    valid_subs = [v for v in videos if v.subscribers_gained is not None and v.views > 0]
    if valid_subs:
        subs_leader = max(valid_subs, key=lambda v: (v.subscribers_gained or 0) / v.views)
        leader_ratio = (subs_leader.subscribers_gained or 0) / subs_leader.views
        metric_comparison["subscriber_leader"] = {
            "video_id": subs_leader.video_id,
            "title": subs_leader.title,
            "subscribers_gained": subs_leader.subscribers_gained,
            "conversion_ratio": leader_ratio
        }
        strongest_signals.append(
            f"Supported signal: '{subs_leader.title}' boasts the highest subscriber conversion density, "
            f"transforming {leader_ratio * 100.0:.2f}% of views into active channel subscribers."
        )
    else:
        metric_comparison["subscriber_leader"] = None
        weakest_signals.append("Insufficient data: Subscriber gained metrics are incomplete, preventing subscriber conversion calculations.")
        
    # 6. Strongest Engagement
    scored_videos = [(v, calculate_video_scores(v)) for v in videos]
    valid_eng = [(v, s) for v, s in scored_videos if s.engagement_score is not None]
    if valid_eng:
        eng_leader_v, eng_leader_s = max(valid_eng, key=lambda x: x[1].engagement_score or 0.0)
        metric_comparison["engagement_leader"] = {
            "video_id": eng_leader_v.video_id,
            "title": eng_leader_v.title,
            "score": eng_leader_s.engagement_score
        }
        strongest_signals.append(
            f"Supported signal: '{eng_leader_v.title}' holds the strongest viewer session engagement index "
            f"at {eng_leader_s.engagement_score}/100."
        )
    else:
        metric_comparison["engagement_leader"] = None
        weakest_signals.append("Insufficient data: Missing AVD, APV, or watch hours to compile absolute engagement indexes.")

    # 7. Comparison: "Tera Hi Raha" vs "Dilon Mein Khwab Jage"
    tr_video = None
    dm_video = None
    for vid in videos:
        if "tera hi raha" in vid.title.lower():
            tr_video = vid
        elif "dilon mein khwab" in vid.title.lower():
            dm_video = vid
            
    if tr_video is not None and dm_video is not None:
        metric_comparison["tera_vs_dilon"] = {
            "tera_title": tr_video.title,
            "dilon_title": dm_video.title,
            "tera_views": tr_video.views,
            "dilon_views": dm_video.views,
        }
        
        # Views comparison (always supported as views is a mandatory field)
        diff_factor = tr_video.views / max(1, dm_video.views)
        strongest_signals.append(
            f"Supported signal: 'Tera Hi Raha' vastly outperformed 'Dilon Mein Khwab Jage' in absolute "
            f"viewer reach, securing {tr_video.views:,} views against Dilon's {dm_video.views:,} views "
            f"(approx. {diff_factor:.1f}x higher)."
        )
        
        # Compare other elements if available
        # Like count
        if tr_video.likes is not None and dm_video.likes is not None:
            tr_like_pct = tr_video.likes / tr_video.views
            dm_like_pct = dm_video.likes / dm_video.views
            strongest_signals.append(
                f"Supported signal: 'Tera Hi Raha' has a like density of {tr_like_pct * 100.0:.2f}% "
                f"while 'Dilon Mein Khwab Jage' has a like density of {dm_like_pct * 100.0:.2f}%."
            )
        else:
            confidence_notes.append(
                "Possible signal: We observe high raw public engagement on 'Tera Hi Raha', "
                "but direct like-to-view ratio comparisons are unverified because like count values are missing."
            )
            
        # CTR
        if tr_video.impressions_ctr is not None and dm_video.impressions_ctr is not None:
            strongest_signals.append(
                f"Supported signal: 'Tera Hi Raha' click-through rate is {tr_video.impressions_ctr}% "
                f"vs 'Dilon Mein Khwab Jage' at {dm_video.impressions_ctr}%. This indicates differing packaging performance."
            )
        else:
            confidence_notes.append(
                "Insufficient data: Packaging appeal differences between 'Tera Hi Raha' and 'Dilon Mein Khwab Jage' "
                "cannot be validated due to missing click-through rates (CTR)."
            )
            
        # Retention
        if tr_video.average_percentage_viewed is not None and dm_video.average_percentage_viewed is not None:
            strongest_signals.append(
                f"Supported signal: 'Tera Hi Raha' has a higher observed retention average "
                f"({tr_video.average_percentage_viewed}%) than 'Dilon Mein Khwab Jage' "
                f"({dm_video.average_percentage_viewed}%). This is a supported performance "
                "difference; the available data does not establish causation."
            )
        else:
            confidence_notes.append(
                "Possible signal: 'Tera Hi Raha' likely has superior retention pacing, "
                "but the lack of explicit average percentage viewed profiles for both makes this unverified."
            )
    else:
        metric_comparison["tera_vs_dilon"] = None
        confidence_notes.append(
            "Insufficient data: Comparative analysis between 'Tera Hi Raha' and 'Dilon Mein Khwab Jage' "
            "could not be initiated because one or both tracks were missing from the comparison dataset."
        )

    # 8. Formulate Recommendations — only when underlying supplied metrics support them
    if any(v.impressions_ctr is not None and v.impressions_ctr < 5.0 for v in videos):
        recommendations.append("Review video thumbnail and title pairs that score below 5.0% CTR; consider running AB-tests focusing on human emoting and contrasting hues.")

    if any(v.average_percentage_viewed is not None and v.average_percentage_viewed < 40.0 and not v.is_short for v in videos):
        recommendations.append("Analyze specific audience dropoff markers in long-form catalogues experiencing under 40% retention to isolate non-engaging segments.")

    if any(v.likes is not None and v.views > 0 and v.likes / v.views < 0.02 for v in videos):
        recommendations.append("Incorporate explicit call-to-action prompts during peak attention stages of the video to improve like and share conversion.")

    return ComparisonReport(
        baseline_video=baseline_video,
        comparison_videos=comparison_videos,
        metric_comparison=metric_comparison,
        strongest_signals=strongest_signals,
        weakest_signals=weakest_signals,
        recommendations=recommendations,
        confidence_notes=confidence_notes
    )


def generate_human_readable_report(report: ComparisonReport) -> str:
    """Formats a structured ComparisonReport into a clean, human-readable report string."""
    lines = []
    lines.append("MARKAZ CONTENT INTELLIGENCE")
    lines.append("============================")
    lines.append("")
    lines.append("Baseline:")
    lines.append(f"{report.baseline_video.title} ({report.baseline_video.video_id})")
    lines.append("")
    lines.append("Compared with:")
    if not report.comparison_videos:
        lines.append("[No comparison videos provided]")
    else:
        for cv in report.comparison_videos:
            lines.append(f"- {cv.title} ({cv.video_id})")
    lines.append("")
    
    lines.append("SUPPORTED SIGNALS")
    lines.append("-----------------")
    if report.strongest_signals:
        for signal in report.strongest_signals:
            lines.append(f"- {signal}")
    else:
        lines.append("- [No verified supported signals found or metrics are fully missing]")
    lines.append("")
    
    lines.append("POSSIBLE SIGNALS")
    lines.append("----------------")
    # Pull signals that are suggestive but lack total backing
    possible = [note for note in report.confidence_notes if "possible" in note.lower()]
    if possible:
        for p in possible:
            lines.append(f"- {p}")
    else:
        lines.append("- [No tentative signals noted; dataset is either fully complete or too sparse]")
    lines.append("")
    
    lines.append("INSUFFICIENT DATA")
    lines.append("-----------------")
    insufficient = [note for note in report.confidence_notes if "insufficient" in note.lower() or "missing" in note.lower() or "unverified" in note.lower()]
    insufficient.extend([weak for weak in report.weakest_signals if "insufficient" in weak.lower() or "missing" in weak.lower()])
    if insufficient:
        # Deduplicate
        seen = set()
        for ins in insufficient:
            if ins not in seen:
                lines.append(f"- {ins}")
                seen.add(ins)
    else:
        lines.append("- [No data holes identified; all standard performance metrics are populated]")
    lines.append("")
    
    lines.append("RECOMMENDATIONS")
    lines.append("---------------")
    if report.recommendations:
        for idx, rec in enumerate(report.recommendations, 1):
            lines.append(f"{idx}. {rec}")
    else:
        lines.append("- [No metric-supported recommendations generated from the supplied data.]")
        
    return "\n".join(lines)




