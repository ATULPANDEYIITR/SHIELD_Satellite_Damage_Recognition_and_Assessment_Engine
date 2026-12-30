# SHIELD: Satellite Damage Recognition and Assessment Engine

SHIELD is a local, reproducible baseline for comparing pre-event and post-event satellite or aerial images. It measures visible RGB changes, summarizes those changes by image tile, supports user-supplied valid-pixel masks, and produces PNG quicklooks or georeferenced GeoTIFF change masks.

**Important:** SHIELD currently performs image-change screening. It does not recognize buildings, determine the cause of a change, classify structural damage, or provide an engineering damage assessment. Its screening bands are heuristic and must not be interpreted as calibrated damage probabilities.

## Features

- Compare co-registered PNG, JPEG, and optional GeoTIFF images.
- Validate GeoTIFF CRS and pixel transforms before comparison.
- Select RGB bands from multispectral GeoTIFFs.
- Convert integer and floating GeoTIFF sample values to a shared 8-bit comparison scale.
- Apply EXIF orientation to ordinary image inputs and normalize them to RGB.
- Calculate per-pixel mean absolute RGB difference.
- Count changed pixels using a configurable threshold.
- Exclude cloud, shadow, or no-data areas using optional user-supplied valid-pixel masks.
- Summarize change percentage globally and by fixed-size image tiles, with valid coverage per tile.
- Report per-channel RGB mean, 95th-percentile, and maximum absolute differences over valid pixels, globally and for each analysis tile.
- Generate a transparent PNG layer or a georeferenced single-band GeoTIFF change mask.
- Write a machine-readable JSON report atomically.
- Reject unreadable images, mismatched dimensions or geospatial grids, invalid settings, empty masks, and unsafe output-path collisions.
- Run locally or in a non-root Docker container.

## Requirements

- Python 3.11 or newer.
- pip.
- Optional: Rasterio for GeoTIFF reading and writing.
- Optional: CMake 3.20+ and a C++17 compiler for the native build diagnostic.
- Optional: Docker for containerized runs.

Python 3.10 is no longer supported because the security-updated Pillow 13 line requires Python 3.11 or newer.

## Install

From the repository root, using Windows PowerShell:

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    python -m pip install -e ".[dev]"

To enable GeoTIFF support:

    python -m pip install -e ".[dev,geo]"

On macOS or Linux:

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -e ".[dev]"

Add the optional geo extra to the install command when GeoTIFF input or output is needed.

## Usage

Place the pre-event and post-event images in a local folder. Ordinary images must cover the same area, have the same dimensions after EXIF orientation, and be accurately aligned.

Basic assessment:

    python -m shield assess --before data/before.png --after data/after.png --output reports/assessment.json

Assessment with a valid-pixel mask and visual change overlay:

    python -m shield assess --before data/before.png --after data/after.png --valid-mask data/valid-mask.png --output reports/assessment.json --change-map reports/change-map.png

GeoTIFF assessment with a user-selected RGB composite and georeferenced output:

    python -m shield assess --before data/before.tif --after data/after.tif --bands 4 3 2 --input-max 10000 --valid-mask data/valid-mask.tif --output reports/assessment.json --change-map reports/change-mask.tif

The installed console command is also available:

    shield assess --before data/before.png --after data/after.png --output reports/assessment.json

Useful options:

| Option | Default | Description |
|---|---:|---|
| --before | Required | Pre-event image or GeoTIFF path |
| --after | Required | Post-event image or GeoTIFF path |
| --valid-mask | None | Optional mask; non-zero pixels are analyzed |
| --output | stdout only | Optional JSON report path |
| --change-map | None | PNG quicklook or GeoTIFF change-mask path |
| --threshold | 30 | Mean absolute RGB difference threshold, integer 1-255 |
| --tile-size | 256 | Tile width and height in pixels, integer 16-4096 |
| --input-max | Type-dependent | GeoTIFF sample value mapped to 255 |
| --bands | Automatic | Three 1-based GeoTIFF band indexes in RED GREEN BLUE order |

## GeoTIFF handling

GeoTIFF support is optional and requires Rasterio. Both pre-event and post-event images must be GeoTIFFs or both must be ordinary images. When GeoTIFFs are used, SHIELD requires matching dimensions, CRS, and pixel transforms. It does not silently reproject, resample, or register imagery.

For GeoTIFFs, SHIELD uses RGB color interpretations when available. Otherwise it uses the first three bands, or repeats a single grayscale band. Use --bands RED GREEN BLUE to explicitly select 1-based band indexes, for example 4 3 2 for a particular natural-color composite. Band selection depends on the sensor and source product.

GeoTIFF samples are scaled to 8-bit before comparison. Unsigned or signed integer imagery defaults to the sample type maximum; floating imagery defaults to 1.0 when all valid values are in the 0-1 range, otherwise 255. Use --input-max to provide a shared maximum for both dates. For example, --input-max 10000 maps a source value of 10000 to 255. Choose a scale appropriate to the source product and apply the same value to both dates. This is not radiometric calibration.

A GeoTIFF valid mask must share the same CRS and pixel transform as the input images. An ordinary PNG mask may also be used when it has the same dimensions and is already aligned to the same pixel grid. Source NoData and masked pixels are excluded from the valid-pixel count.

### Change-map outputs

PNG output is a transparent RGBA layer. Changed valid pixels are red; unchanged and excluded pixels remain transparent. It is a quicklook and has no CRS or geospatial transform.

GeoTIFF output is a single-band Byte raster on the post-event image grid. Values are 1 for changed pixels, 0 for valid unchanged pixels, and 255 for NoData or excluded pixels. The CRS and pixel transform are copied from the aligned input GeoTIFFs.

## Valid-pixel masks

A PNG or GeoTIFF mask must have the same dimensions as the input images. A grayscale pixel value greater than zero means include the pixel; black pixels are ignored. Use a separately prepared mask to exclude clouds, shadows, water, image borders, or other no-data regions. SHIELD does not generate or validate mask quality automatically.

The report includes analyzed pixels, excluded pixels, total pixels, valid coverage percentage, per-tile valid coverage, and per-channel RGB difference diagnostics. Each channel reports mean, 95th-percentile, and maximum absolute difference over the valid-pixel set, both globally and within each tile. Tiles with no valid pixels return null channel statistics rather than misleading zero values. Tile change percentages use valid pixels as the denominator. A tile with no valid pixels is marked no_valid_pixels instead of reporting a misleading zero change.

A pixel is counted as changed when its mean absolute RGB channel difference is greater than or equal to the configured threshold. The global and tile screening bands are: under 1% (no change detected), 1-5% (low), 5-20% (moderate), and 20% or more (high). These are triage bands, not validated damage classes.

## Testing

Install development dependencies and run:

    ruff check src tests main.py
    pytest
    python -m compileall -q src tests

For GeoTIFF tests, install the geo extra. CI installs Rasterio in a separate geospatial job and tests CRS alignment, transform mismatch rejection, band selection, masks, and georeferenced output.

## Security checks

Run the source security and dependency checks locally with:

    python -m pip install pip-audit bandit
    pip-audit --skip-editable
    bandit -r src -ll

The editable local SHIELD package is skipped by pip-audit; its installed third-party dependencies are still audited. GitHub Actions runs both checks against the application and optional GeoTIFF dependencies. Dependabot is configured for weekly updates to Python packages, GitHub Actions, and the Docker base image. Review dependency update pull requests and keep CI green before merging them.

**Temporary, narrowly scoped exception (30 December 2026):** The audit command excludes only `CVE-2026-137940` while Pillow 13.0.0 remains the newest available release. The advisory affects Pillow's `ImageMath` integer divide and modulo operators; SHIELD does not import or call `PIL.ImageMath`. No patched Pillow release is currently published. This exception is a documented risk decision, not a claim that Pillow 13.0.0 is fixed. All other dependency findings continue to fail the audit. Remove `--ignore-vuln CVE-2026-137940`, upgrade the dependency constraint to `Pillow>=13.1.0,<14`, and rerun the full test and audit suites as soon as the upstream patched release is published and verified.

## Native build diagnostic

The C++ target checks that the repository's native build configuration compiles. It is not the image-analysis implementation. The Python package is the supported assessment engine.

    cmake -S . -B build
    cmake --build build --parallel
    ./build/shield_cpp --version

On Windows, run the executable at build\Debug\shield_cpp.exe or the corresponding configuration-specific output path.

## Docker

Build the lightweight image:

    docker build -t shield:local .

Build the GeoTIFF-enabled image:

    docker build --build-arg SHIELD_EXTRAS=geo -t shield:geo .

Run a local assessment with a mounted data folder:

    docker run --rm --user 10001:10001 -v "$(pwd)/data:/data" shield:local assess --before /data/before.png --after /data/after.png --output /data/assessment.json

For GeoTIFF files, use the GeoTIFF-enabled image. Ensure mounted input and output directories are readable and writable by UID 10001. The container does not expose a network service or upload imagery.

## Architecture

    .
    ├── src/shield/
    │   ├── analysis.py       # Image loading, GeoTIFF checks, comparison, masks, outputs
    │   ├── cli.py            # Argument parsing and atomic JSON output
    │   └── __main__.py       # python -m shield entry point
    ├── tests/                # Unit, CLI, and optional geospatial tests
    ├── main.py               # Compatibility entry point
    ├── main.cpp              # Native build diagnostic only
    ├── CMakeLists.txt
    ├── Dockerfile
    └── .github/workflows/ci.yml

The analysis path is deterministic: read inputs, verify alignment, apply the optional valid mask and source NoData masks, scale RGB values, calculate pixel differences, apply the threshold, and aggregate valid changes into row-major tiles.

## Configuration and data handling

SHIELD has no required environment variables, API keys, accounts, or external services. See .env.example; it is retained as a documented template, not loaded by the application. Input imagery and masks are processed locally. Do not commit sensitive or restricted imagery to the repository.

## Limitations and safe use

- Images must be accurately co-registered; matching CRS and affine transforms do not prove that the imagery itself is correctly registered.
- A user-supplied valid mask can exclude selected areas, but SHIELD does not automatically detect clouds, shadows, or no-data areas outside source GeoTIFF masks.
- This version does not perform image registration, automated cloud masking, orthorectification, object detection, building segmentation, or semantic damage classification.
- The GeoTIFF mode compares a selected three-band RGB composite; it is not a multispectral feature model.
- The current analysis loads the selected scene arrays into memory. Very large scenes may require external cropping or subdivision; windowed streaming analysis is not yet implemented.
- Seasonal changes, vegetation, illumination, shadows, sensor differences, and compression artifacts can look like damage.
- No model has been trained or validated against field observations in this repository.
- Review source imagery and supporting evidence before taking action. Do not use the output as the sole basis for emergency response, safety, insurance, or engineering decisions.

## Troubleshooting

- **Image cannot be read:** confirm the path exists and that Pillow or Rasterio supports the file format.
- **GeoTIFF support unavailable:** install the optional geo extra.
- **CRS or transform mismatch:** reproject and align both images to the same grid before running SHIELD. SHIELD does not reproject them.
- **Unexpected brightness or few changed pixels in GeoTIFFs:** check the sample data range and set an appropriate shared --input-max value.
- **Wrong colors in a multispectral GeoTIFF:** select the intended RGB bands using --bands RED GREEN BLUE.
- **Mask does not align:** make the mask dimensions, CRS, and transform match the input grid.
- **No valid pixels:** inspect the mask and source NoData values; white/non-zero pixels are included and black pixels are excluded.
- **Too many tiles:** increase --tile-size; reports are capped at 10,000 tiles.
- **PNG change map is blank:** no valid pixel met the difference threshold, or the mask excluded changed pixels.
- **GeoTIFF output is rejected:** georeferenced output requires two GeoTIFF inputs with the same CRS and transform.
- **Docker cannot write the report:** grant UID 10001 write access to the mounted directory or use an appropriate container user mapping.
- **CMake is unavailable:** the Python assessment pipeline does not require the native C++ diagnostic.

## Development status

This is version 0.1.0, an initial change-screening baseline. See PLAN.md, PROGRESS.md, and CHANGELOG.md for delivery status and remaining validation work.
