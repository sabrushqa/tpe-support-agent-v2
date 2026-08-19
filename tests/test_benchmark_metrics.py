from benchmarks.metrics import binary_classification, latency_summary, multiclass_classification


def test_binary_metrics_count_false_accepts():
    rows = [
        {"expected": True, "predicted": True},
        {"expected": True, "predicted": False},
        {"expected": False, "predicted": True},
        {"expected": False, "predicted": False},
    ]
    result = binary_classification(rows, "expected", "predicted")
    assert result["tp"] == result["tn"] == result["fp"] == result["fn"] == 1
    assert result["accuracy"] == 0.5
    assert result["f1"] == 0.5


def test_multiclass_metrics_expose_confusion_matrix():
    rows = [
        {"expected": "hardware", "predicted": "hardware"},
        {"expected": "unknown", "predicted": "hardware"},
    ]
    result = multiclass_classification(rows, "expected", "predicted")
    assert result["accuracy"] == 0.5
    assert result["confusion"]["unknown -> hardware"] == 1


def test_latency_summary_reports_percentiles():
    result = latency_summary([10.0, 20.0, 30.0, 40.0])
    assert result["mean_ms"] == 25.0
    assert result["p50_ms"] == 25.0
    assert result["p95_ms"] > result["p50_ms"]
