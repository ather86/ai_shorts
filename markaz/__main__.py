"""CLI entry point for the Markaz Media Engine.

Provides simple command line integration for video clip extraction and rendering.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from markaz.workflow import WorkflowError, create_short


def main() -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Markaz Media Engine - Phase 1 CLI tool for creating vertical shorts."
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        type=str,
        help="Path to the input long-form video file."
    )
    parser.add_argument(
        "--output", "-o",
        required=True,
        type=str,
        help="Path to save the rendered output vertical short video (.mp4)."
    )
    parser.add_argument(
        "--start", "-s",
        required=True,
        type=float,
        help="Start segment boundary in seconds."
    )
    parser.add_argument(
        "--duration", "-d",
        required=True,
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
    
    args = parser.parse_args()
    
    print(f"[*] Starting Markaz clip processing workflow...")
    print(f"[*] Input: {args.input}")
    print(f"[*] Output: {args.output}")
    print(f"[*] Start: {args.start}s | Duration: {args.duration}s | Position: {args.position}")
    
    try:
        output_path = create_short(
            input_path=args.input,
            output_path=args.output,
            start_seconds=args.start,
            duration_seconds=args.duration,
            position=args.position,
            overwrite=args.overwrite
        )
        print(f"[+] Success! Output saved to: {output_path}")
        return 0
    except WorkflowError as e:
        print(f"[-] Processing workflow failed: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"[-] Unexpected error occurred: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())