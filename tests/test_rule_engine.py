from app.services.rule_engine import RuleEngine


def test_blank_is_invalid_rule() -> None:
    result = RuleEngine().evaluate("   ")
    assert result.matched is True
    assert result.rule_code == "EMPTY_REMARK"


def test_placeholder_is_invalid_rule() -> None:
    result = RuleEngine().evaluate("Need to follow up")
    assert result.matched is True
    assert result.rule_code == "PLACEHOLDER_TEXT"


def test_symbols_are_invalid_rule() -> None:
    result = RuleEngine().evaluate("----")
    assert result.matched is True
    assert result.rule_code == "SYMBOLS_ONLY"


def test_meaningful_sentence_passes_rules() -> None:
    result = RuleEngine().evaluate("Customer reviewed the proposal and requested a revised quotation.")
    assert result.matched is False
