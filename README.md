# AI Shorts Repository

This repository contains tools for generating AI-powered short-form videos.

## Markaz Media Engine — Phase 1 & 2

### Why This Module Exists
The Markaz Media Engine provides a deterministic, isolated foundation for extracting and reframing long-form Markaz videos into 9:16 vertical shorts. This enables automated content repurposing without requiring external services or authentication.

### Current Capability (Phase 1 & 2)
- **Source Inspection**: Native JSON-based metadata probing via `ffprobe` mapping codec properties, aspect ratios, durations, has_audio streams, and framerates.
- **Extract Video Segments**: Deterministically slices long-form video files by start offsets and durations.
- **Cover + Crop Vertical Reframing**: Automatically scales input video (landscape or portrait) until it fully covers a 1080x1920 viewport without distortion, scaling, or stretching. It cuts excess canvas using focal adjustments. No black borders are introduced.
- **Focal Crop Alignment (`--position` / `-p`)**: Supports targeting cropped focal positions:
  - `center`: Centers cropping evenly (default).
  - `left`: Crops along the left-most edge for landscape/horizontal streams.
  - `right`: Crops along the right-most edge.
- **Expected Output format**:
  - Exact resolution: `1080x1920` (9:16 aspect ratio).
  - Video Codec: `H.264` (`libx264`).
  - Audio Codec: `AAC` (`aac`).
  - Pixel Format: `yuv420p` (compatible with modern platforms).
  - MP4 streaming optimization: `+faststart`.
- **Validation**: Enforces strict media checks. Verification is handled by querying `ffprobe` format properties in native JSON to ensure dimension conformity, video/audio codec correctness, pixel format consistency, positive frame duration, and track viability.

### Installation Requirements
- Python 3.11+
- FFmpeg 6.0+ (must be in system PATH)
- No additional Python dependencies beyond standard library

### FFmpeg Requirement
FFmpeg is required for all video processing operations. Verify with:
```bash
ffmpeg -version
```
If not installed, download from https://ffmpeg.org and add to your system PATH.

### Example CLI Usage

#### A. Video Inspection Command
```bash
python -m markaz --inspect --input "input.mp4"
```

#### B. Production Short Generation Command
```bash
python -m markaz \
  --input "input.mp4" \
  --output "output_short.mp4" \
  --start 10 \
  --duration 15 \
  --position center \
  --overwrite
```

### Limitations (Phase 2)
- No Google Drive, YouTube, Instagram, or MCP integration
- No authentication systems
- No automatic content detection
- Manual time range specification required

## Markaz Media Engine — Phase 3A (Storage Abstraction)

### Why Storage is Separated from Media Processing
To ensure the core video processing engine remains decoupled from external networks and cloud systems, a storage abstraction model is introduced. The media-processing pipeline operates purely on local files, whereas storage and loading tasks are delegated to replaceable adapters. This architecture enables local-only workflow profiles and seamless future integration of remote cloud files (e.g., Google Drive) without altering core video rendering code.

### Decoupled Storage Capabilities
- **StorageProvider (ABC Interface)**: Defines abstract definitions for clean decoupled file listing, local-downloads, remote-uploads, and existence checks.
- **LocalStorage Adapter**: Concrete implementation of the StorageProvider that translates storage queries into safe filesystem copy actions using `pathlib` and `shutil`.
- **Google Drive Integration Status**: Workflows are fully decoupled internally, but third-party cloud APIs (Google Drive, YouTube, Instagram) and automation configurations are **NOT** yet implemented.

## Markaz Media Engine — Phase 3B (Google Drive Orchestration)

### Staging Agent Delegation Protocol
To maintain total network decentralization and security, Phase 3B establishes a secure staging orchestration boundary between Google Drive and Markaz. The design is completely client/agent-driven. **No credentials, OAuth JSON sheets, client secrets, access tokens, or API keys reside inside our repository.** 

### Implementation Boundary Workflow
1. **Composio (Cloud Movement)**: The calling orchestrator agent uses Composio's verified Google Drive tools (`GOOGLEDRIVE_DOWNLOAD_FILE`) to fetch file data and stream the S3 temporary artifact URL link.
2. **MarkazOrchestrator**: Consumes the S3 download stream promptly, stages the asset within a secure local scratch system directory, and delegates rendering straight to the deterministic `create_production_short` pipeline.
3. **Composio (Resumable Push)**: For files exceeding 5MB, the agent uploads the generated vertical MP4 using the `GOOGLEDRIVE_RESUMABLE_UPLOAD` tool (configuring chunks in valid multiples of 256 KB). For smaller files under 5MB, the standard upload is supported.
4. **Validation Verification**: Asserts that file existence matches expectations on remote servers via metadata verification queries (`GOOGLEDRIVE_GET_FILE_METADATA`).

## Markaz Media Engine — Phase 4A (YouTube Content Intelligence)

### Purpose of YouTube Content Intelligence
To guide the selection of vertical Shorts clips in Phase 4B, Phase 4A introduces a dedicated, read-only content intelligence layer. By analyzing existing Markaz YouTube channel performance metrics (focusing on high-performing titles like "Tera Hi Raha" vs "Dilon Mein Khwab Jage" and the remaining catalog), managers can extract proven patterns of success.

### Architecture & Key Principles
1. **Read-Only / No Modification**: Under no circumstances does this module publish videos, edit playlists, or alter YouTube settings.
2. **Decoupled Data Boundary (`YouTubeAnalyticsProvider`)**: All metric ingestion is represented as a clean Python `Protocol` interface. The implementation expects external clients inside the agent ecosystem (e.g., Composio) to inject real YouTube API payloads later. For now, an robust in-memory mock provider is supplied.
3. **Deterministic & Offline-First**: Does not require any credentials, client secrets, developer API tokens, or external network calls.
4. **Transparent Scoring Subsystem**:
   - Compiles independent component scores (Packaging, Engagement, Viewer Response, and Discovery).
   - Never substitutes missing data with "fictional estimates" or arbitary weights.
   - If a metric is missing (e.g., CTR or retention percentage), that component score is excluded, and logged under `missing_metrics`.
   - The score response includes complete explanations of the exact formulas and benchmarks used for derivation.
5. **Confidence-Grounded Comparisons (`compare_videos`)**:
   - Analyzes video databases to determine highest reach, CTR, watch time, retention, and interaction conversion.
   - Refuses to report unproven causation (e.g., "Tera Hi Raha succeeded *because* of thumbnail color").
   - Explicitly partitions observations using strict confidence thresholds:
     - **Supported signals**: Directly verified and proven mathematically by the supplied metrics.
     - **Possible signals**: Strongly suggested by public indices but technically unverified due to partially missing data fields.
     - **Insufficient data**: Hypotheses that cannot be evaluated because vital metrics are completely unavailable.

### Sub-Module Organization
- [markaz/intelligence/models.py](markaz/intelligence/models.py) – Holds typed `dataclasses` representing YouTube statistics, snapshots, and report results.
- [markaz/intelligence/scoring.py](markaz/intelligence/scoring.py) – Contains deterministic calculations for Packaging, Engagement, Viewer Response, and Discovery ratios.
- [markaz/intelligence/analyzer.py](markaz/intelligence/analyzer.py) – Coordinates batch comparisons, handles confidence signal segmentation, and formats the final report.

### Offline CLI Integration
To display the comparison report, execute the following command in any terminal:
```bash
python -m markaz intelligence
```

## Markaz Media Engine — Phase 4B (Analytics Provider Boundary)

### Purpose of the Provider Boundary
Phase 4B defines the clean protocol contract and failure semantics that separate external YouTube Analytics ingestion from the Phase 4A intelligence engine. 

### Architecture & Contract Overview
```
                    External Analytics Source
                              │
                              ▼
                  YouTubeAnalyticsProvider
                         (Protocol)
                              │
                    normalized metrics
                              │
                              ▼
                  Phase 4A Intelligence
                  ┌─────────────────────┐
                  │ models.py           │
                  │ scoring.py          │
                  │ analyzer.py         │
                  └─────────────────────┘
```

- **Phase 4A**: Pure intelligence and analysis engine operating strictly on normalized `VideoMetrics` and `ChannelSnapshot` data structures.
- **Phase 4B**: The `YouTubeAnalyticsProvider` contract ([markaz/intelligence/provider.py](markaz/intelligence/provider.py)) defining standard retrieval operations:
  - `get_channel_snapshot() -> ChannelSnapshot`
  - `get_video_metrics(video_id: str) -> Optional[VideoMetrics]`
  - `get_video_metrics_batch(video_ids: list[str]) -> list[VideoMetrics]`
- **Explicit Failure Semantics**:
  - `AnalyticsProviderError`: Base exception for all provider operations.
  - `AnalyticsProviderNotConfiguredError`: Raised when provider configuration is missing.
  - `AnalyticsProviderUnavailableError`: Raised when the underlying service is unreachable.
- **Current Integration Status**:
  - Live YouTube/Composio integration is **NOT** implemented in this phase.
  - **No credentials, OAuth tokens, API keys, HTTP clients, or network calls** exist in the repository.
  - An offline, deterministic `MockYouTubeAnalyticsProvider` is provided for test verification.

## Phase 4C Contract Hardening

- **Canonical units**: `impressions_ctr`, `average_percentage_viewed`, and retention percentages use percentage points (`10.0` means `10%`, never `0.10`). Retention points have the shape `{"elapsed_percentage": float, "audience_percentage": float}`; both values are between `0.0` and `100.0`.
- **Reporting scope**: `AnalyticsQuery(start_date, end_date)` optionally identifies an inclusive date range for Analytics metrics. Calls without a query represent current/lifetime public totals. The model does not store scope, so a provider must not mix lifetime public counts with date-scoped Analytics counts in one response.
- **Channel fields**: `subscriber_count`, `public_video_count`, and `total_views` remain required for backward compatibility. A concrete provider must raise a provider error when required channel statistics cannot be obtained rather than inventing values.
- **Short classification**: `is_short` follows the deterministic Markaz policy of duration at or below 60 seconds. This is not a YouTube API guarantee; historical platform rules may differ, so a concrete provider must treat the value as Markaz classification and document uncertainty where relevant.
- **Batch semantics**: `get_video_metrics_batch` preserves requested ID order, omits unknown IDs, and returns duplicate entries for duplicate requested IDs. Service failures raise provider exceptions; missing individual IDs are not represented as `None`.
- **Timestamp invariant**: `ChannelSnapshot.captured_at` must be timezone-aware UTC. Naive or non-UTC timestamps are rejected.

## Phase 4C Contract Hardening

- **Canonical units**: `impressions_ctr`, `average_percentage_viewed`, and every retention percentage use percentage points (`10.0` means `10%`, never `0.10`). Retention points use `{"elapsed_percentage": float, "audience_percentage": float}` with both values from `0.0` to `100.0`.
- **Reporting scope**: `AnalyticsQuery(start_date, end_date)` optionally carries an inclusive date range for Analytics metrics. No query represents current/lifetime totals. The existing model does not store scope, so a provider must use one consistent count scope for `views`, `likes`, and `comments` within a response and must not silently mix scopes.
- **Channel fields**: `subscriber_count`, `public_video_count`, and `total_views` remain required for backward compatibility. A concrete provider must raise a provider error when required values cannot be obtained rather than inventing values.
- **Short classification**: `is_short` is a Markaz classification, not a YouTube API guarantee. The policy is duration at or below 60 seconds; historical videos and changing platform rules make the result potentially uncertain, so the provider must document any uncertainty rather than claim authoritative platform classification.
- **Batch semantics**: `get_video_metrics_batch` preserves requested ID order, omits unknown IDs, and returns duplicate entries for duplicate requested IDs. Provider/service failures raise provider exceptions; individual missing videos are not represented as `None` in the returned list.
- **Timestamps**: `ChannelSnapshot.captured_at` must be timezone-aware UTC. Naive or non-UTC timestamps are invalid.

## Directory Structure
- `markaz/` - Main module with clip extraction, rendering, workflow, and content intelligence
- `tests/` - Unit tests for Markaz functionality and intelligence components
- `make_short.py` - Existing script (unchanged)
- `make_short_batch.py` - Existing script (unchanged)
- `generate_hq.py` - Existing script (unchanged)