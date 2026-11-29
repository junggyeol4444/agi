"""Run the round 118 test against an engine file in an isolated temporary folder.

Usage: python round118_tests/run_round118.py [path/to/baby.py]
Default engine: baby.py in the repository root. Only baby.py and audio.py are
copied; no user memory, no dictionary cache, no network needed.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TEST = Path(__file__).resolve().parent / "test_real_app_conditions.py"

def main():
    engine = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "baby.py"
    with tempfile.TemporaryDirectory(prefix="baby-round118-") as td:
        d = Path(td)
        shutil.copy(engine, d / "baby.py")
        shutil.copy(ROOT / "audio.py", d / "audio.py")
        shutil.copy(ROOT / "long_memory.py", d / "long_memory.py")   # round 120: lifelong memory
        shutil.copy(TEST, d / TEST.name)
        r = subprocess.run([sys.executable, "-B", TEST.name], cwd=d, text=True,
                           encoding="utf-8", errors="replace", stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=900)
        print(r.stdout)
        print("exit", r.returncode)
        return r.returncode

if __name__ == "__main__":
    raise SystemExit(main())
