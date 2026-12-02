from test_durable_process_crash import baby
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
