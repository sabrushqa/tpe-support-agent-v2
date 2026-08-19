from __future__ import annotations

import json

from benchmarks.vision_compare import cases


def test_cases_reads_the_selected_manifest(tmp_path):
    manifest = tmp_path / "custom.jsonl"
    expected = {"id": "one", "path": "one.jpg", "is_physical_tpe": True}
    manifest.write_text(json.dumps(expected) + "\n", encoding="utf-8")

    assert cases(manifest) == [expected]
