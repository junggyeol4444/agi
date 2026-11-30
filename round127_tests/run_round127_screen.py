"""Run the real-screen test (fake PC) in an isolated temporary folder.

Usage: python round127_tests/run_round127_screen.py
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TEST = Path(__file__).resolve().parent / "test_screen.py"

def main():
    with tempfile.TemporaryDirectory(prefix="baby-round127v-") as td:
        d = Path(td)
        for name in ("baby.py", "computer_world.py", "long_memory.py", "language_learning.py", "memory_vault.py", "method_learning.py", "concepts.py", "hypotheses.py", "screen_world.py", "download_guard.py", "person_watch.py", "recall_practice.py", "learning_progress.py", "web_source.py"):
            shutil.copy(ROOT / name, d / name)
        shutil.copy(TEST, d / TEST.name)
        r = subprocess.run([sys.executable, "-B", TEST.name], cwd=d, text=True,
                           encoding="utf-8", errors="replace", stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=900)
        print(r.stdout)
        print("exit", r.returncode)
        return r.returncode

if __name__ == "__main__":
    raise SystemExit(main())
