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

## Directory Structure
- `markaz/` - Main module with clip extraction, rendering, and workflow
- `tests/` - Unit tests for Markaz functionality
- `make_short.py` - Existing script (unchanged)
- `make_short_batch.py` - Existing script (unchanged)
- `generate_hq.py` - Existing script (unchanged)