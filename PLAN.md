# SHIELD implementation plan

## Purpose

Deliver a reproducible, local tool for preliminary change screening between co-registered pre-event and post-event satellite or aerial imagery. Keep the initial implementation transparent and deterministic. Do not describe pixel changes as confirmed structural damage.

## Definition of done

- [x] Provide an installable Python package and command-line entry point.
- [x] Load supported raster images safely, apply EXIF orientation, and validate dimensions.
- [x] Calculate global pixel-change metrics and bounded tile summaries.
- [x] Support optional valid-pixel masks and report coverage-adjusted metrics.
- [x] Produce an optional transparent PNG quicklook of detected changes.
- [x] Validate command-line settings and reject unsafe input/output path collisions.
- [x] Write JSON reports and PNG maps with atomic replacement.
- [x] Add unit and CLI tests using generated test images.
- [x] Document installation, usage, limitations, configuration, and troubleshooting.
- [x] Add repeatable CI for linting, tests, README quickstart, native build, and container build.
- [x] Add a non-root Docker execution configuration.
- [x] Obtain a successful hosted CI run on the committed branch.
- [x] Preserve the original repository state on backup-before-agent branch.
- [ ] Create actual backup and release Git tags when a tag-creation operation is available.
- [ ] Perform a real-world evaluation against labelled imagery before making any damage-recognition claims.
- [ ] Implement geospatial GeoTIFF handling and CRS/transform verification before claiming native geospatial workflows.

## Prioritized milestones

1. **Core assessment:** deterministic RGB difference, input checks, global and tile metrics. Completed.
2. **Quality controls:** unit tests, CLI validation, bounded tile output, atomic report writing. Completed.
3. **Usability:** valid-pixel masking, coverage reporting, transparent change-map quicklook. Implemented in current change; CI verification pending.
4. **Build and delivery:** Python packaging, CMake diagnostic, container definition, CI workflow. Completed and verified by hosted CI.
5. **Release readiness:** Git tags, labelled-data evaluation, and geospatial raster support. Not complete.

## Decisions

- Python is the primary analysis implementation because the image-processing path depends on Pillow and NumPy.
- The existing C++ project is retained as a C++17 build diagnostic, not presented as a second analysis engine.
- Inputs must have equal dimensions and be co-registered. This baseline does not silently resample or align images.
- White/non-zero valid-mask pixels are included; black pixels are excluded. The tool does not create masks automatically.
- The optional PNG map is transparent and not georeferenced.
- The assessment bands are heuristic change bands. No probability or structural-damage label is emitted.
- No cloud deployment target, registry, credentials, or paid service was configured; no external deployment or cost was initiated.

## Verification constraints

The connected GitHub integration can read and write repository objects and branches, but it does not expose a Git tag or GitHub Release creation operation. A recoverable backup branch was created at the original commit. GitHub Actions checks out the committed repository and is used for installation, test, build, quickstart, and container verification. No labelled satellite dataset was supplied.
