"""Command-line interface for SHIELD."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from shield import __version__
from shield.analysis import AnalysisConfig, AnalysisError, assess_images


def _write_json_atomic(destination: Path, payload: dict) -> None:
    temporary_name: str | None = None
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_name = temporary.name
            json.dump(payload, temporary, indent=2, sort_keys=True, allow_nan=False)
            temporary.write("\n")
        os.replace(temporary_name, destination)
    except OSError as exc:
        if temporary_name:
            try:
                Path(temporary_name).unlink(missing_ok=True)
            except OSError:
                pass
        raise AnalysisError(f"Could not write output file '{destination}': {exc}") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shield",
        description="Pre-event/post-event satellite image change screening.",
    )
    parser.add_argument("--version", action="version", version=f"SHIELD {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    assess = commands.add_parser("assess", help="compare two co-registered images")
    assess.add_argument("--before", required=True, type=Path, help="pre-event image")
    assess.add_argument("--after", required=True, type=Path, help="post-event image")
    assess.add_argument("--output", type=Path, help="optional JSON report destination")
    assess.add_argument("--threshold", type=int, default=30, help="RGB difference threshold, 1-255")
    assess.add_argument("--tile-size", type=int, default=256, help="tile size in pixels, 16-4096")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = AnalysisConfig(pixel_threshold=args.threshold, tile_size=args.tile_size)
        if args.output is not None and args.output.resolve() in (
            args.before.resolve(),
            args.after.resolve(),
        ):
            raise AnalysisError("Output JSON path must not overwrite either input image.")
        result = assess_images(args.before, args.after, config)
        if args.output is not None:
            _write_json_atomic(args.output, result)
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
        return 0
    except AnalysisError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
