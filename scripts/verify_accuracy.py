import sys
sys.path.insert(0, ".")

from app.services.preprocessing import normalize_remark
from app.services.heuristic_filter import HeuristicFilter
from app.services.rule_engine import RuleEngine
from app.config import get_settings
from app.services.semantic_scorer import SentenceTransformerScorer

settings = get_settings()
rule_engine = RuleEngine()
heuristic = HeuristicFilter()
scorer = SentenceTransformerScorer(settings)
scorer.ensure_loaded()

test_cases = [
    ("allocation data",                                                            "Invalid"),
    ("hung up",                                                                    "Invalid"),
    ("Philip hung up the call",                                                    "Invalid"),
    ("no it dept or person",                                                       "Invalid"),
    ("extension 339",                                                              "Invalid"),
    ("extension 253",                                                              "Invalid"),
    ("Need to follow up",                                                          "Invalid"),
    ("Jason to do a call back in an hour",                                         "Needs Improvement"),
    ("They emailed that they don't have any requirement right now",                 "Needs Improvement"),
    ("Customer confirmed budget and asked to schedule a demo next Tuesday",         "Valid"),
    ("Called Tim Austin, discussed ERP requirements. Customer will respond Friday", "Valid"),
    ("Talked to Robert, he said he is right person, asked us to send proposal",    "Valid"),
    ("Discussed pricing with client",                                              "Needs Improvement"),
    ("no it dept",                                                                 "Invalid"),
    ("not interested",                                                             "Invalid"),
    ("direcget for larry given by opr",                                            "Invalid"),
]

correct = 0
rows = []
for remark, expected in test_cases:
    norm = normalize_remark(remark)

    rule = rule_engine.evaluate(norm)
    if rule.matched:
        got = "Invalid"
        tier = "Rule"
    else:
        h = heuristic.evaluate(norm)
        if h.matched:
            got = "Invalid" if h.label == "invalid" else "Needs Improvement"
            tier = "Heuristic"
        else:
            label, conf, _ = scorer.classify(norm)
            if label.value == "VALID":
                got = "Valid"
            elif label.value == "NEEDS_IMPROVEMENT":
                got = "Needs Improvement"
            else:
                got = "Invalid"
            tier = "Semantic({:.2f})".format(conf)

    ok = got == expected
    if ok:
        correct += 1
    rows.append((remark, expected, got, "PASS" if ok else "FAIL", tier))

print("{:<55} {:<22} {:<22} {}".format("Remark", "Expected", "Got", "Status"))
print("-" * 108)
for remark, expected, got, status, tier in rows:
    print("{:<55} {:<22} {:<22} {} [{}]".format(remark[:54], expected, got, status, tier))

print("\nResult: {}/{} correct ({:.0f}%)".format(correct, len(test_cases), correct / len(test_cases) * 100))
