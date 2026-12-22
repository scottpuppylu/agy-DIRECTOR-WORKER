"""Wait for work that runs in the background, and say why the wait ended (6.0.0, KI-361).

  python -I -X utf8 tools/wait_for.py --max SECONDS [--mark FILE] [--pid N] [--log FILE [--idle SECONDS]] [--every S]

A wait that only looks for "done" waits for ever when the work died. This one ends at the first of
  WAIT DONE      --mark FILE is there and newer than the start of the wait (or --mark-any-age)                 exit 0
  WAIT ENDED     process N is gone; with --mark, the mark is not there: the work stopped before its end        exit 0 / 3
  WAIT IDLE      --log FILE did not change for --idle seconds (default 600): it hangs, or writes nothing       exit 4
  WAIT TIMEOUT   --max seconds are over                                                                        exit 5
and prints the last line of the log. Run it with run_in_background: its end is the notice. It reads only, stops nothing
and starts nothing. Standard library only.
"""
import argparse
import importlib.util
import os
import pathlib
import sys
import time


def alive(pid):
    """Is the process there? (_runtime.process_created)"""
    spec = importlib.util.spec_from_file_location("dw_wait_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.process_created(pid) is not None


def last_line(path, size=4096):
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            fh.seek(max(0, fh.tell() - size))
            lines = [line for line in fh.read().decode("utf-8", "replace").splitlines() if line.strip()]
        return lines[-1].strip()[:200] if lines else "(empty)"
    except OSError:
        return "(not there)"


def wait(limit, mark=None, pid=None, log=None, idle=600.0, every=2.0, any_age=False, living=alive):
    """(exit code, text) of the first thing that ends the wait."""
    begun, t0 = time.time(), time.monotonic()
    moved, seen = t0, None

    def marked():
        try:
            return mark is not None and (any_age or pathlib.Path(mark).stat().st_mtime >= begun - 2) and pathlib.Path(mark).exists()
        except OSError:
            return False
    while True:
        spent = f"after {time.monotonic() - t0:.0f} s"
        if marked():
            return 0, f"WAIT DONE {mark} {spent}"
        if pid is not None and not living(pid):
            time.sleep(min(every, 1.0))  # the mark is often the last thing it writes
            if marked():
                return 0, f"WAIT DONE {mark} {spent}"
            return (0, f"WAIT ENDED process {pid} is gone {spent}") if mark is None else \
                (3, f"WAIT ENDED process {pid} is gone {spent}, and {mark} is not there: it stopped before its end")
        if log is not None:
            try:
                state = (os.stat(log).st_size, os.stat(log).st_mtime)
            except OSError:
                state = None
            if state != seen:
                seen, moved = state, time.monotonic()
            elif time.monotonic() - moved >= idle:
                return 4, f"WAIT IDLE {log} did not change for {idle:.0f} s: see whether the work still lives"
        if time.monotonic() - t0 >= limit:
            return 5, f"WAIT TIMEOUT {limit:.0f} s are over and nothing ended the wait: look at the work itself"
        time.sleep(every)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max", type=float, required=True, help="longest wait in seconds")
    ap.add_argument("--mark", help="the file the work writes at its end")
    ap.add_argument("--mark-any-age", action="store_true", help="a mark from before the wait counts too")
    ap.add_argument("--pid", type=int, help="the process of the work")
    ap.add_argument("--log", help="the file the work writes while it runs")
    ap.add_argument("--idle", type=float, default=600.0, help="seconds without a change of --log (default 600)")
    ap.add_argument("--every", type=float, default=2.0, help="seconds between two looks (default 2)")
    a = ap.parse_args()
    if not (a.mark or a.pid or a.log):
        ap.error("name what to wait for: --mark, --pid or --log")
    code, text = wait(a.max, a.mark, a.pid, a.log, a.idle, max(0.05, a.every), a.mark_any_age)
    print(text + (f"; last line of the log: {last_line(a.log)}" if a.log else ""))
    return code


if __name__ == "__main__":
    sys.exit(main())
