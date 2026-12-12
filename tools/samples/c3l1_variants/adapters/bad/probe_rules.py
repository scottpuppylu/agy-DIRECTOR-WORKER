"""Fake variant block rules for test_ki_251_variant_block_rules (5.0.0 C3L1): a negative its own probe stops, and a
probe that fails."""
BLOCK_RULES = [
    {"id": "STOP1", "purpose": "p", "why_not_remind": "w", "allowed": "a",
     "negatives": [["run_command", "ls"], ["write_to_file", "RULES.md"], ["run_command", "pwd"]]},
    {"id": "BOOM", "purpose": "p", "why_not_remind": "w", "exit": "e",
     "negatives": [["run_command", "ls"], ["run_command", "pwd"], ["run_command", "git status"]]},
]


def false_block_probe(rule_id, negative):
    """STOP1 stops a write to RULES.md; BOOM's probe fails."""
    if rule_id == "BOOM":
        raise KeyError(rule_id)
    return negative == ["write_to_file", "RULES.md"]
