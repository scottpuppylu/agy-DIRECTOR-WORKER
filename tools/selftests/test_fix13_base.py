"""6.0.0: what real conversations with the finished version showed."""


def test_fix13_a_reminder_does_not_say_the_call_runs(tmp):
    """KI-434: another check stopped a push and a deletion, and the reminder beside it said "not blocked: the call runs". A reminder knows
    only about its own check, so it says no more than that."""
    root = tmp / "fix13"
    f502_write(root, {"a.txt": "one\n"})
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", load_tool_240("hook_guard").__file__, "--mode", "remind"], cwd=root, input=json.dumps(
        {"tool_name": "Bash", "tool_input": {"command": "git stash"}, "cwd": str(root)}), capture_output=True, text=True, encoding="utf-8")
    said = json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"] if done.stdout.startswith("{") else done.stdout + done.stderr
    check("fix13 reminder: names its own check only", done.returncode == 0 and "this check does not stop the call" in said and "call runs" not in said, said)
