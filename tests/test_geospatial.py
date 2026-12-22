from __future__ import annotations

import numpy as np
import pytest

from shield.analysis import (
    AnalysisConfig,
    AnalysisError,
    assess_images,
    save_change_map,
)

rasterio = pytest.importorskip("rasterio")
from_origin = rasterio.transform.from_origin


CRS = "EPSG:32644"
TRANSFORM = from_origin(500000, 2000000, 10, 10)


def write_rgb_geotiff(path, data, crs=CRS, transform=TRANSFORM):
    profile = {
        "driver": "GTiff",
        "height": int(data.shape[1]),
        "width": int(data.shape[2]),
        "count": int(data.shape[0]),
        "dtype": data.dtype,
        "crs": crs,
        "transform": transform,
    }
    with rasterio.open(path, "w", **profile) as dataset:
        dataset.write(data)


def write_mask_geotiff(path, data, crs=CRS, transform=TRANSFORM):
    profile = {
        "driver": "GTiff",
        "height": int(data.shape[0]),
        "width": int(data.shape[1]),
        "count": 1,
        "dtype": data.dtype,
        "crs": crs,
        "transform": transform,
    }
    with rasterio.open(path, "w", **profile) as dataset:
        dataset.write(data, 1)


def sample_pair(tmp_path):
    before = np.full((3, 32, 32), 1000, dtype=np.uint16)
    after = before.copy()
    after[:, 8:24, 8:24] = 8000
    before_path, after_path = tmp_path / "before.tif", tmp_path / "after.tif"
    write_rgb_geotiff(before_path, before)
    write_rgb_geotiff(after_path, after)
    return before_path, after_path


def test_geotiff_report_preserves_verified_geospatial_context(tmp_path):
    before, after = sample_pair(tmp_path)
    result = assess_images(
        before,
        after,
        AnalysisConfig(pixel_threshold=30, input_max_value=10000),
    )

    assert result["summary"]["changed_pixels"] == 16 * 16
    assert result["geospatial"]["georeferenced"] is True
    assert result["geospatial"]["crs"] == CRS
    assert result["geospatial"]["alignment_verified"] is True
    assert result["settings"]["input_max_value"] == 10000


def test_geotiff_mismatched_transform_is_rejected(tmp_path):
    before, after = sample_pair(tmp_path)
    with rasterio.open(after, "r+") as dataset:
        dataset.transform = from_origin(500010, 2000000, 10, 10)

    with pytest.raises(AnalysisError, match="same CRS and pixel transform"):
        assess_images(before, after)


def test_geotiff_mismatched_crs_is_rejected(tmp_path):
    before, after = sample_pair(tmp_path)
    replacement = np.full((3, 32, 32), 1000, dtype=np.uint16)
    write_rgb_geotiff(after, replacement, crs="EPSG:4326")

    with pytest.raises(AnalysisError, match="same CRS and pixel transform"):
        assess_images(before, after)


def test_geotiff_change_map_is_georeferenced_and_uses_documented_values(tmp_path):
    before, after = sample_pair(tmp_path)
    mask_path = tmp_path / "valid-mask.tif"
    mask = np.full((32, 32), 255, dtype=np.uint8)
    mask[8:24, 16:24] = 0
    write_mask_geotiff(mask_path, mask)
    output = tmp_path / "change-mask.tif"

    save_change_map(
        before,
        after,
        output,
        AnalysisConfig(pixel_threshold=30, input_max_value=10000),
        valid_mask_path=mask_path,
    )

    with rasterio.open(output) as dataset:
        values = dataset.read(1)
        assert dataset.count == 1
        assert dataset.dtypes == ("uint8",)
        assert dataset.crs.to_string() == CRS
        assert dataset.transform == TRANSFORM
        assert dataset.nodata == 255
        assert values[10, 10] == 1
        assert values[10, 20] == 255
        assert values[0, 0] == 0


def test_geotiff_valid_mask_must_share_the_image_grid(tmp_path):
    before, after = sample_pair(tmp_path)
    mask_path = tmp_path / "misaligned-mask.tif"
    write_mask_geotiff(
        mask_path,
        np.full((32, 32), 255, dtype=np.uint8),
        transform=from_origin(500020, 2000000, 10, 10),
    )

    with pytest.raises(AnalysisError, match="valid mask must use the same CRS and pixel transform"):
        assess_images(before, after, valid_mask_path=mask_path)


def test_geotiff_can_select_non_default_rgb_bands(tmp_path):
    before = np.full((4, 32, 32), 1000, dtype=np.uint16)
    after = before.copy()
    after[3, 12:20, 12:20] = 9000
    before_path, after_path = tmp_path / "multiband-before.tif", tmp_path / "multiband-after.tif"
    write_rgb_geotiff(before_path, before)
    write_rgb_geotiff(after_path, after)

    result = assess_images(
        before_path,
        after_path,
        AnalysisConfig(pixel_threshold=30, input_max_value=10000, rgb_bands=(4, 3, 2)),
    )

    assert result["summary"]["changed_pixels"] == 8 * 8
