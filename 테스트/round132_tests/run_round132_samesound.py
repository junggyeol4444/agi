"""Run the round 132 same-sound carry-over test (re-split phrases keep what was learned) in an isolated temporary folder (no network).

Usage: python round132_tests/run_round132_samesound.py
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TEST = Path(__file__).resolve().parent / "test_same_sound.py"

def main():
    with tempfile.TemporaryDirectory(prefix="baby-round132-samesound-") as td:
        d = Path(td)
        for name in ("baby.py", "computer_world.py", "long_memory.py", "language_learning.py", "memory_vault.py", "method_learning.py", "concepts.py", "hypotheses.py", "screen_world.py", "web_source.py", "person_watch.py", "recall_practice.py", "learning_progress.py", "download_guard.py", "config.py"):
            shutil.copy(ROOT / name, d / name)
        shutil.copy(TEST, d / TEST.name)
        r = subprocess.run([sys.executable, "-B", TEST.name], cwd=d, text=True,
                           encoding="utf-8", errors="replace", stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=1200)
        print(r.stdout)
        print("exit", r.returncode)
        return r.returncode

if __name__ == "__main__":
    raise SystemExit(main())
