#!/usr/bin/env python3
"""lib/resolve_up.py's own decision, with Resolve absent: the update-check line.

    python3 tests/test_resolve_up.py

Which plug-ins hang Resolve's scanner is arc's, tested there
(arc/tests/test_plugin_doctor.py).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import resolve_up as U  # noqa: E402

PASSED = FAILED = 0


def check(name, got, want):
    global PASSED, FAILED
    if got == want:
        PASSED += 1
        print(f"  ok   {name}")
    else:
        FAILED += 1
        print(f"  FAIL {name}\n       got  {got!r}\n       want {want!r}")


config = "Local.Audio.VSTDirs.Count = 2\nUpdate.AutoCheck.Enabled = 1\nUpdate.AutoCheck.OptInNewBetaPrograms = 0\n"
check("the update check goes off, nothing else moves",
      U.with_pref(config, "Update.AutoCheck.Enabled", "0"),
      "Local.Audio.VSTDirs.Count = 2\nUpdate.AutoCheck.Enabled = 0\nUpdate.AutoCheck.OptInNewBetaPrograms = 0\n")
check("an absent key is added", U.with_pref("A = 1\n", "Update.AutoCheck.Enabled", "0"),
      "A = 1\nUpdate.AutoCheck.Enabled = 0\n")
check("control: a line already right is left as it is",
      U.with_pref("Update.AutoCheck.Enabled = 0\n", "Update.AutoCheck.Enabled", "0"),
      "Update.AutoCheck.Enabled = 0\n")

print(f"\n{PASSED} passed, {FAILED} failed")
sys.exit(1 if FAILED else 0)
