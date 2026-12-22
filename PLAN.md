# SHIELD implementation plan

## Purpose

Deliver a reproducible, local tool for preliminary change screening between co-registered pre-event and post-event satellite or aerial imagery. Keep the initial implementation transparent and deterministic. Do not describe pixel changes as confirmed structural damage.

## Definition of done

- [x] Document the initial repository state and identify the supported application scope.
- [x] Provide an installable Python package and command-line entry point.
- [x] Load supported raster images safely, apply EXIF orientation, and validate dimensions.
- [x] Calculate global pixel-change metrics and bounded tile summaries.
- [x] Validate command-line settings and reject unsafe output-path collisions.
- [x] Write JSON reports with atomic replacement.
- [x] Add unit and CLI tests using generated test images.
- [x] Document installation, usage, limitations, configuration, and troubleshooting.
- [x] Add a repeatable CI workflow for linting, Python tests, native build, and container build.
- [x] Add a non-root Docker execution configuration.
- [x] Obtain a successful hosted CI run on the committed branch.
- [ ] Verify a separate fresh clone by following only README instructions.
- [ ] Create backup and release tags when a Git tag-creation operation is available.
- [ ] Perform a real-world evaluation against labelled imagery before making any damage-recognition claims.

## Prioritized milestones

1. **Core assessment:** deterministic RGB difference, input checks, global and tile metrics. Completed in the initial implementation commit.
2. **Quality controls:** unit tests, CLI validation, bounded tile output, atomic report writing. Completed; 12 tests pass in the hosted matrix.
3. **Build and delivery:** Python packaging, CMake diagnostic, container definition, CI workflow. Completed and verified by hosted CI.
4. **Documentation and handoff:** setup, usage, architecture, limitations, changelog, and progress log. Completed.
5. **Release readiness:** separate fresh-clone verification, backup/release tags, and representative labelled-data evaluation. Not yet complete.

## Decisions

- Python is the primary analysis implementation because the image-processing path depends on Pillow and NumPy.
- The existing C++ project is retained as a C++17 build diagnostic, not presented as a second analysis engine.
- Inputs must have equal dimensions and be co-registered. This baseline does not silently resample or align images.
- The assessment bands are heuristic change bands. No probability or structural-damage label is emitted.
- No cloud deployment target, registry, credentials, or paid service was configured; no external deployment or cost was initiated.

## Verification constraints

The connected GitHub integration can read and write repository objects, but it does not provide a local shell, clone, or Git tag-creation operation. A local clone attempt also failed because this runtime could not resolve github.com. GitHub Actions checked out the committed repository and successfully installed, linted, tested, compiled, built, and containerized the project. These constraints are recorded rather than treating separate local or release checks as passed.
