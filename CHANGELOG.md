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
- JSON report output with atomic file replacement.
- Python package and command-line interface.
- Unit and CLI tests for image comparison, masking, PNG output, validation, and report writing.
- CMake C++17 build diagnostic.
- Docker image definition and GitHub Actions CI workflow.

### Known limitations
- No trained model, building detector, semantic damage classes, automated image registration, automated cloud mask, or geospatial output.
- The PNG change overlay is not georeferenced.
- Screening bands are heuristic image-change indicators and are not calibrated damage probabilities.
- A separate local fresh-clone verification, Git release tag, and real-world labelled-data evaluation remain to be confirmed.
