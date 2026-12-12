"""Fake variant block rules for test_ki_251_variant_block_rules (5.0.0 C3L1): every kind of problem, and no
false_block_probe."""
BLOCK_RULES = [
    {"id": "BAD1", "purpose": " ", "why_not_remind": "x", "exit": "y", "negatives": [["run_command", "ls"]]},
    {"id": "BAD2", "purpose": "p", "why_not_remind": "w", "refines": "G999",
     "negatives": [["run_command", "ls"], ["run_command", "pwd"], ["run_command", "git status"]]},
    "not an object",
]
