"""Deterministic pre/post imagery change screening, not semantic damage detection."""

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

    def __post_init__(self) -> None:
        if type(self.pixel_threshold) is not int or not 1 <= self.pixel_threshold <= 255:
            raise AnalysisError("pixel_threshold must be an integer between 1 and 255.")
        if type(self.tile_size) is not int or not 16 <= self.tile_size <= 4096:
            raise AnalysisError("tile_size must be an integer between 16 and 4096.")


@dataclass(frozen=True)
class _Comparison:
    before: np.ndarray
    after: np.ndarray
    difference: np.ndarray
    valid_mask: np.ndarray
    changed_mask: np.ndarray


def _load_image(path: Path, mode: str) -> np.ndarray:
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


def _load_valid_mask(path: Path | None, expected_shape: tuple[int, int]) -> np.ndarray:
    if path is None:
        return np.ones(expected_shape, dtype=bool)

    mask = _load_image(path, "L")
    if mask.shape != expected_shape:
        raise AnalysisError(
            "Valid mask must have the same dimensions as the input images; "
            f"received {mask.shape[1]}x{mask.shape[0]} instead of "
            f"{expected_shape[1]}x{expected_shape[0]}."
        )
    valid = mask > 0
    if not np.any(valid):
        raise AnalysisError("Valid mask excludes every pixel; at least one valid pixel is required.")
    return valid


def _compare(
    before_path: str | Path,
    after_path: str | Path,
    config: AnalysisConfig,
    valid_mask_path: str | Path | None,
) -> _Comparison:
    before_file = Path(before_path)
    after_file = Path(after_path)
    before = _load_image(before_file, "RGB")
    after = _load_image(after_file, "RGB")
    if before.shape != after.shape:
        raise AnalysisError(
            "Images must have identical dimensions after EXIF orientation; "
            f"received {before.shape[1]}x{before.shape[0]} and "
            f"{after.shape[1]}x{after.shape[0]}."
        )

    mask_path = Path(valid_mask_path) if valid_mask_path is not None else None
    valid_mask = _load_valid_mask(mask_path, before.shape[:2])
    difference = np.abs(before.astype(np.int16) - after.astype(np.int16)).mean(
        axis=2, dtype=np.float32
    )
    changed_mask = (difference >= config.pixel_threshold) & valid_mask
    return _Comparison(before, after, difference, valid_mask, changed_mask)


def _screening_level(changed_fraction: float) -> str:
    if changed_fraction < 0.01:
        return "no_change_detected"
    if changed_fraction < 0.05:
        return "low_change"
    if changed_fraction < 0.20:
        return "moderate_change"
    return "high_change"


def _tile_results(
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
                }
            )
    return results


def assess_images(
    before_path: str | Path,
    after_path: str | Path,
    config: AnalysisConfig | None = None,
    valid_mask_path: str | Path | None = None,
) -> dict[str, Any]:
    """Compare aligned images and return a JSON-ready heuristic change report.

    A valid mask is optional. White/non-zero mask pixels are analyzed; black
    pixels are excluded. Mask dimensions must match the oriented input images.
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

    return {
        "schema_version": "1.1",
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
            "valid_mask_used": valid_mask_path is not None,
            "valid_mask_rule": "grayscale value greater than zero is valid",
        },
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
        },
        "tiles": _tile_results(
            comparison.changed_mask, comparison.valid_mask, settings.tile_size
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
        ],
    }


def save_change_map(
    before_path: str | Path,
    after_path: str | Path,
    output_path: str | Path,
    config: AnalysisConfig | None = None,
    valid_mask_path: str | Path | None = None,
) -> Path:
    """Save a transparent PNG layer with changed valid pixels highlighted red."""
    settings = config or AnalysisConfig()
    if not isinstance(settings, AnalysisConfig):
        raise AnalysisError("config must be an AnalysisConfig instance.")

    destination = Path(output_path)
    if destination.suffix.lower() != ".png":
        raise AnalysisError("Change map output must use the .png extension.")

    protected_paths = [Path(before_path), Path(after_path)]
    if valid_mask_path is not None:
        protected_paths.append(Path(valid_mask_path))
    destination_resolved = destination.resolve()
    if any(destination_resolved == path.resolve() for path in protected_paths):
        raise AnalysisError("Change map output must not overwrite an input image or valid mask.")

    comparison = _compare(before_path, after_path, settings, valid_mask_path)
    height, width = comparison.changed_mask.shape
    overlay = np.zeros((height, width, 4), dtype=np.uint8)
    overlay[comparison.changed_mask] = (255, 48, 32, 220)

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

    return destination
