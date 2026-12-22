from __future__ import annotations

import json

import numpy as np
from PIL import Image

from shield.cli import main


def test_cli_writes_json_report(tmp_path, capsys):
    before, after, output = tmp_path / "before.png", tmp_path / "after.png", tmp_path / "report.json"
    pixels = np.zeros((16, 16, 3), dtype=np.uint8)
    Image.fromarray(pixels).save(before)
    Image.fromarray(pixels).save(after)
    exit_code = main([
        "assess", "--before", str(before), "--after", str(after), "--output", str(output)
    ])
    assert exit_code == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["summary"]["changed_pixels"] == 0
    assert json.loads(capsys.readouterr().out)["engine"] == "SHIELD"


def test_cli_rejects_output_overwriting_input(tmp_path, capsys):
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    pixels = np.zeros((16, 16, 3), dtype=np.uint8)
    Image.fromarray(pixels).save(before)
    Image.fromarray(pixels).save(after)
    exit_code = main([
        "assess", "--before", str(before), "--after", str(after), "--output", str(before)
    ])
    assert exit_code == 2
    assert "must not overwrite" in capsys.readouterr().err


def test_cli_creates_masked_report_and_change_map(tmp_path, capsys):
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    mask, output, change_map = (
        tmp_path / "mask.png",
        tmp_path / "report.json",
        tmp_path / "change.png",
    )
    base = np.zeros((16, 16, 3), dtype=np.uint8)
    changed = base.copy()
    changed[:, 8:, :] = 255
    valid = np.ones((16, 16), dtype=np.uint8) * 255
    valid[:, 12:] = 0
    Image.fromarray(base).save(before)
    Image.fromarray(changed).save(after)
    Image.fromarray(valid).save(mask)

    exit_code = main([
        "assess",
        "--before", str(before),
        "--after", str(after),
        "--valid-mask", str(mask),
        "--output", str(output),
        "--change-map", str(change_map),
    ])

    assert exit_code == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["summary"]["changed_pixels"] == 64
    assert report["summary"]["valid_pixels"] == 192
    with Image.open(change_map) as rendered:
        assert rendered.mode == "RGBA"
        assert rendered.getpixel((9, 3))[3] == 220
        assert rendered.getpixel((14, 3))[3] == 0
    assert json.loads(capsys.readouterr().out)["schema_version"] == "1.2"


def test_cli_rejects_same_path_for_report_and_change_map(tmp_path, capsys):
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    pixels = np.zeros((16, 16, 3), dtype=np.uint8)
    Image.fromarray(pixels).save(before)
    Image.fromarray(pixels).save(after)
    output = tmp_path / "same.png"

    exit_code = main([
        "assess",
        "--before", str(before),
        "--after", str(after),
        "--output", str(output),
        "--change-map", str(output),
    ])

    assert exit_code == 2
    assert "different output paths" in capsys.readouterr().err
