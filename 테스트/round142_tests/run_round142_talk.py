"""Run the round 142 talk measure test (주고받기 셈 — 재설계안 3-4, 다시 짜기 ⑧) in an isolated temporary folder.
No network: dict_loader is not copied (built-in pages).

Usage: python round142_tests/run_round142_talk.py
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
TEST = HERE / "test_talk_measure.py"

def main():
    with tempfile.TemporaryDirectory(prefix="baby-round142-talk-") as td:
        d = Path(td)
        for name in ("baby.py", "computer_world.py", "parent.py", "long_memory.py", "language_learning.py", "memory_vault.py",
                     "concepts.py", "hypotheses.py", "screen_world.py", "web_source.py", "person_watch.py",
                     "recall_practice.py", "learning_progress.py", "download_guard.py", "config.py"):
            shutil.copy(ROOT / name, d / name)
        for name in ("talk_measure.py", "measure_turns.py", TEST.name):
            shutil.copy(HERE / name, d / name)
        r = subprocess.run([sys.executable, "-B", TEST.name], cwd=d, text=True,
                           encoding="utf-8", errors="replace", stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=1200)
        print(r.stdout)
        print("exit", r.returncode)
        return r.returncode

if __name__ == "__main__":
    raise SystemExit(main())
