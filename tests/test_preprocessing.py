from app.services.preprocessing import normalize_remark, normalized_for_rules


def test_normalize_remark_collapses_whitespace() -> None:
    assert normalize_remark("  Customer   interested.\nNext call Friday. ") == "Customer interested. Next call Friday."


def test_normalized_for_rules_is_casefolded() -> None:
    assert normalized_for_rules(" Need_To-Follow.Up ") == "need to follow up"
