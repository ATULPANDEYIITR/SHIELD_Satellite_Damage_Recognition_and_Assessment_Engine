# Changelog

All notable project changes are recorded here. The project is currently in its initial 0.1.0 development stage.

## [0.1.0] - Unreleased

### Added
- Deterministic pre-event/post-event RGB image difference screening.
- Input validation, EXIF orientation normalization, and dimension checks.
- Configurable pixel threshold and bounded tile-level summaries.
- Optional valid-pixel mask for excluding manually identified cloud, shadow, and no-data areas.
- Valid-coverage-aware global and per-tile report metrics.
- Optional transparent PNG change overlay.
- Optional GeoTIFF input and output with CRS/pixel-transform checks.
- Configurable 1-based RGB band selection and shared source-value scaling.
- Source NoData handling and georeferenced GeoTIFF change-mask output.
- JSON report output with atomic file replacement.
- Per-channel red, green, and blue mean, 95th-percentile, and maximum absolute difference metrics globally and per tile over valid pixels; empty tiles use null metrics (report schema 1.4).
- Python package and command-line interface.
- Unit and CLI tests for image comparison, masking, PNG output, validation, and report writing.
- Geospatial tests for CRS, transforms, band selection, masks, and GeoTIFF output.
- CMake C++17 build diagnostic.
- Base and GeoTIFF-enabled Docker images running as a non-root user.
- GitHub Actions for Python, GeoTIFF tests, native build, container builds, and backup tag.
- Automated dependency vulnerability audit and Bandit source security checks.
- Dependabot weekly updates for Python packages, GitHub Actions, and Docker images.
- Pillow upgrade to the 13.x line; minimum supported Python version is now 3.11.
- Temporarily scope the dependency audit exception to CVE-2026-137940 while no patched Pillow release is published; all other dependency findings remain blocking.

### Verification
- GitHub Actions run 51087403870 passed all eight jobs, including Python 3.10-3.13, GeoTIFF tests, C++17, both Docker images, and backup-tag verification.
- Rasterio-enabled suite passed 26 tests.
- Security audit identified CVE-2026-137940 in Pillow 13.0.0 on 30 December 2026. The advisory has no published fix yet; the affected ImageMath operations are not used by SHIELD. A narrowly scoped, temporary audit exception is tracked until the upstream fix is available.
- The annotated backup-before-agent tag points to original initialization commit 04c2c96bc0323e3e90cf2f9e7b0d400884c0061b.

### Known limitations
- No trained model, building detector, semantic damage classes, automated image registration, or automated cloud mask.
- Analysis currently loads full input arrays into memory; very large scenes need windowed streaming support.
- PNG change overlays are not georeferenced; GeoTIFF masks preserve CRS and pixel transforms.
- Screening bands are heuristic image-change indicators and are not calibrated damage probabilities.
- A version release tag and real-world labelled-data evaluation remain outstanding.
