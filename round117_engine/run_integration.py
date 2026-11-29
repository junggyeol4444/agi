"""Run the actual round-116 and patched round-117 engine in isolated Python processes.

No user memory is copied; the test drives a simulated world.
The compatibility module supplies only the engine reference expected by the test.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "round117_engine" / "baby.py"
DIFF = ROOT / "round117_engine.diff"
TEST = ROOT / "round117_tests" / "test_plan_prefix_failure_loop.py"

def reverse_patch(code):
    import re
    hunks = re.split(r"^@@ [^\n]* @@[^\n]*\n", DIFF.read_text(encoding="utf-8"), flags=re.M)[1:]
    if len(hunks) != 2:
        raise ValueError("unexpected patch hunk count")
    for hunk in reversed(hunks):
        rows = [row for row in hunk.splitlines() if row.startswith((" ", "+", "-"))]
        old = "\n".join(row[1:] for row in rows if not row.startswith("+"))
        new = "\n".join(row[1:] for row in rows if not row.startswith("-"))
        if code.count(new) != 1:
            raise ValueError("non-unique modified code")
        code = code.replace(new, old, 1)
    return code

BOOTSTRAP = r"""
import importlib.util
import pathlib
import runpy
import sys
import types
path = pathlib.Path(sys.argv[1])
test_path = sys.argv[2]
args = sys.argv[3:]
spec = importlib.util.spec_from_file_location("baby", path)
baby = importlib.util.module_from_spec(spec)
sys.modules["baby"] = baby
spec.loader.exec_module(baby)
fixture = types.ModuleType("test_durable_process_crash")
fixture.baby = baby
sys.modules[fixture.__name__] = fixture
sys.argv = [test_path] + args
runpy.run_path(test_path, run_name="__main__")
"""

def run(code, patched):
    with tempfile.TemporaryDirectory(prefix="baby-round117-") as td:
        directory = Path(td)
        engine = directory / "baby.py"
        engine.write_text(code, encoding="utf-8")
        test = directory / TEST.name
        test.write_bytes(TEST.read_bytes())
        compile(code, str(engine), "exec")
        command = [sys.executable, "-I", "-B", "-c", BOOTSTRAP, str(engine), str(test)]
        if patched:
            command.append("--patched")
        result = subprocess.run(command, cwd=directory, text=True, encoding="utf-8",
                                errors="replace", stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=240)
        print("PATCHED" if patched else "BASELINE", "exit", result.returncode, flush=True)
        print(result.stdout, flush=True)
        return result

if __name__ == "__main__":
    patched = ENGINE.read_text(encoding="utf-8")
    baseline = reverse_patch(patched)
    # The archive application script must produce the same engine tested here.
    import runpy
    applier = runpy.run_path(str(ROOT / "round117_apply.py"))
    rebuilt = applier["patch_source"](baseline.encode("utf-8")).decode("utf-8")
    if rebuilt != patched:
        raise ValueError("archive applier and tested engine differ")
    print("ROUND117_APPLIER_MATCHES_ENGINE", flush=True)
    original = run(baseline, False)
    if original.returncode == 0 or "PREFIX_REGRESSION_REPRODUCED" not in original.stdout:
        raise SystemExit("baseline regression not demonstrated")
    result = run(patched, True)
    if result.returncode != 0 or "ROUND117_INTEGRATED_OK" not in result.stdout:
        raise SystemExit("patched integration failed")
    print("ROUND117_ENGINE_INTEGRATION_VERIFIED", flush=True)
