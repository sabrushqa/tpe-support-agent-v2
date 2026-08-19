from benchmarks.audio_compare import _chars, cases


def test_audio_manifest_contains_french_darija_codes_and_conditions():
    rows = cases()
    assert {row["language"] for row in rows} == {"fr", "ar"}
    assert any(row["codes"] for row in rows)


def test_cer_characters_ignore_spaces():
    assert _chars("كود 97") == ["ك", "و", "د", "9", "7"]
