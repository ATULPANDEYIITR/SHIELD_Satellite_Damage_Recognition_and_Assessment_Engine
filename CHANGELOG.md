# Changelog

All notable project changes are recorded here. The project is currently in its initial 0.1.0 development stage.

## [0.1.0] - Unreleased

### Added
- Deterministic pre-event/post-event RGB image difference screening.
- Input validation, EXIF orientation normalization, and dimension checks.
- Configurable pixel threshold and bounded tile-level summaries.
- JSON report output with atomic file replacement.
- Python package and command-line interface.
- Unit tests for image comparison, validation, tile metrics, and CLI output.
- CMake C++17 build diagnostic.
- Docker image definition and GitHub Actions CI workflow.

### Known limitations
- No trained model, building detector, semantic damage classes, image registration, cloud mask, or geospatial output.
- Screening bands are heuristic image-change indicators and are not calibrated damage probabilities.
- Hosted CI, a fresh-clone verification, and a release tag remain to be confirmed.
