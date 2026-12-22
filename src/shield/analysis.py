"""Deterministic pre/post imagery change screening, not semantic damage detection."""

from __future__ import annotations

import math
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
    pixel_threshold: int = 30
    tile_size: int = 256

    def __post_init__(self) -> None:
        if type(self.pixel_threshold) is not int or not 1 <= self.pixel_threshold <= 255:
            raise AnalysisError("pixel_threshold must be an integer between 1 and 255.")
        if type(self.tile_size) is not int or not 16 <= self.tile_size <= 4096:
            raise AnalysisError("tile_size must be an integer between 16 and 4096.")


def _load_rgb(path: Path) -> np.ndarray:
    if not path.is_file():
        raise AnalysisError(f"Image file does not exist or is not a file: {path}")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as source:
                source.load()
                rgb = ImageOps.exif_transpose(source).convert("RGB")
                return np.asarray(rgb, dtype=np.uint8).copy()
    except (
        OSError,
        ValueError,
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise AnalysisError(f"Could not safely read image '{path}': {exc}") from exc


def _screening_level(changed_fraction: float) -> str:
    if changed_fraction < 0.01:
        return "no_change_detected"
    if changed_fraction < 0.05:
        return "low_change"
    if changed_fraction < 0.20:
        return "moderate_change"
    return "high_change"


def _tile_results(mask: np.ndarray, tile_size: int) -> list[dict[str, Any]]:
    height, width = mask.shape
    if math.ceil(width / tile_size) * math.ceil(height / tile_size) > 10_000:
        raise AnalysisError("The selected tile_size creates more than 10,000 tiles. Increase tile_size.")
    results: list[dict[str, Any]] = []
    for y in range(0, height, tile_size):
        for x in range(0, width, tile_size):
            tile = mask[y : y + tile_size, x : x + tile_size]
            total = int(tile.size)
            changed = int(np.count_nonzero(tile))
            fraction = changed / total
            results.append({
                "x": x,
                "y": y,
                "width": int(tile.shape[1]),
                "height": int(tile.shape[0]),
                "changed_pixels": changed,
                "total_pixels": total,
                "changed_fraction": round(fraction, 6),
                "change_percent": round(fraction * 100.0, 4),
                "screening_level": _screening_level(fraction),
            })
    return results


def assess_images(
    before_path: str | Path,
    after_path: str | Path,
    config: AnalysisConfig | None = None,
) -> dict[str, Any]:
    """Compare aligned images and return a JSON-ready, heuristic change report."""
    settings = config or AnalysisConfig()
    if not isinstance(settings, AnalysisConfig):
        raise AnalysisError("config must be an AnalysisConfig instance.")

    before_file = Path(before_path)
    after_file = Path(after_path)
    before = _load_rgb(before_file)
    after = _load_rgb(after_file)
    if before.shape != after.shape:
        raise AnalysisError(
            "Images must have identical dimensions after EXIF orientation; "
            f"received {before.shape[1]}x{before.shape[0]} and {after.shape[1]}x{after.shape[0]}."
        )

    height, width = before.shape[:2]
    total_pixels = int(height * width)
    difference = np.abs(before.astype(np.int16) - after.astype(np.int16)).mean(axis=2, dtype=np.float32)
    changed_mask = difference >= settings.pixel_threshold
    changed_pixels = int(np.count_nonzero(changed_mask))
    changed_fraction = changed_pixels / total_pixels

    return {
        "schema_version": "1.0",
        "engine": "SHIELD",
        "assessment_type": "pre_post_image_change_screening",
        "method": "mean_absolute_rgb_pixel_difference",
        "inputs": {
            "before_filename": before_file.name,
            "after_filename": after_file.name,
            "width": int(width),
            "height": int(height),
            "channels": 3,
        },
        "settings": {"pixel_threshold": settings.pixel_threshold, "tile_size": settings.tile_size},
        "summary": {
            "screening_level": _screening_level(changed_fraction),
            "changed_pixels": changed_pixels,
            "total_pixels": total_pixels,
            "changed_fraction": round(changed_fraction, 6),
            "change_percent": round(changed_fraction * 100.0, 4),
            "mean_pixel_difference_fraction": round(float(np.mean(difference, dtype=np.float64)) / 255.0, 6),
            "p95_pixel_difference_fraction": round(float(np.percentile(difference, 95)) / 255.0, 6),
        },
        "tiles": _tile_results(changed_mask, settings.tile_size),
        "interpretation": (
            "A changed pixel indicates an observed RGB difference between the supplied images. "
            "It is not proof of disaster damage."
        ),
        "limitations": [
            "Inputs must be accurately co-registered and depict the same area.",
            "Lighting, season, sensor, resolution, clouds, shadows, and compression can create false change signals.",
            "This baseline does not identify buildings, classify damage types, register images, or use a trained ML model.",
            "Screening levels are heuristic change bands, not calibrated damage probabilities or engineering assessments.",
        ],
    }
