# SHIELD progress log

## Current status

The original repository state is preserved by both backup-before-agent branch and annotated tag, each pointing to original commit 04c2c96bc0323e3e90cf2f9e7b0d400884c0061b. SHIELD supports ordinary images and optional GeoTIFF screening with valid masks, tile metrics, PNG quicklooks, and georeferenced GeoTIFF change masks. A new security audit identified a vulnerable Pillow release; Pillow and the minimum supported Python version are being upgraded together. The security audit workflow will skip only the unpublished local editable project while auditing installed third-party dependencies.

## Completed

- Confirmed admin, push, and pull permissions on the repository; main is the default unprotected branch.
- Inspected source files, configuration, history, issues, pull requests, and workflows.
- Added installable Python package, image-change screening, JSON reports, CLI, input validation, atomic output, and generated-image tests.
- Added optional valid-pixel masks, coverage-adjusted metrics, transparent PNG overlays, and output-path protections.
- Added optional Rasterio GeoTIFF handling, CRS/transform verification, RGB-band selection, source NoData masks, and georeferenced change-mask output.
- Added complete README setup, usage, troubleshooting, security, and known-limit documentation.
- Added non-root Docker builds for the base and GeoTIFF-enabled variants.
- Added GitHub Actions for Python 3.11-3.13, README quickstart, Rasterio tests, C++17 build, Docker builds, and guarded backup tag creation.
- Created and verified backup-before-agent branch and annotated tag at original commit 04c2c96bc0323e3e90cf2f9e7b0d400884c0061b.
- Verified run 51087403870 passed all eight jobs: Python 3.10-3.13, GeoTIFF support, C++17, Docker base and GeoTIFF builds, and backup tag. Rasterio-enabled suite passed 26 tests.
- Dependency audit run 51088231471 identified 43 Pillow 12.3.0 advisories; the advisory list reports Pillow 13.0.0 as the fixed version. Pillow 13 dropped Python 3.10 support, so this change raises the project's minimum to Python 3.11 rather than retaining a vulnerable Pillow release.
- pip-audit also attempted to audit the local editable SHIELD package as if it were published on PyPI; the workflow now uses the supported --skip-editable option so third-party dependencies remain audited.

## Commits

- Original commit: 04c2c96bc0323e3e90cf2f9e7b0d400884c0061b.
- d6283d2467a3651fa99dd4954367997f7b4b29ef - initial image assessment implementation.
- 2043c028268ddf050a6cb3ea8bae4881902f2ec9 - docs and CI.
- b82414a882867038ea8d5354887bacf3710946e5 - lint correction and CI action update.
- 84f3d8aef6577f33bea1694b54d71a7ab521e8ec - initial plan and CI verification.
- 020e7238401f51434b1931283c14f87f0c523c88 - valid-pixel masks and PNG overlays.
- 0ba513ba94fe0730cb7749e25239846ade4c4f75 - mask reporting lint correction.
- cbffc24e3a34e1f6ccaa582f78587323e00f6955 - guarded backup-tag workflow.
- 255c849d0553ac27a53004851f25f37eb2918118 - record backup tag and CI.
- 84fdb4e8cb6df04b02aaeeb69ac4272f09885843 - initial GeoTIFF support.
- 21f1bbbd601e9d37fb400522c1fd0a1b90da9d51 - optional GeoTIFF import correction.
- 245ac03dbeaa6a773e5e34919795f83dce9bd159 - GeoTIFF lint correction.
- a852e5c3f186ef3f21fdcb202a836175106c2d63 - update report-schema and mask test expectations.
- d7f2c47fdfab4415e28ade097934930f4516a741 - dependency audit and Dependabot configuration.
- Pillow upgrade and audit correction: pending.

## Verification

- Run 51087403870 passed all eight jobs: four Python versions, GeoTIFF support, C++17, Docker builds, and backup tag.
- Rasterio-enabled job passed 26 tests.
- Security run 51088231471 initially failed correctly on the vulnerable Pillow 12.3.0 and local editable-package audit handling; remediation is in progress.
- Standard Python jobs had passed lint, tests, compile, and README quickstart in this security run at the time of the audit finding.

## Outstanding

- This version loads full image arrays into memory. Windowed streaming is needed before very large scenes can be processed reliably.
- No labelled imagery or field-verified ground truth was supplied. SHIELD is not validated as structural damage recognition.
- A version release tag is withheld pending large-scene handling and labelled-data evaluation.
- No deployment or image publication was made because no deployment target or registry was configured. The Docker images were built in CI, not published.
- A separate local clone was not possible in this runtime. GitHub Actions performed fresh checkouts and ran installation, tests, README quickstart, builds, and container build.
