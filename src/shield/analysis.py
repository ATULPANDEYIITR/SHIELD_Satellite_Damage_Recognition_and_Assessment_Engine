"""Deterministic image-change screening with optional GeoTIFF support.

The engine reports visual change indicators. It does not certify structural damage.
"""

from __future__ import annotations

import math
import os
import tempfile
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError


class AnalysisError(ValueError):
    """Raised when input imagery or assessment settings are invalid."""


@dataclass(frozen=True)
class AnalysisConfig:
    """Settings for RGB pixel-difference screening."""

    pixel_threshold: int = 30
    tile_size: int = 256
    input_max_value: float | None = None
    rgb_bands: tuple[int, int, int] | None = None

    def __post_init__(self) -> None:
        if type(self.pixel_threshold) is not int or not 1 <= self.pixel_threshold <= 255:
            raise AnalysisError("pixel_threshold must be an integer between 1 and 255.")
        if type(self.tile_size) is not int or not 16 <= self.tile_size <= 4096:
            raise AnalysisError("tile_size must be an integer between 16 and 4096.")
        if self.input_max_value is not None and (
            isinstance(self.input_max_value, bool)
            or not isinstance(self.input_max_value, (int, float))
            or not math.isfinite(float(self.input_max_value))
            or self.input_max_value <= 0
        ):
            raise AnalysisError("input_max_value must be a finite number greater than zero.")
        if self.rgb_bands is not None:
            try:
                bands = tuple(self.rgb_bands)
            except TypeError as exc:
                raise AnalysisError("rgb_bands must contain three 1-based band indexes.") from exc
            if (
                len(bands) != 3
                or any(type(band) is not int or band < 1 for band in bands)
                or len(set(bands)) != 3
            ):
                raise AnalysisError("rgb_bands must contain three distinct positive integer indexes.")


@dataclass(frozen=True)
class _GeoMetadata:
    crs: str
    transform: Any
    profile: dict[str, Any]


@dataclass(frozen=True)
class _Comparison:
    before: np.ndarray
    after: np.ndarray
    difference: np.ndarray
    valid_mask: np.ndarray
    changed_mask: np.ndarray
    geospatial: _GeoMetadata | None


def _is_geotiff(path: Path) -> bool:
    return path.suffix.lower() in {".tif", ".tiff"}


def _require_rasterio() -> Any:
    try:
        import rasterio
    except ImportError as exc:
        raise AnalysisError(
            "GeoTIFF support requires Rasterio. Install it with: "
            "python -m pip install -e '.[geo]'"
        ) from exc
    return rasterio


def _metadata_from_dataset(dataset: Any, path: Path) -> _GeoMetadata:
    if dataset.crs is None:
        raise AnalysisError(f"GeoTIFF '{path}' has no CRS; assign a valid coordinate reference system.")
    return _GeoMetadata(
        crs=dataset.crs.to_string(),
        transform=dataset.transform,
        profile=dataset.profile.copy(),
    )


def _scale_geotiff_bands(
    data: np.ndarray,
    valid_mask: np.ndarray,
    input_max_value: float | None,
    path: Path,
) -> tuple[np.ndarray, np.ndarray]:
    valid = valid_mask.copy()
    if np.issubdtype(data.dtype, np.floating):
        valid &= np.all(np.isfinite(data), axis=0)
    if not np.any(valid):
        raise AnalysisError(f"GeoTIFF '{path}' contains no valid image pixels.")

    valid_values = data[:, valid].astype(np.float64, copy=False)
    if np.any(valid_values < 0):
        raise AnalysisError(
            f"GeoTIFF '{path}' contains negative values. Prepare a non-negative RGB composite first."
        )

    scale_max = input_max_value
    if scale_max is None:
        if np.issubdtype(data.dtype, np.integer):
            scale_max = float(np.iinfo(data.dtype).max)
        elif np.issubdtype(data.dtype, np.floating):
            observed_max = float(np.max(valid_values))
            scale_max = 1.0 if observed_max <= 1.0 else 255.0
        else:
            raise AnalysisError(f"Unsupported GeoTIFF sample type in '{path}': {data.dtype}")

    scaled = np.clip(data.astype(np.float32) * (255.0 / float(scale_max)), 0, 255)
    return np.rint(scaled).astype(np.uint8), valid


def _load_geotiff_rgb(
    path: Path,
    config: AnalysisConfig,
) -> tuple[np.ndarray, np.ndarray, _GeoMetadata]:
    rasterio = _require_rasterio()
    from rasterio.enums import ColorInterp

    try:
        with rasterio.open(path) as dataset:
            metadata = _metadata_from_dataset(dataset, path)
            if config.rgb_bands is not None:
                indexes = config.rgb_bands
                if max(indexes) > dataset.count:
                    raise AnalysisError(
                        f"Requested RGB band {max(indexes)} but '{path}' contains "
                        f"only {dataset.count} bands."
                    )
            elif dataset.count == 1:
                indexes = (1, 1, 1)
            else:
                colors = dataset.colorinterp
                selected = []
                for color in (ColorInterp.red, ColorInterp.green, ColorInterp.blue):
                    selected.append(colors.index(color) + 1 if color in colors else None)
                if all(index is not None for index in selected):
                    indexes = tuple(selected)
                elif dataset.count >= 3:
                    indexes = (1, 2, 3)
                else:
                    raise AnalysisError(
                        f"GeoTIFF '{path}' needs at least three bands or a single grayscale band."
                    )

            bands = dataset.read(list(indexes), masked=True)
            raw = np.asarray(bands.filled(0))
            raster_valid = ~np.any(np.ma.getmaskarray(bands), axis=0)
            raster_valid &= dataset.dataset_mask() > 0
    except AnalysisError:
        raise
    except (OSError, ValueError, rasterio.errors.RasterioError) as exc:
        raise AnalysisError(f"Could not safely read GeoTIFF '{path}': {exc}") from exc

    rgb, valid = _scale_geotiff_bands(
        raw,
        raster_valid,
        config.input_max_value,
        path,
    )
    return np.moveaxis(rgb, 0, 2), valid, metadata


def _load_geotiff_mask(path: Path) -> tuple[np.ndarray, _GeoMetadata]:
    rasterio = _require_rasterio()
    try:
        with rasterio.open(path) as dataset:
            metadata = _metadata_from_dataset(dataset, path)
            band = dataset.read(1, masked=True)
            values = np.asarray(band.filled(0))
            valid = (~np.ma.getmaskarray(band)) & (dataset.dataset_mask() > 0)
            mask = (values > 0) & valid
            return mask, metadata
    except AnalysisError:
        raise
    except (OSError, ValueError, rasterio.errors.RasterioError) as exc:
        raise AnalysisError(f"Could not safely read GeoTIFF mask '{path}': {exc}") from exc


def _load_pillow_image(path: Path, mode: str) -> np.ndarray:
    if not path.is_file():
        raise AnalysisError(f"Image file does not exist or is not a file: {path}")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as source:
                source.load()
                normalized = ImageOps.exif_transpose(source).convert(mode)
                return np.asarray(normalized, dtype=np.uint8).copy()
    except (
        OSError,
        ValueError,
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise AnalysisError(f"Could not safely read image '{path}': {exc}") from exc


def _load_rgb_input(
    path: Path,
    config: AnalysisConfig,
) -> tuple[np.ndarray, np.ndarray, _GeoMetadata | None]:
    if _is_geotiff(path):
        return _load_geotiff_rgb(path, config)
    image = _load_pillow_image(path, "RGB")
    return image, np.ones(image.shape[:2], dtype=bool), None


def _load_valid_mask(
    path: Path | None,
    expected_shape: tuple[int, int],
) -> tuple[np.ndarray, _GeoMetadata | None]:
    if path is None:
        return np.ones(expected_shape, dtype=bool), None

    if _is_geotiff(path):
        valid, metadata = _load_geotiff_mask(path)
    else:
        valid = _load_pillow_image(path, "L") > 0
        metadata = None

    if valid.shape != expected_shape:
        raise AnalysisError(
            "Valid mask must have the same dimensions as the input images; "
            f"received {valid.shape[1]}x{valid.shape[0]} instead of "
            f"{expected_shape[1]}x{expected_shape[0]}."
        )
    return valid, metadata


def _compare(
    before_path: str | Path,
    after_path: str | Path,
    config: AnalysisConfig,
    valid_mask_path: str | Path | None,
) -> _Comparison:
    before_file = Path(before_path)
    after_file = Path(after_path)
    before, before_data_valid, before_geo = _load_rgb_input(before_file, config)
    after, after_data_valid, after_geo = _load_rgb_input(after_file, config)

    if before.shape != after.shape:
        raise AnalysisError(
            "Images must have identical dimensions after orientation; "
            f"received {before.shape[1]}x{before.shape[0]} and "
            f"{after.shape[1]}x{after.shape[0]}."
        )

    if (before_geo is None) != (after_geo is None):
        raise AnalysisError(
            "Do not mix GeoTIFF and ordinary image inputs. Both images must carry "
            "matching geospatial metadata or both must be non-geospatial images."
        )
    if (
        before_geo is not None
        and after_geo is not None
        and (before_geo.crs != after_geo.crs or before_geo.transform != after_geo.transform)
    ):
        raise AnalysisError(
            "GeoTIFF inputs must use the same CRS and pixel transform. "
            "Reproject and align them before running SHIELD."
        )

    mask_path = Path(valid_mask_path) if valid_mask_path is not None else None
    user_mask, mask_geo = _load_valid_mask(mask_path, before.shape[:2])
    if mask_geo is not None:
        if before_geo is None:
            raise AnalysisError("A georeferenced valid mask requires GeoTIFF image inputs.")
        if mask_geo.crs != before_geo.crs or mask_geo.transform != before_geo.transform:
            raise AnalysisError(
                "GeoTIFF valid mask must use the same CRS and pixel transform as the input images."
            )

    valid_mask = before_data_valid & after_data_valid & user_mask
    if not np.any(valid_mask):
        raise AnalysisError("No valid pixels remain after applying input NoData and valid-mask rules.")

    difference = np.abs(before.astype(np.int16) - after.astype(np.int16)).mean(
        axis=2, dtype=np.float32
    )
    changed_mask = (difference >= config.pixel_threshold) & valid_mask
    return _Comparison(before, after, difference, valid_mask, changed_mask, before_geo)


def _screening_level(changed_fraction: float) -> str:
    if changed_fraction < 0.01:
        return "no_change_detected"
    if changed_fraction < 0.05:
        return "low_change"
    if changed_fraction < 0.20:
        return "moderate_change"
    return "high_change"


def _tile_results(
    before: np.ndarray,
    after: np.ndarray,
    changed_mask: np.ndarray,
    valid_mask: np.ndarray,
    tile_size: int,
) -> list[dict[str, Any]]:
    height, width = changed_mask.shape
    tile_count = math.ceil(width / tile_size) * math.ceil(height / tile_size)
    if tile_count > 10_000:
        raise AnalysisError(
            "The selected tile_size creates more than 10,000 tiles. Increase tile_size."
        )

    results: list[dict[str, Any]] = []
    for y in range(0, height, tile_size):
        for x in range(0, width, tile_size):
            tile_valid = valid_mask[y : y + tile_size, x : x + tile_size]
            tile_changed = changed_mask[y : y + tile_size, x : x + tile_size]
            tile_before = before[y : y + tile_size, x : x + tile_size]
            tile_after = after[y : y + tile_size, x : x + tile_size]
            total = int(tile_valid.size)
            valid_pixels = int(np.count_nonzero(tile_valid))
            changed_pixels = int(np.count_nonzero(tile_changed))
            excluded_pixels = total - valid_pixels

            if valid_pixels == 0:
                fraction = None
                percentage = None
                level = "no_valid_pixels"
            else:
                fraction = changed_pixels / valid_pixels
                percentage = fraction * 100.0
                level = _screening_level(fraction)

            results.append(
                {
                    "x": x,
                    "y": y,
                    "width": int(tile_valid.shape[1]),
                    "height": int(tile_valid.shape[0]),
                    "changed_pixels": changed_pixels,
                    "valid_pixels": valid_pixels,
                    "excluded_pixels": excluded_pixels,
                    "total_pixels": total,
                    "changed_fraction": (
                        round(fraction, 6) if fraction is not None else None
                    ),
                    "change_percent": (
                        round(percentage, 4) if percentage is not None else None
                    ),
                    "screening_level": level,
                    "channel_diagnostics": _channel_diagnostics(
                        tile_before, tile_after, tile_valid
                    ),
                }
            )
    return results


def _channel_diagnostics(
    before: np.ndarray,
    after: np.ndarray,
    valid_mask: np.ndarray,
) -> dict[str, dict[str, float | int]]:
    """Summarize RGB channel differences over pixels included in the assessment."""
    diagnostics: dict[str, dict[str, float | int | None]] = {}
    for channel_index, channel_name in enumerate(("red", "green", "blue")):
        channel_difference = np.abs(
            before[:, :, channel_index].astype(np.int16)
            - after[:, :, channel_index].astype(np.int16)
        )
        values = channel_difference[valid_mask]
        if values.size == 0:
            diagnostics[channel_name] = {
                "mean_absolute_difference": None,
                "p95_absolute_difference": None,
                "max_absolute_difference": None,
            }
            continue
        diagnostics[channel_name] = {
            "mean_absolute_difference": round(float(np.mean(values, dtype=np.float64)), 4),
            "p95_absolute_difference": round(float(np.percentile(values, 95)), 4),
            "max_absolute_difference": int(np.max(values)),
        }
    return diagnostics


def assess_images(
    before_path: str | Path,
    after_path: str | Path,
    config: AnalysisConfig | None = None,
    valid_mask_path: str | Path | None = None,
) -> dict[str, Any]:
    """Compare aligned images and return a JSON-ready heuristic change report.

    A valid mask is optional. White/non-zero mask pixels are analyzed; black
    pixels and source NoData pixels are excluded. GeoTIFF inputs are checked
    for matching CRS and pixel transforms.
    """
    settings = config or AnalysisConfig()
    if not isinstance(settings, AnalysisConfig):
        raise AnalysisError("config must be an AnalysisConfig instance.")

    comparison = _compare(before_path, after_path, settings, valid_mask_path)
    height, width = comparison.valid_mask.shape
    total_pixels = int(height * width)
    valid_pixels = int(np.count_nonzero(comparison.valid_mask))
    excluded_pixels = total_pixels - valid_pixels
    changed_pixels = int(np.count_nonzero(comparison.changed_mask))
    changed_fraction = changed_pixels / valid_pixels
    valid_differences = comparison.difference[comparison.valid_mask]

    if comparison.geospatial is None:
        geo_report: dict[str, Any] = {"georeferenced": False}
    else:
        geo_report = {
            "georeferenced": True,
            "crs": comparison.geospatial.crs,
            "transform_gdal": [
                float(value) for value in comparison.geospatial.transform.to_gdal()
            ],
            "alignment_verified": True,
        }

    return {
        "schema_version": "1.3",
        "engine": "SHIELD",
        "assessment_type": "pre_post_image_change_screening",
        "method": "mean_absolute_rgb_pixel_difference",
        "inputs": {
            "before_filename": Path(before_path).name,
            "after_filename": Path(after_path).name,
            "valid_mask_filename": (
                Path(valid_mask_path).name if valid_mask_path is not None else None
            ),
            "width": int(width),
            "height": int(height),
            "channels": 3,
        },
        "settings": {
            "pixel_threshold": settings.pixel_threshold,
            "tile_size": settings.tile_size,
            "input_max_value": settings.input_max_value,
            "rgb_bands": list(settings.rgb_bands) if settings.rgb_bands else None,
            "valid_mask_used": valid_mask_path is not None,
            "valid_mask_rule": "grayscale value greater than zero is valid",
        },
        "geospatial": geo_report,
        "summary": {
            "screening_level": _screening_level(changed_fraction),
            "changed_pixels": changed_pixels,
            "valid_pixels": valid_pixels,
            "excluded_pixels": excluded_pixels,
            "total_pixels": total_pixels,
            "valid_coverage_percent": round(valid_pixels / total_pixels * 100.0, 4),
            "changed_fraction": round(changed_fraction, 6),
            "change_percent": round(changed_fraction * 100.0, 4),
            "mean_pixel_difference_fraction": round(
                float(np.mean(valid_differences, dtype=np.float64)) / 255.0, 6
            ),
            "p95_pixel_difference_fraction": round(
                float(np.percentile(valid_differences, 95)) / 255.0, 6
            ),
            "channel_diagnostics": _channel_diagnostics(
                comparison.before, comparison.after, comparison.valid_mask
            ),
        },
        "tiles": _tile_results(
            comparison.before,
            comparison.after,
            comparison.changed_mask,
            comparison.valid_mask,
            settings.tile_size,
        ),
        "interpretation": (
            "A changed pixel indicates an observed RGB difference between the supplied images. "
            "It is not proof of disaster damage."
        ),
        "limitations": [
            "Inputs must be accurately co-registered and depict the same area.",
            (
                "A supplied valid mask is only as reliable as the process that created it; "
                "SHIELD does not automatically detect clouds, shadows, or no-data areas."
            ),
            "Lighting, season, sensor, resolution, clouds, shadows, and compression can create false change signals.",
            "This baseline does not identify buildings, classify damage types, register images, or use a trained ML model.",
            "Screening levels are heuristic change bands, not calibrated damage probabilities or engineering assessments.",
            "GeoTIFF processing uses the selected RGB bands and a shared numeric scale; it is not a multispectral or radiometric calibration workflow.",
        ],
    }


def _write_png_change_map(
    destination: Path,
    changed_mask: np.ndarray,
) -> None:
    height, width = changed_mask.shape
    overlay = np.zeros((height, width, 4), dtype=np.uint8)
    overlay[changed_mask] = (255, 48, 32, 220)

    temporary_name: str | None = None
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=destination.parent,
            prefix=f".{destination.stem}.",
            suffix=".png",
            delete=False,
        ) as temporary:
            temporary_name = temporary.name
        Image.fromarray(overlay).save(temporary_name, format="PNG")
        os.replace(temporary_name, destination)
    except (OSError, ValueError) as exc:
        if temporary_name:
            try:
                Path(temporary_name).unlink(missing_ok=True)
            except OSError:
                pass
        raise AnalysisError(f"Could not write change map '{destination}': {exc}") from exc


def _write_geotiff_change_map(
    destination: Path,
    comparison: _Comparison,
) -> None:
    rasterio = _require_rasterio()
    if comparison.geospatial is None:
        raise AnalysisError(
            "GeoTIFF change-map output requires two aligned GeoTIFF input images."
        )

    values = np.full(comparison.valid_mask.shape, 255, dtype=np.uint8)
    values[comparison.valid_mask] = 0
    values[comparison.changed_mask] = 1
    profile = comparison.geospatial.profile.copy()
    profile.update(
        driver="GTiff",
        height=int(values.shape[0]),
        width=int(values.shape[1]),
        count=1,
        dtype="uint8",
        nodata=255,
        compress="deflate",
    )
    profile.pop("photometric", None)
    profile.pop("interleave", None)

    temporary_name: str | None = None
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=destination.parent,
            prefix=f".{destination.stem}.",
            suffix=".tif",
            delete=False,
        ) as temporary:
            temporary_name = temporary.name
        with rasterio.open(temporary_name, "w", **profile) as output:
            output.write(values, 1)
        os.replace(temporary_name, destination)
    except (OSError, ValueError, rasterio.errors.RasterioError) as exc:
        if temporary_name:
            try:
                Path(temporary_name).unlink(missing_ok=True)
            except OSError:
                pass
        raise AnalysisError(f"Could not write GeoTIFF change map '{destination}': {exc}") from exc


def save_change_map(
    before_path: str | Path,
    after_path: str | Path,
    output_path: str | Path,
    config: AnalysisConfig | None = None,
    valid_mask_path: str | Path | None = None,
) -> Path:
    """Save a transparent PNG quicklook or georeferenced GeoTIFF change mask.

    PNG changed pixels are red with transparent unchanged/excluded pixels.
    GeoTIFF values are 1=changed, 0=unchanged, and 255=NoData/excluded.
    """
    settings = config or AnalysisConfig()
    if not isinstance(settings, AnalysisConfig):
        raise AnalysisError("config must be an AnalysisConfig instance.")

    destination = Path(output_path)
    suffix = destination.suffix.lower()
    if suffix not in {".png", ".tif", ".tiff"}:
        raise AnalysisError("Change map output must use .png, .tif, or .tiff.")

    protected_paths = [Path(before_path), Path(after_path)]
    if valid_mask_path is not None:
        protected_paths.append(Path(valid_mask_path))
    destination_resolved = destination.resolve()
    if any(destination_resolved == path.resolve() for path in protected_paths):
        raise AnalysisError("Change map output must not overwrite an input image or valid mask.")

    comparison = _compare(before_path, after_path, settings, valid_mask_path)
    if suffix == ".png":
        _write_png_change_map(destination, comparison.changed_mask)
    else:
        _write_geotiff_change_map(destination, comparison)

    return destination
