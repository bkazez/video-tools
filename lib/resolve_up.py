"""Getting DaVinci Resolve to where a script can drive it, without a person.

Plug-ins are arc's business: `arc plugin doctor --fix` runs before every
launch, switching off in Resolve every plug-in that hangs or crashes Resolve's
own scanner, and `arc plugin doctor --rescue` frees a scanner found stuck.

What is left is Resolve's own: a modal leaves the API half alive. Under
"Software Update" the scripting server answers, but GetCurrentPage() is None,
LoadProject() fails and SaveProject() returns None. Update.AutoCheck is turned
off before every launch (only while Resolve is closed: it rewrites config.dat
on quit), and a Resolve found blocked anyway is saved, quit through the API and
started again once. A Resolve that will not quit is holding a question for a
person (unsaved changes), and that is said rather than forced.
"""
import os
import re
import subprocess
import sys
import time

APP = "DaVinci Resolve"
PREFS = os.path.expanduser("~/Library/Preferences/Blackmagic Design/DaVinci Resolve")
MODULES = "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules"
MODAL_GRACE_S = 20
QUIT_WAIT_S = 60
RESCUE_WAIT_S = 600


def say(message):
    print(f"resolve-up: {message}", file=sys.stderr, flush=True)


def with_pref(text, key, value):
    """config.dat with `key = value`, added if it is not there."""
    line = f"{key} = {value}"
    pattern = re.compile(rf"^{re.escape(key)} = .*$", re.M)
    if pattern.search(text):
        return pattern.sub(line, text)
    return text + ("" if text.endswith("\n") or not text else "\n") + line + "\n"


def running(name="Resolve"):
    return subprocess.run(["pgrep", "-x", name], capture_output=True).returncode == 0


def arc_doctor(*argv):
    """0 healthy, 1 plug-ins found that freeze a host; anything else is arc failing."""
    done = subprocess.run(["arc", "plugin", "doctor", *argv], capture_output=True, text=True)
    if done.returncode not in (0, 1):
        say(f"arc plugin doctor {' '.join(argv)} failed: {done.stderr.strip()[-400:]}")
    return done


def prepare():
    """What has to be on disk before Resolve starts, since it rewrites it on quit."""
    config = os.path.join(PREFS, "config.dat")
    if os.path.exists(config):
        with open(config) as f:
            text = f.read()
        new = with_pref(text, "Update.AutoCheck.Enabled", "0")
        if new != text:
            with open(config, "w") as f:
                f.write(new)
            say("turned off Resolve's update check, whose modal stops scripting")
    say("arc plugin doctor --fix (cached per plug-in; slow only the first time)")
    arc_doctor("--fix")


def scriptapp():
    if MODULES not in sys.path:
        sys.path.append(MODULES)
    os.environ.setdefault("RESOLVE_SCRIPT_LIB",
                          f"/Applications/{APP}/{APP}.app/Contents/Libraries/Fusion/fusionscript.so")
    import DaVinciResolveScript as dvr
    return dvr.scriptapp("Resolve")


def free(resolve):
    """Whether the GUI will act: under a modal the page reads None."""
    try:
        return resolve.GetCurrentPage() is not None
    except Exception:
        return False


def launch():
    prepare()
    subprocess.run(["open", "-a", APP], check=True)


def restart(resolve):
    project = resolve.GetProjectManager().GetCurrentProject()
    name = project.GetName() if project else None
    resolve.GetProjectManager().SaveProject()
    resolve.Quit()
    deadline = time.time() + QUIT_WAIT_S
    while running() and time.time() < deadline:
        time.sleep(1)
    if running():
        raise SystemExit(f"resolve-up: Resolve is blocked by a dialog and will not quit "
                         f"(unsaved changes in {name!r}?); answer it in Resolve")
    say(f"Resolve was blocked by a dialog; saved {name!r}, quit and started it again")
    launch()


def ready(timeout=600):
    """A Resolve whose GUI will act on a script, starting or freeing it as needed."""
    if not running():
        say("starting Resolve")
        launch()
    deadline = time.time() + timeout
    blocked_since, restarted = None, False
    while time.time() < deadline:
        if running("VstScanner"):
            done = arc_doctor("--rescue", "--wait", str(RESCUE_WAIT_S))
            if "module" in done.stdout:
                say("arc freed Resolve's plug-in scanner: " + done.stdout.strip()[-400:])
            continue
        resolve = scriptapp() if running() else None
        if resolve:
            if free(resolve):
                return resolve
            blocked_since = blocked_since or time.time()
            if time.time() - blocked_since > MODAL_GRACE_S:
                if restarted:
                    break
                restart(resolve)
                restarted, blocked_since = True, None
        time.sleep(2)
    raise SystemExit(f"resolve-up: Resolve did not become scriptable within {timeout} s"
                     + (" (still blocked after a restart)" if restarted else ""))
