from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from shield.analysis import AnalysisConfig, AnalysisError, assess_images


def save_image(path, pixels: np.ndarray) -> None:
    Image.fromarray(pixels.astype(np.uint8)).save(path)


def test_identical_images_report_no_change(tmp_path):
    pixels = np.zeros((32, 32, 3), dtype=np.uint8)
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    save_image(before, pixels)
    save_image(after, pixels)
    result = assess_images(before, after)
    assert result["summary"]["screening_level"] == "no_change_detected"
    assert result["summary"]["changed_pixels"] == 0
    assert result["summary"]["change_percent"] == 0.0
    assert len(result["tiles"]) == 1


def test_changed_region_is_reported_in_tiles(tmp_path):
    before_pixels = np.zeros((32, 32, 3), dtype=np.uint8)
    after_pixels = before_pixels.copy()
    after_pixels[:, 16:, :] = 255
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    save_image(before, before_pixels)
    save_image(after, after_pixels)
    result = assess_images(before, after, AnalysisConfig(pixel_threshold=30, tile_size=16))
    assert result["summary"]["changed_pixels"] == 32 * 16
    assert result["summary"]["change_percent"] == 50.0
    assert result["summary"]["screening_level"] == "high_change"
    assert [tile["changed_fraction"] for tile in result["tiles"]] == [0.0, 1.0, 0.0, 1.0]


def test_dimension_mismatch_is_rejected(tmp_path):
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    save_image(before, np.zeros((16, 16, 3), dtype=np.uint8))
    save_image(after, np.zeros((16, 17, 3), dtype=np.uint8))
    with pytest.raises(AnalysisError, match="identical dimensions"):
        assess_images(before, after)


@pytest.mark.parametrize("kwargs", [
    {"pixel_threshold": 0},
    {"pixel_threshold": 256},
    {"pixel_threshold": 30.5},
    {"tile_size": 15},
    {"tile_size": 4097},
])
def test_invalid_configuration_is_rejected(kwargs):
    with pytest.raises(AnalysisError):
        AnalysisConfig(**kwargs)


def test_missing_and_invalid_files_are_rejected(tmp_path):
    with pytest.raises(AnalysisError, match="does not exist"):
        assess_images(tmp_path / "missing.png", tmp_path / "also-missing.png")
    invalid, valid = tmp_path / "invalid.png", tmp_path / "valid.png"
    invalid.write_text("not an image", encoding="utf-8")
    save_image(valid, np.zeros((16, 16, 3), dtype=np.uint8))
    with pytest.raises(AnalysisError, match="Could not safely read"):
        assess_images(invalid, valid)


def test_tile_count_limit_prevents_unbounded_output(tmp_path):
    pixels = np.zeros((2048, 2048, 3), dtype=np.uint8)
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    save_image(before, pixels)
    save_image(after, pixels)
    with pytest.raises(AnalysisError, match="10,000 tiles"):
        assess_images(before, after, AnalysisConfig(tile_size=16))
