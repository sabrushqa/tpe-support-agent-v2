from benchmarks.vision_compare import cases


def test_public_vision_manifest_is_nonempty_and_has_both_classes():
    rows = cases()
    assert rows
    assert {row["is_physical_tpe"] for row in rows} == {True, False}
    assert all((__import__("pathlib").Path(__file__).parents[1] / "benchmarks" / "data" / row["path"]).is_file() for row in rows)
