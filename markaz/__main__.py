"""CLI entry point for the Markaz Media Engine.

Provides simple command line integration for video clip extraction, rendering, and metadata metadata inspection.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from markaz.inspect import inspect_video
from markaz.production import create_production_short
from markaz.workflow import WorkflowError, create_short


def main() -> int:
    """CLI entry point."""
    # Read-only Intelligence Subcommand Interceptor
    if len(sys.argv) > 1 and sys.argv[1] == "intelligence":
        print("MARKAZ CONTENT INTELLIGENCE")
        print("============================")
        print()
        print("No live YouTube analytics provider is configured.")
        print()
        print("Phase 4A analysis engine is available, but real YouTube channel metrics")
        print("must be supplied through a YouTubeAnalyticsProvider.")
        print()
        print("No synthetic metrics will be displayed.")
        return 0

    parser = argparse.ArgumentParser(
        description="Markaz Media Engine - Phase 2 CLI tool for video inspection and vertical shorts."
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        type=str,
        help="Path to the input long-form video file."
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        help="Path to save the rendered output vertical short video (.mp4)."
    )
    parser.add_argument(
        "--start", "-s",
        type=float,
        help="Start segment boundary in seconds."
    )
    parser.add_argument(
        "--duration", "-d",
        type=float,
        help="Duration of the segment to extract in seconds."
    )
    parser.add_argument(
        "--position", "-p",
        default="center",
        choices=["center", "left", "right"],
        help="Position focal crop alignment (center, left, right)."
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite output file if it exists."
    )
    parser.add_argument(
        "--inspect",
        action="store_true",
        help="Inspect input video metadata properties without rendering."
    )
    
    args = parser.parse_args()
    
    # Validation branch for inspect command
    if args.inspect:
        print(f"[*] Inspecting video metadata properties...")
        print(f"[*] Input: {args.input}\n")
        try:
            meta = inspect_video(args.input)
            print(f"[+] Path: {meta.path}")
            print(f"[+] Duration: {meta.duration}s")
            print(f"[+] Width: {meta.width}px")
            print(f"[+] Height: {meta.height}px")
            print(f"[+] Video Codec: {meta.video_codec}")
            print(f"[+] Pixel Format: {meta.pixel_format}")
            print(f"[+] Frame Rate: {meta.fps} FPS")
            print(f"[+] Has Audio: {meta.has_audio}")
            if meta.has_audio:
                print(f"[+] Audio Codec: {meta.audio_codec}")
            return 0
        except Exception as e:
            print(f"[-] Video metadata inspection failed: {e}", file=sys.stderr)
            return 1
            
    # Production Short Flow branch
    if args.output is None:
        parser.error("--output is required except when using --inspect")
    if args.start is None:
        parser.error("--start is required except when using --inspect")
    if args.duration is None:
        parser.error("--duration is required except when using --inspect")
        
    print(f"[*] Starting Markaz production short clip workflow...")
    print(f"[*] Input: {args.input}")
    print(f"[*] Output: {args.output}")
    print(f"[*] Start: {args.start}s | Duration: {args.duration}s | Position: {args.position}")
    
    try:
        # Utilizing production.py orchestrator for complete Phase 2 verification
        out_meta = create_production_short(
            input_path=args.input,
            output_path=args.output,
            start_seconds=args.start,
            duration_seconds=args.duration,
            position=args.position,
            overwrite=args.overwrite
        )
        print(f"\n[+] Success! Output production short generated:")
        print(f"[+] Saved Path: {out_meta.path}")
        print(f"[+] Output Resolution: {out_meta.width}x{out_meta.height}")
        print(f"[+] Video Codec Format: {out_meta.video_codec}")
        print(f"[+] Pixel Format standard: {out_meta.pixel_format}")
        print(f"[+] Preserved Audio Codec: {out_meta.audio_codec}")
        print(f"[+] File Duration: {out_meta.duration}s")
        return 0
    except Exception as e:
        print(f"[-] Processing workflow failed: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())