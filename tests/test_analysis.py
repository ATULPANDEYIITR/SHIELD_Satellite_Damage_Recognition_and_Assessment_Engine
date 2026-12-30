from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from shield.analysis import (
    AnalysisConfig,
    AnalysisError,
    assess_images,
    save_change_map,
)


def save_image(path, pixels: np.ndarray, mode: str | None = None) -> None:
    Image.fromarray(pixels.astype(np.uint8), mode=mode).save(path)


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


def test_valid_mask_excludes_clouded_or_invalid_pixels(tmp_path):
    before_pixels = np.zeros((16, 16, 3), dtype=np.uint8)
    after_pixels = before_pixels.copy()
    after_pixels[:, 8:, :] = 255
    valid_mask = np.zeros((16, 16), dtype=np.uint8)
    valid_mask[:, :8] = 255
    before, after, mask_path = (
        tmp_path / "before.png",
        tmp_path / "after.png",
        tmp_path / "valid.png",
    )
    save_image(before, before_pixels)
    save_image(after, after_pixels)
    save_image(mask_path, valid_mask, mode="L")

    result = assess_images(before, after, valid_mask_path=mask_path)

    assert result["summary"]["changed_pixels"] == 0
    assert result["summary"]["valid_pixels"] == 128
    assert result["summary"]["excluded_pixels"] == 128
    assert result["summary"]["valid_coverage_percent"] == 50.0
    assert result["settings"]["valid_mask_used"] is True


def test_all_invalid_mask_is_rejected(tmp_path):
    pixels = np.zeros((16, 16, 3), dtype=np.uint8)
    before, after, mask_path = (
        tmp_path / "before.png",
        tmp_path / "after.png",
        tmp_path / "mask.png",
    )
    save_image(before, pixels)
    save_image(after, pixels)
    save_image(mask_path, np.zeros((16, 16), dtype=np.uint8), mode="L")

    with pytest.raises(AnalysisError, match="No valid pixels remain"):
        assess_images(before, after, valid_mask_path=mask_path)


def test_mask_dimension_mismatch_is_rejected(tmp_path):
    pixels = np.zeros((16, 16, 3), dtype=np.uint8)
    before, after, mask_path = (
        tmp_path / "before.png",
        tmp_path / "after.png",
        tmp_path / "mask.png",
    )
    save_image(before, pixels)
    save_image(after, pixels)
    save_image(mask_path, np.ones((15, 16), dtype=np.uint8) * 255, mode="L")

    with pytest.raises(AnalysisError, match="same dimensions"):
        assess_images(before, after, valid_mask_path=mask_path)


def test_empty_tile_is_marked_without_valid_pixels(tmp_path):
    pixels_before = np.zeros((32, 32, 3), dtype=np.uint8)
    pixels_after = pixels_before.copy()
    pixels_after[:] = 255
    mask = np.zeros((32, 32), dtype=np.uint8)
    mask[:16, :16] = 255
    before, after, mask_path = (
        tmp_path / "before.png",
        tmp_path / "after.png",
        tmp_path / "mask.png",
    )
    save_image(before, pixels_before)
    save_image(after, pixels_after)
    save_image(mask_path, mask, mode="L")

    result = assess_images(
        before,
        after,
        AnalysisConfig(tile_size=16),
        valid_mask_path=mask_path,
    )

    assert result["tiles"][0]["screening_level"] == "high_change"
    assert result["tiles"][1]["screening_level"] == "no_valid_pixels"
    assert result["tiles"][1]["changed_fraction"] is None
    assert result["tiles"][1]["channel_diagnostics"] == {
        channel: {
            "mean_absolute_difference": None,
            "p95_absolute_difference": None,
            "max_absolute_difference": None,
        }
        for channel in ("red", "green", "blue")
    }


def test_change_map_is_transparent_except_for_changed_pixels(tmp_path):
    before_pixels = np.zeros((16, 16, 3), dtype=np.uint8)
    after_pixels = before_pixels.copy()
    after_pixels[4:12, 4:12, :] = 255
    before, after, output = (
        tmp_path / "before.png",
        tmp_path / "after.png",
        tmp_path / "change.png",
    )
    save_image(before, before_pixels)
    save_image(after, after_pixels)

    save_change_map(before, after, output)

    with Image.open(output) as result:
        assert result.mode == "RGBA"
        assert result.getpixel((6, 6)) == (255, 48, 32, 220)
        assert result.getpixel((0, 0)) == (0, 0, 0, 0)


def test_change_map_cannot_overwrite_an_input(tmp_path):
    pixels = np.zeros((16, 16, 3), dtype=np.uint8)
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    save_image(before, pixels)
    save_image(after, pixels)

    with pytest.raises(AnalysisError, match="must not overwrite"):
        save_change_map(before, after, before)



def test_channel_diagnostics_are_computed_only_from_valid_pixels(tmp_path):
    before_pixels = np.zeros((8, 8, 3), dtype=np.uint8)
    after_pixels = before_pixels.copy()
    after_pixels[:, :4, 0] = 255
    after_pixels[:, 4:, 1] = 255
    valid_mask = np.zeros((8, 8), dtype=np.uint8)
    valid_mask[:, :4] = 255
    before, after, mask_path = (
        tmp_path / "before.png",
        tmp_path / "after.png",
        tmp_path / "valid.png",
    )
    save_image(before, before_pixels)
    save_image(after, after_pixels)
    save_image(mask_path, valid_mask, mode="L")

    result = assess_images(before, after, valid_mask_path=mask_path)
    channels = result["summary"]["channel_diagnostics"]

    assert result["schema_version"] == "1.4"
    assert channels["red"] == {
        "mean_absolute_difference": 255.0,
        "p95_absolute_difference": 255.0,
        "max_absolute_difference": 255,
    }
    assert channels["green"] == {
        "mean_absolute_difference": 0.0,
        "p95_absolute_difference": 0.0,
        "max_absolute_difference": 0,
    }
    assert channels["blue"] == channels["green"]



def test_tile_channel_diagnostics_localize_rgb_change(tmp_path):
    before_pixels = np.zeros((16, 32, 3), dtype=np.uint8)
    after_pixels = before_pixels.copy()
    after_pixels[:, :16, 0] = 200
    after_pixels[:, 16:, 1] = 100
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    save_image(before, before_pixels)
    save_image(after, after_pixels)

    result = assess_images(
        before,
        after,
        AnalysisConfig(pixel_threshold=30, tile_size=16),
    )
    left, right = result["tiles"]

    assert left["channel_diagnostics"]["red"]["mean_absolute_difference"] == 200.0
    assert left["channel_diagnostics"]["green"]["mean_absolute_difference"] == 0.0
    assert right["channel_diagnostics"]["red"]["mean_absolute_difference"] == 0.0
    assert right["channel_diagnostics"]["green"]["mean_absolute_difference"] == 100.0
