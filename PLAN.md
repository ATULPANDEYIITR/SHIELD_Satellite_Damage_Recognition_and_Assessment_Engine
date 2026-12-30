# SHIELD implementation plan

## Purpose

Deliver a reproducible, local tool for preliminary change screening between co-registered pre-event and post-event satellite or aerial imagery. Keep the initial implementation transparent and deterministic. Do not describe pixel changes as confirmed structural damage.

## Definition of done

- [x] Provide an installable Python package and command-line entry point.
- [x] Load supported raster images safely, apply EXIF orientation, and validate dimensions.
- [x] Calculate global pixel-change metrics and bounded tile summaries.
- [x] Report per-channel RGB difference diagnostics globally and within each valid-pixel tile.
- [x] Support optional valid-pixel masks and report coverage-adjusted metrics.
- [x] Produce an optional transparent PNG quicklook of detected changes.
- [x] Validate command-line settings and reject unsafe input/output path collisions.
- [x] Write JSON reports and PNG maps with atomic replacement.
- [x] Add unit and CLI tests using generated test images.
- [x] Add optional GeoTIFF input/output with CRS and pixel-transform verification.
- [x] Add RGB band selection, NoData masking, and georeferenced change-mask outputs.
- [x] Document installation, usage, limitations, configuration, and troubleshooting.
- [x] Add repeatable CI for linting, tests, README quickstart, geospatial tests, security audits, native build, and container builds.
- [x] Add a non-root Docker execution configuration for base and GeoTIFF-enabled images.
- [x] Verify fresh GitHub checkouts can install and run the README quickstart.
- [x] Upgrade Pillow to a security-fixed release and align the supported Python versions.
- [ ] Verify dependency and source security audit jobs pass on the development branch with only the documented, temporary Pillow advisory exception.
- [ ] Upgrade to a verified Pillow 13.1.0-or-newer patched release and remove the temporary audit exception.
- [x] Preserve the original repository state on backup-before-agent branch and annotated tag.
- [ ] Implement windowed/streaming processing for very large satellite scenes.
- [ ] Perform a real-world evaluation against labelled imagery before making any damage-recognition claims.
- [ ] Create a version release tag after large-scene handling and labelled-data evaluation are complete.

## Prioritized milestones

1. **Core assessment:** deterministic RGB difference, input checks, global and tile metrics. Completed.
2. **Quality controls:** unit tests, CLI validation, bounded tile output, atomic report writing. Completed.
3. **Usability:** valid-pixel masking, coverage reporting, transparent PNG quicklook, GeoTIFF output, and global/tile per-channel RGB diagnostics. Development-branch CI verification pending.
4. **Build and delivery:** Python packaging, CMake diagnostic, base and GeoTIFF Docker builds, CI, README quickstart, backup tag, dependency and source security checks. Security audit verification pending.
5. **Release readiness:** windowed large-scene processing, labelled-data evaluation, and a version release tag after validation. Not complete.

## Decisions

- Python is the primary analysis implementation because the image-processing path depends on Pillow and NumPy.
- Python 3.11 is the minimum supported version because the security-fixed Pillow 13 release no longer supports Python 3.10.
- The existing C++ project is retained as a C++17 build diagnostic, not presented as a second analysis engine.
- Inputs must have equal dimensions and be co-registered. This baseline does not silently resample or align images.
- White/non-zero valid-mask pixels are included; black pixels are excluded. The tool does not create masks automatically.
- GeoTIFFs must share CRS and pixel transform. A matching grid does not prove image registration.
- GeoTIFF values are scaled to 8-bit from the selected RGB bands; this is not multispectral or radiometric calibration.
- PNG quicklooks are not georeferenced. GeoTIFF masks preserve CRS and pixel transform.
- The assessment bands are heuristic change bands. No probability or structural-damage label is emitted.
- No cloud deployment target, registry, credentials, or paid service was configured; no external deployment or cost was initiated.

## Release constraints

The branch and annotated backup tag both preserve original commit 04c2c96bc0323e3e90cf2f9e7b0d400884c0061b. The backup tag is created after all CI verification jobs pass on main. A version release tag will be held until large-scene processing and a representative, labelled-data evaluation are complete.
