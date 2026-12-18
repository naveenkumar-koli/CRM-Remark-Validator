from app.services.rule_engine import RuleEngine


def test_blank_is_invalid_rule() -> None:
    result = RuleEngine().evaluate("   ")
    assert result.matched is True
    assert result.rule_code == "EMPTY_REMARK"


def test_placeholder_is_invalid_rule() -> None:
    result = RuleEngine().evaluate("dummy")
    assert result.matched is True
    assert result.rule_code == "PLACEHOLDER_TEXT"


def test_follow_up_passes_rule_engine_to_allow_needs_improvement() -> None:
    result = RuleEngine().evaluate("Need to follow up")
    assert result.matched is False


def test_symbols_are_invalid_rule() -> None:
    result = RuleEngine().evaluate("----")
    assert result.matched is True
    assert result.rule_code == "SYMBOLS_ONLY"


def test_meaningful_sentence_passes_rules() -> None:
    result = RuleEngine().evaluate("Customer reviewed the proposal and requested a revised quotation.")
    assert result.matched is False
