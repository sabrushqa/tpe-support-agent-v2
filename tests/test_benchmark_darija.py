from benchmarks.darija import evaluate_output

CASE = {"required": ["97", "TPE"], "forbidden": ["Wi-Fi"]}


def test_darija_objective_checks():
    result = evaluate_output(CASE, "darija", "الـ TPE عطى الكود 97")
    assert result["required_terms_preserved"] is True
    assert result["script_ok"] is True
    assert result["forbidden_markers_found"] == []


def test_franco_rejects_arabic_and_detects_missing_or_invented_terms():
    result = evaluate_output(CASE, "franco", "التيبي fih Wi-Fi")
    assert result["required_terms_preserved"] is False
    assert result["script_ok"] is False
    assert result["forbidden_markers_found"] == ["Wi-Fi"]
