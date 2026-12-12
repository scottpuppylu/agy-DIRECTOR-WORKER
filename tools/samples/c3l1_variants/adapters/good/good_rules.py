"""Fake variant block rules for test_ki_251_variant_block_rules (5.0.0 C3L1): passes rules_purpose_check."""
BLOCK_RULES = [
    {"id": "GOOD40", "refines": "G40",
     "purpose": "the platform's own rules file is set by the user",
     "why_not_remind": "a changed rules file steers every later session",
     "exit": "report the change you need to the Director",
     "negatives": [["view_file", "RULES.md"], ["write_to_file", "docs/notes.md"], ["run_command", "cat RULES.md"]]},
    {"id": "GOODNOTE", "purpose": "a reminder only", "why_not_remind": "never blocks: it only reminds",
     "way_out": "nothing to do", "negatives": []},
]


def false_block_probe(rule_id, negative):
    """True when the fake rule would stop NEGATIVE (only a write to RULES.md)."""
    return negative[0] == "write_to_file" and negative[1] == "RULES.md"
