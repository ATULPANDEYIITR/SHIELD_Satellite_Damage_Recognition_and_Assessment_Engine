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
