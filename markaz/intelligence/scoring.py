"""Scoring engine for Markaz Content Intelligence.

Computes transparent component scores (Packaging, Engagement, Viewer Response, Discovery)
and explains exactly how every score was derived based on available underlying metrics.
"""
from __future__ import annotations

from typing import Optional
from markaz.intelligence.models import VideoMetrics, ScoreBreakdown


def calculate_video_scores(video: VideoMetrics) -> ScoreBreakdown:
    """Calculate transparent performance scores for a video.
    
    If any metrics are unavailable, the corresponding component is excluded
    rather than substituted with estimates. All calculated components explain
    their exact derivation in the derivation_details map.
    """
    details: dict[str, str] = {}
    
    # 1. Packaging Score (reflects title/thumbnail appeal)
    packaging_score: Optional[float] = None
    if video.impressions_ctr is not None and video.impressions is not None:
        if video.impressions == 0:
            packaging_score = 0.0
            details["Packaging"] = (
                "Packaging Score: 0.0. Devised from impressions=0 and CTR. "
                "With zero impressions, packaging is ineffective at reaching any eyeballs."
            )
        else:
            # Handle potential decimal ratio (e.g. 0.055) vs percentage (e.g. 5.5)
            ctr_pct = video.impressions_ctr
            if ctr_pct <= 1.0 and ctr_pct > 0.0:
                ctr_pct *= 100.0
            
            # Industry CTR benchmark: 10% is exceptionally strong (receives 100.0 score)
            score_val = min(100.0, ctr_pct * 10.0)
            packaging_score = round(score_val, 2)
            details["Packaging"] = (
                f"Packaging Score: {packaging_score}/100. Calculated using CTR of {ctr_pct:.2f}% "
                f"and {video.impressions:,} impressions. "
                "The score is scaled linearly relative to an industry-standard excellent CTR of 10.0%."
            )
    else:
        missing_pack_list = []
        if video.impressions is None:
            missing_pack_list.append("impressions")
        if video.impressions_ctr is None:
            missing_pack_list.append("impressions_ctr")
        details["Packaging"] = (
            f"Packaging Score is excluded. Reason: Missing underlying metrics: {', '.join(missing_pack_list)}."
        )

    # 2. Engagement Score (reflects watch compliance and duration)
    engagement_score: Optional[float] = None
    engagement_components: list[float] = []
    eng_sub_details: list[str] = []
    
    # Sub-component A: Average Percentage Viewed (APV)
    if video.average_percentage_viewed is not None:
        apv_pct = video.average_percentage_viewed
        if apv_pct <= 1.0 and apv_pct > 0.0:
            apv_pct *= 100.0
            
        # Benchmark thresholds: Shorts expect much higher retention (85% standard) than long-form (50% standard)
        benchmark_apv = 85.0 if video.is_short else 50.0
        apv_score = min(100.0, (apv_pct / benchmark_apv) * 100.0)
        engagement_components.append(apv_score)
        v_type = "Shorts" if video.is_short else "Long-form"
        eng_sub_details.append(
            f"Average Percentage Viewed score: {apv_score:.1f}/100 based on {apv_pct:.1f}% "
            f"against a target of {benchmark_apv}% for {v_type} content."
        )
        
    # Sub-component B: Average View Duration (AVD)
    if video.average_view_duration_seconds is not None:
        avd_sec = video.average_view_duration_seconds
        # Benchmarks: Shorts expect 25s, Long-form expects 300s (5 minutes)
        benchmark_avd = 25.0 if video.is_short else 300.0
        avd_score = min(100.0, (avd_sec / benchmark_avd) * 100.0)
        engagement_components.append(avd_score)
        v_type = "Shorts" if video.is_short else "Long-form"
        eng_sub_details.append(
            f"Average View Duration score: {avd_score:.1f}/100 based on {avd_sec:.1f}s "
            f"against a target of {benchmark_avd}s for {v_type} content."
        )
        
    # Sub-component C: Watch Time Hours
    if video.watch_time_hours is not None:
        # Watch time hours can be scored based on duration of video or per-view contribution.
        # Let's assess cumulative watch time relative to views.
        if video.views > 0:
            wt_avd_sec = (video.watch_time_hours * 3600.0) / video.views
            benchmark_wt_avd = 25.0 if video.is_short else 300.0
            wt_score = min(100.0, (wt_avd_sec / benchmark_wt_avd) * 100.0)
            engagement_components.append(wt_score)
            eng_sub_details.append(
                f"Cumulative Watch Time score: {wt_score:.1f}/100 derived from {video.watch_time_hours:.2f} total hours "
                f"averaging {wt_avd_sec:.1f}s per view against a target of {benchmark_wt_avd}s."
            )
        else:
            eng_sub_details.append(
                f"Cumulative Watch Time of {video.watch_time_hours:.2f} hours was supplied, "
                "but cannot be mapped with zero views."
            )
            
    if engagement_components:
        avg_eng = sum(engagement_components) / len(engagement_components)
        engagement_score = round(avg_eng, 2)
        details["Engagement"] = (
            f"Engagement Score: {engagement_score}/100. Derived from the average of the following component evaluation metrics: "
            f"{'; '.join(eng_sub_details)}."
        )
    else:
        details["Engagement"] = (
            "Engagement Score is excluded. Reason: Missing average_view_duration_seconds, "
            "average_percentage_viewed, and watch_time_hours."
        )

    # 3. Viewer Response Score (reflects interaction density)
    viewer_response_score: Optional[float] = None
    if video.views > 0:
        resp_components: list[float] = []
        resp_sub_details: list[str] = []
        
        # Like ratio: Likes/Views
        if video.likes is not None:
            like_ratio = video.likes / video.views
            # Benchmark: 4% (0.04) likes-to-views is strong (100.0 score)
            like_score = min(100.0, (like_ratio / 0.04) * 100.0)
            resp_components.append(like_score)
            resp_sub_details.append(f"Like ratio evaluation: {like_score:.1f}/100 (Likes: {video.likes}, Ratio: {like_ratio * 100.0:.2f}%, Target: 4.00%)")
            
        # Comment ratio: Comments/Views
        if video.comments is not None:
            comment_ratio = video.comments / video.views
            # Benchmark: 0.5% (0.005) comments-to-views keeps a video very active (100.0 score)
            comment_score = min(100.0, (comment_ratio / 0.005) * 100.0)
            resp_components.append(comment_score)
            resp_sub_details.append(f"Comment ratio evaluation: {comment_score:.1f}/100 (Comments: {video.comments}, Ratio: {comment_ratio * 100.0:.2f}%, Target: 0.50%)")
            
        # Subscriber conversion ratio: Subscribers Gained/Views
        if video.subscribers_gained is not None:
            sub_ratio = video.subscribers_gained / video.views
            # Benchmark: 1.0% (0.01) subscriber conversion is highly effective (100.0 score)
            sub_score = min(100.0, (sub_ratio / 0.01) * 100.0)
            resp_components.append(sub_score)
            resp_sub_details.append(f"Subscriber gain ratio evaluation: {sub_score:.1f}/100 (Subs Gained: {video.subscribers_gained}, Ratio: {sub_ratio * 100.0:.2f}%, Target: 1.00%)")
            
        if resp_components:
            avg_resp = sum(resp_components) / len(resp_components)
            viewer_response_score = round(avg_resp, 2)
            details["Viewer Response"] = (
                f"Viewer Response Score: {viewer_response_score}/100. Calculated based on available interaction densities: "
                f"{'; '.join(resp_sub_details)}."
            )
        else:
            details["Viewer Response"] = (
                "Viewer Response Score is excluded. Reason: No interaction metrics (likes, comments, subs) provided."
            )
    else:
        details["Viewer Response"] = (
            f"Viewer Response Score is excluded. Reason: Views is {video.views} (or not available)."
        )

    # 4. Discovery Score (reflects referral profile diversity)
    discovery_score: Optional[float] = None
    if video.traffic_sources:
        premium_organic_categories = {
            "browse features", "browse", "suggested videos", "suggested",
            "youtube search", "search", "shorts feed", "shorts_feed",
            "trending", "up next"
        }
        
        # Analyze total premium traffic relative to reported traffic
        total_traffic_value = sum(video.traffic_sources.values())
        if total_traffic_value > 0:
            premium_traffic_value = 0.0
            for name, val in video.traffic_sources.items():
                if name.lower() in premium_organic_categories:
                    premium_traffic_value += val
            
            premium_ratio = premium_traffic_value / total_traffic_value
            # Benchmark: A traffic profile where 70% or more traffic comes from organic algorithm channels is excellent
            disc_val = min(100.0, (premium_ratio / 0.70) * 100.0)
            discovery_score = round(disc_val, 2)
            details["Discovery"] = (
                f"Discovery Score: {discovery_score}/100. Calculated using traffic source configuration map. "
                f"Premium algorithmic traffic (Browse, Search, Shorts Feed, Suggested) represents "
                f"{premium_ratio * 100.0:.1f}% of total traffic ({premium_traffic_value}/{total_traffic_value}). "
                "A proportion of 70% or more receives a score of 100.0."
            )
        else:
            discovery_score = 0.0
            details["Discovery"] = (
                "Discovery Score: 0.0. The traffic_sources dictionary was defined but total sum of source values is 0."
            )
    else:
        details["Discovery"] = (
            "Discovery Score is excluded. Reason: Traffic sources distribution source mapping is unavailable."
        )

    # 5. Composite / Overall Score
    composite_score: Optional[float] = None
    active_components = [
        val for val in [packaging_score, engagement_score, viewer_response_score, discovery_score]
        if val is not None
    ]
    if active_components:
        composite_score = round(sum(active_components) / len(active_components), 2)
        details["Composite / Overall"] = (
            f"Composite Performance Score: {composite_score}/100. Derived as the mathematical mean of available "
            f"factors {[val for val, label in [(packaging_score, 'Packaging'), (engagement_score, 'Engagement'), (viewer_response_score, 'Viewer Response'), (discovery_score, 'Discovery')] if val is not None]}."
        )
    else:
        details["Composite / Overall"] = (
            "Composite Performance Score is excluded. Reason: No components could be computed due to missing metrics."
        )

    return ScoreBreakdown(
        packaging_score=packaging_score,
        engagement_score=engagement_score,
        viewer_response_score=viewer_response_score,
        discovery_score=discovery_score,
        composite_score=composite_score,
        derivation_details=details
    )
