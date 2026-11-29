"""Apply round 117 to a locally held round-116 ZIP without changing the input.

Usage: python round117_apply.py path/to/baby_agi_dev_round116.zip
Python 3.10+; no network, no external AI. Tests use temporary memories.
The output is created only after the new integrated test and archive checks pass.
"""
from __future__ import annotations

import argparse
import copy
import errno
import os
import pathlib
import subprocess
import sys
import tempfile
import zipfile

OLD = '''            old = p.get("full_path", [])
            if not steps or len(old) != len(steps):
                continue'''
NEW = '''            old = p.get("full_path", [])
            candidate = steps
            if not old or not candidate:
                continue
            n = p.get("executed_steps")
            # Legacy records: infer only an unambiguous executed prefix.
            if n is None:
                if p.get("origin") in ("formed", "repaired"):
                    n = 1
                elif p.get("origin") == "continued":
                    possible = [i + 1 for i, step in enumerate(old)
                                if i > 0 and
                                step["action"] == e.get("executed_action")
                                and set(step["before"]) == set(e.get("before") or ())
                                and set(step["after"]) == set(p.get("expected") or ())]
                    if len(possible) != 1:
                        continue
                    n = possible[0]
            if type(n) is not int or not 1 <= n <= len(old) or len(candidate) < n:
                continue
            terminal = old[n - 1]
            if (e.get("before") is None or e.get("after") is None
                    or terminal["action"] != e.get("executed_action")
                    or set(terminal["before"]) != set(e["before"])
                    or set(terminal["after"]) != set(p.get("expected") or ())):
                continue
            # Validate the earlier executed steps against actual contiguous
            # observations. A stored imagined path alone is not experience.
            if i < n - 1 or type(e.get("tick")) is not int:
                continue
            verified = True
            for j, earlier in enumerate(old[:n - 1]):
                observed = history[i - n + 1 + j]
                ep = observed.get("experiential_plan") or {}
                if (observed.get("source") != "simulated_environment"
                        or observed.get("reference_media")
                        or observed.get("tick") != e["tick"] - n + 1 + j
                        or observed.get("executed_action") != earlier["action"]
                        or observed.get("before") is None
                        or observed.get("after") is None
                        or set(observed["before"]) != set(earlier["before"])
                        or set(observed["after"]) != set(earlier["after"])
                        or ep.get("outcome") != "pending"
                        or ep.get("full_path") != old
                        or ep.get("matched") is not True):
                    verified = False
                    break
            if not verified:
                continue
            matched = set(terminal["after"]) == set(e["after"])
            if p["outcome"] == "failed":
                if matched:
                    continue
            else:
                # A matched intermediate step is evidence only for its
                # observed prefix, never for an unexecuted continuation.
                if not matched or len(candidate) != n:
                    continue
                if (p["outcome"] == "completed") != (n == len(old)):
                    continue
            old, candidate = old[:n], candidate[:n]'''
ANCHOR = '                "full_path": full_path, "outcome": outcome,'
INSERT = ANCHOR + '\n' + '''                "executed_steps": (len(full_path) - len(planned_steps) + 1)
                    if planned_steps and not reference_media else None,'''

TEST = r'''from test_durable_process_crash import baby
from collections import deque
import copy
import pathlib
import random
import sys
import tempfile

with tempfile.TemporaryDirectory() as td:
    baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
    b = baby.Baby()
    b.world.objects = {}
    random.seed(42)
    b.world.rng.seed(73)
    phase = ["x"]

    def step(action, prev, years):
        return (phase[0], "effect-" + action), 0, None, None

    b.world.step = step
    assert not b.imagine_action_sequences(), "initial imagination without experience"
    b.live(32)
    checked = 0
    query = None
    for i in range(80):
        phase[0] = "y" if i % 3 == 0 else "x"
        b.live(1)
        e = b.episodes[-1]
        p = e.get("experiential_plan") or {}
        path = p.get("full_path", [])
        if p.get("outcome") != "failed" or len(path) < 2:
            continue
        if p.get("origin") not in ("formed", "repaired"):
            continue
        if "--patched" in sys.argv:
            assert p.get("executed_steps") == 1, "incorrect actual execution length"
        assert e.get("executed_action") == path[0]["action"]
        assert set(e["after"]) != set(path[0]["after"])
        query = path[:1]
        before = copy.copy(b)
        before.episodes = deque(list(b.episodes)[:-1], maxlen=b.episodes.maxlen)
        prior = before.plan_reliability(query)
        updated = b.plan_reliability(query)
        print("observed prefix failure", e["tick"], prior, updated, flush=True)
        if not updated < prior:
            print("PREFIX_REGRESSION_REPRODUCED", flush=True)
            raise AssertionError("actual failed prefix did not reduce reliability")
        checked += 1
        if checked >= 2:
            break
    assert checked, "no qualifying autonomous prefix failure observed"
    if "--patched" in sys.argv:
        # Evaluate actual pending steps from autonomous history, keeping
        # the learned sensory representation fixed on both sides.
        history = list(b.episodes)
        successes = 0
        for i, e in enumerate(history):
            p = e.get("experiential_plan") or {}
            path = p.get("full_path", [])
            n = p.get("executed_steps")
            if p.get("outcome") != "pending" or type(n) is not int or not 1 <= n < len(path):
                continue
            before = copy.copy(b)
            after = copy.copy(b)
            before.episodes = deque(history[:i], maxlen=b.episodes.maxlen)
            after.episodes = deque(history[:i+1], maxlen=b.episodes.maxlen)
            assert after.plan_reliability(path[:n]) > before.plan_reliability(path[:n])
            assert after.plan_reliability(path) == before.plan_reliability(path)
            successes += 1
        assert successes, "no observed successful intermediate prefix"
        print("observed successful prefixes", successes, flush=True)
        # Remove a real preceding observation from a copied history.
        # The terminal record alone must not provide multi-step evidence.
        chains = 0
        for i, e in enumerate(history):
            p = e.get("experiential_plan") or {}
            n = p.get("executed_steps")
            path = p.get("full_path", [])
            if p.get("outcome") not in ("completed", "failed", "pending"):
                continue
            if type(n) is not int or not 2 <= n <= len(path) or i < n - 1:
                continue
            prefix = path[:n]
            missing = history[:i - 1]
            before = copy.copy(b)
            after = copy.copy(b)
            before.episodes = deque(missing, maxlen=b.episodes.maxlen)
            after.episodes = deque(missing + [e], maxlen=b.episodes.maxlen)
            assert after.plan_reliability(prefix) == before.plan_reliability(prefix)
            chains += 1
        assert chains, "no continued plan with a retained earlier observation"
        print("multi-step records with missing evidence rejected", chains, flush=True)
    score = b.plan_reliability(query)
    autonomous_before_restore = b.lived
    b.live_one(injected=["unverified-input"])
    assert b.plan_reliability(query) == score, "injected input changed plan evidence"
    b.save()
    c = baby.Baby()
    assert c.load_recovering()
    assert c.plan_reliability(query) == score, "failed prefix evidence lost on restore"
    c.world.step = step
    restored_tick = c.lived
    c.live(4)
    assert c.lived == restored_tick + 4
    print("ROUND117_INTEGRATED_OK", "qualifying failures", checked,
          "autonomous steps before restore", autonomous_before_restore,
          "after restore", c.lived - restored_tick, flush=True)
'''

def patch_source(raw: bytes) -> bytes:
    text = raw.decode("utf-8")
    # Preserve the original newline convention.
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")
    start = text.index("    def plan_reliability(self, steps):")
    end = text.index("    def select_experiential_plan(self):", start)
    section = text[start:end]
    if section.count(OLD) != 1 or section.count("zip(old, steps)") != 2:
        raise ValueError("round 116 plan_reliability anchors do not match")
    section = section.replace(OLD, NEW, 1).replace("zip(old, steps)", "zip(old, candidate)")
    loop = "        for e in self.episodes:"
    if section.count(loop) != 1:
        raise ValueError("round 116 episode iteration anchor does not match")
    section = section.replace(loop,
        "        history = list(self.episodes)\n        for i, e in enumerate(history):", 1)
    outcome_filter = 'if p.get("outcome") not in ("completed", "failed"):'
    if section.count(outcome_filter) != 1:
        raise ValueError("round 116 outcome filter does not match")
    section = section.replace(outcome_filter,
        'if p.get("outcome") not in ("completed", "failed", "pending"):')
    if section.count('p["outcome"] == "completed"') != 3:
        raise ValueError("round 117 positive evidence anchors do not match")
    section = section.replace('local_hits += p["outcome"] == "completed"',
                              'local_hits += matched')
    section = section.replace('hits += weight * (p["outcome"] == "completed")',
                              'hits += weight * matched')
    section = section.replace("Learn from completed attempts only; missing evidence stays neutral.",
                              "Learn from observed terminal attempts; unexecuted suffixes are not evidence.")
    text = text[:start] + section + text[end:]
    if text.count(ANCHOR) != 1 or '"executed_steps":' in text:
        raise ValueError("round 116 live_one anchor does not match")
    text = text.replace(ANCHOR, INSERT, 1)
    compile(text, "baby.py", "exec")
    return text.replace("\n", nl).encode("utf-8")


def safe_parts(name: str):
    p = pathlib.PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or any(":" in x or "\\" in x for x in p.parts):
        raise ValueError("unsafe archive path: " + name)
    return p.parts


def is_memory(name: str) -> bool:
    leaf = pathlib.PurePosixPath(name).name.lower()
    return (leaf.startswith(("memory.json", "baby_memory", ".baby-memory-")) or leaf.endswith((".db", ".sqlite", ".sqlite3",
            ".db-wal", ".db-shm", ".sqlite-wal", ".sqlite-shm")))


def extract_for_test(source, folder, engine, replacement, test_name, log):
    with zipfile.ZipFile(source) as z:
        for info in z.infolist():
            parts = safe_parts(info.filename)
            if not parts or info.is_dir() or is_memory(info.filename):
                continue
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("symlink not allowed in test extraction")
            # Long archive member names remain in the final ZIP, but cannot
            # always be materialized on the test host.
            if any(len(os.fsencode(p)) > 255 for p in parts):
                log.append("Test extraction skipped overlong member: " + info.filename)
                continue
            target = folder.joinpath(*parts)
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(replacement if info.filename == engine and replacement is not None
                                   else z.read(info))
            except OSError as e:
                if e.errno == errno.ENAMETOOLONG or getattr(e, "winerror", None) == 206:
                    log.append("Test extraction skipped overlong path: " + info.filename)
                    continue
                raise
    test = folder.joinpath(*safe_parts(test_name))
    test.parent.mkdir(parents=True, exist_ok=True)
    test.write_text(TEST, encoding="utf-8")
    return folder.joinpath(*safe_parts(engine)).parent


def execute_test(source, engine, replacement, test_name, log, patched, timeout):
    with tempfile.TemporaryDirectory(prefix="baby117-") as td:
        root = extract_for_test(source, pathlib.Path(td), engine, replacement, test_name, log)
        cmd = [sys.executable, "tests/test_plan_prefix_failure_loop.py"]
        if patched:
            cmd.append("--patched")
        result = subprocess.run(cmd, cwd=root, text=True, encoding="utf-8", errors="replace",
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                timeout=timeout, env={**os.environ, "PYTHONUTF8": "1",
                                "PYTHONDONTWRITEBYTECODE": "1"})
        log.append(("PATCHED" if patched else "BASELINE") + " " + repr(cmd))
        log.append("exit=" + str(result.returncode))
        log.append(result.stdout)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=pathlib.Path)
    parser.add_argument("--output", type=pathlib.Path)
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    output = (args.output or source.with_name("baby_agi_dev_round117.zip")).resolve()
    if output == source or output.exists():
        raise FileExistsError("output must be a new file; input is never overwritten")
    if not output.parent.is_dir():
        raise FileNotFoundError(output.parent)
    log = []
    log_path = output.with_name(output.stem + "_TESTS.log")
    if log_path.exists():
        raise FileExistsError(log_path)
    temp_output = None
    try:
        with zipfile.ZipFile(source) as z:
            names = z.namelist()
            if len(names) != len(set(names)):
                raise ValueError("duplicate archive member names")
            for name in names:
                safe_parts(name)
            engines = [n for n in names if pathlib.PurePosixPath(n).name == "baby.py"
                       and "ROUND116_PROGRESS.md" in
                       {pathlib.PurePosixPath(x).name for x in names
                        if pathlib.PurePosixPath(x).parent == pathlib.PurePosixPath(n).parent}]
            if len(engines) != 1:
                raise ValueError("could not uniquely identify round-116 engine")
            engine = engines[0]
            raw = z.read(engine)
        prefix = str(pathlib.PurePosixPath(engine).parent)
        prefix = "" if prefix == "." else prefix + "/"
        test_name = prefix + "tests/test_plan_prefix_failure_loop.py"
        record_name = prefix + "ROUND117_PROGRESS.md"
        test_log_name = prefix + "ROUND117_TESTS.log"
        if any(n in names for n in (test_name, record_name, test_log_name)):
            raise ValueError("round-117 output entries already exist")
        replacement = patch_source(raw)
        baseline = execute_test(source, engine, None, test_name, log, False, args.timeout)
        if baseline.returncode == 0 or "PREFIX_REGRESSION_REPRODUCED" not in baseline.stdout:
            raise RuntimeError("baseline regression was not reproduced; inspect log")
        patched = execute_test(source, engine, replacement, test_name, log, True, args.timeout)
        if patched.returncode != 0 or "ROUND117_INTEGRATED_OK" not in patched.stdout:
            raise RuntimeError("patched integrated test failed; no release generated")
        report = (
            "# Round 117\n\n"
            "- plan_reliability(): attribute observed failure and success to executed prefixes only.\n"
            "- live_one(): record actual executed step count.\n"
            "- Prior failed prefixes may be recovered from unambiguous legacy evidence.\n"
            "- Multi-step evidence requires contiguous observed intermediate episodes.\n"
            "- Baseline regression reproduced; patched autonomous test passed.\n"
            "- Tests use a simulated environment, not physical sensors.\n"
            "- Other regression tests, real Windows EXE and model settings remain unverified.\n"
            "- No claim of human-like cognition or AGI completion.\n"
            "- Source archive preserved; all non-engine members copied unchanged.\n"
        )
        fd, tmp = tempfile.mkstemp(prefix="baby117-", suffix=".zip", dir=output.parent)
        os.close(fd)
        temp_output = pathlib.Path(tmp)
        with zipfile.ZipFile(source) as old, zipfile.ZipFile(temp_output, "w") as new:
            new.comment = old.comment
            for info in old.infolist():
                new.writestr(copy.copy(info), replacement if info.filename == engine else old.read(info))
            new.writestr(test_name, TEST, compress_type=zipfile.ZIP_DEFLATED)
            new.writestr(record_name, report, compress_type=zipfile.ZIP_DEFLATED)
            new.writestr(test_log_name, "\n".join(log), compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(temp_output) as new:
            bad = new.testzip()
            if bad is not None:
                raise ValueError("new archive CRC failure: " + bad)
            if len(new.infolist()) != len(names) + 3 or new.read(engine) != replacement:
                raise ValueError("new archive content mismatch")
        # Independent readers, no shared ZipInfo mutation; compare actual bytes.
        with zipfile.ZipFile(source) as old, zipfile.ZipFile(temp_output) as new:
            for name in names:
                if name != engine and old.read(name) != new.read(name):
                    raise ValueError("unexpected original member change: " + name)
        # Exclusive publish. Never overwrite an existing user file.
        with temp_output.open("rb") as src, output.open("xb") as dst:
            import shutil
            shutil.copyfileobj(src, dst)
        log.append("Verified ZIP: " + str(output))
        print("Created:", output)
    except Exception as e:
        log.append(type(e).__name__ + ": " + str(e))
        raise
    finally:
        if temp_output is not None:
            temp_output.unlink(missing_ok=True)
        with log_path.open("x", encoding="utf-8") as f:
            f.write("\n".join(log) + "\n")


if __name__ == "__main__":
    main()
