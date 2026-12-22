# SHIELD: Satellite Damage Recognition and Assessment Engine

SHIELD is a local, reproducible baseline for comparing pre-event and post-event satellite or aerial images. It measures visible RGB changes, summarizes those changes by image tile, and writes a machine-readable JSON report.

**Important:** SHIELD currently performs image-change screening. It does not recognize buildings, determine the cause of a change, classify structural damage, or provide an engineering damage assessment. Its screening bands are heuristic and must not be interpreted as calibrated damage probabilities.

## Features

- Compare two co-registered raster images supported by Pillow.
- Apply EXIF orientation and normalize inputs to RGB.
- Calculate per-pixel mean absolute RGB difference.
- Count changed pixels using a configurable threshold.
- Summarize change percentage globally and by fixed-size image tiles.
- Write a deterministic JSON report suitable for downstream review.
- Reject unreadable images, mismatched dimensions, invalid settings, and output paths that would overwrite an input.
- Run locally or in a non-root Docker container.

## Requirements

- Python 3.10 or newer.
- pip.
- Optional: CMake 3.20+ and a C++17 compiler for the native build diagnostic.
- Optional: Docker for containerized runs.

## Install

From the repository root, using Windows PowerShell:

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    python -m pip install -e ".[dev]"

On macOS or Linux:

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -e ".[dev]"

## Usage

Place the pre-event and post-event images in a local folder. The images must cover the same area, have the same dimensions after EXIF orientation, and be accurately aligned.

    python -m shield assess --before data/before.png --after data/after.png --output reports/assessment.json

The installed console command is also available:

    shield assess --before data/before.png --after data/after.png --output reports/assessment.json

Useful options:

| Option | Default | Description |
|---|---:|---|
| --before | Required | Pre-event image path |
| --after | Required | Post-event image path |
| --output | stdout only | Optional JSON report path |
| --threshold | 30 | Mean absolute RGB difference threshold, integer 1-255 |
| --tile-size | 256 | Tile width and height in pixels, integer 16-4096 |

A pixel is counted as changed when its mean absolute RGB channel difference is greater than or equal to the configured threshold. The global and tile screening bands are: under 1% (no change detected), 1-5% (low), 5-20% (moderate), and 20% or more (high). These are triage bands, not validated damage classes.

The JSON report includes image dimensions, settings, changed-pixel counts, overall percentage, mean and 95th-percentile pixel difference, tile coordinates, and limitations. Output JSON is written atomically to reduce the risk of partial files.

Exit codes: 0 for a completed assessment, 2 for invalid input or an assessment/output error. When no output path is supplied, the report is printed to standard output.

## Testing

Install development dependencies and run:

    ruff check src tests main.py
    pytest
    python -m compileall -q src tests

The tests generate temporary images and do not require satellite datasets or network access.

## Native build diagnostic

The C++ target checks that the repository's native build configuration compiles. It is not the image-analysis implementation. The Python package is the supported assessment engine.

    cmake -S . -B build
    cmake --build build --parallel
    ./build/shield_cpp --version

On Windows, run the executable at build\Debug\shield_cpp.exe or the corresponding configuration-specific output path.

## Docker

Build the image:

    docker build -t shield:local .

Run an assessment with a mounted data folder:

    docker run --rm --user 10001:10001 -v "$(pwd)/data:/data" shield:local assess --before /data/before.png --after /data/after.png --output /data/assessment.json

The container runs as the unprivileged shield user (UID 10001). Ensure the mounted directory is writable by that UID. The container does not expose a network service or upload imagery.

## Architecture

    .
    ├── src/shield/
    │   ├── analysis.py       # Image loading, validation, pixel and tile metrics
    │   ├── cli.py            # Argument parsing and atomic JSON output
    │   └── __main__.py       # python -m shield entry point
    ├── tests/                # Unit and CLI tests using generated images
    ├── main.py               # Compatibility entry point
    ├── main.cpp              # Native build diagnostic only
    ├── CMakeLists.txt
    ├── Dockerfile
    └── .github/workflows/ci.yml

The analysis path is intentionally deterministic: load each image, apply EXIF orientation, convert to RGB, require equal dimensions, calculate pixel differences, apply the threshold, and aggregate changed pixels into row-major tiles.

## Configuration and data handling

SHIELD has no required environment variables, API keys, accounts, or external services. See .env.example; it is retained as a documented template, not loaded by the application. Input images are processed locally. Do not commit sensitive or restricted imagery to the repository.

## Limitations and safe use

- Images should be orthorectified/co-registered, cloud-free, and comparable in resolution and acquisition conditions.
- This version does not perform image registration, cloud masking, geospatial reprojection, object detection, building segmentation, or semantic damage classification.
- Seasonal changes, vegetation, illumination, shadows, sensor differences, and compression artifacts can look like damage.
- No model has been trained or validated against field observations in this repository.
- Review the source imagery and supporting evidence before taking action. Do not use the output as the sole basis for emergency response, safety, insurance, or engineering decisions.

## Troubleshooting

- **Image cannot be read:** confirm the path exists and that Pillow supports the file format.
- **Dimensions do not match:** prepare both images to the same pixel dimensions and grid before running SHIELD.
- **Many false changes:** inspect alignment, clouds, shadows, acquisition dates, illumination, and threshold choice. Raising the threshold can reduce sensitivity but may hide real changes.
- **Too many tiles:** increase --tile-size; reports are capped at 10,000 tiles.
- **Docker cannot write the report:** grant UID 10001 write access to the mounted directory or use an appropriate container user mapping.
- **CMake is unavailable:** the Python assessment pipeline does not require the native C++ diagnostic.

## Development status

This is version 0.1.0, an initial change-screening baseline. See PLAN.md, PROGRESS.md, and CHANGELOG.md for delivery status and known gaps.
