from benchmarks.collect_vision_commons import CATEGORIES, slug


def test_collection_defines_positive_and_negative_categories():
    assert {expected for _, expected, _, _ in CATEGORIES} == {True, False}


def test_slug_is_safe_for_local_filename():
    assert slug("File:Ingenico iCT250.jpg") == "file-ingenico-ict250-jpg"
