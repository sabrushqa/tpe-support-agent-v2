from benchmarks.media import _edit_distance, _tokens


def test_word_error_distance_counts_substitution_insertion_and_deletion():
    assert _edit_distance(_tokens("code quatre vingt dix sept"), _tokens("code 97")) == 4
    assert _edit_distance(_tokens("tpe wifi"), _tokens("tpe en wifi")) == 1
    assert _edit_distance(_tokens("paiement qr refusé"), _tokens("paiement qr")) == 1


def test_tokens_are_case_insensitive_and_unicode_aware():
    assert _tokens("TPE Déconnecté") == ["tpe", "déconnecté"]
