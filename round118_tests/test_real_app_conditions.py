"""Round 118: plan learning under the app's real conditions + cache equivalence.

The round 117 test used an empty object world (world.objects = {}), so no step
carried reference media. In the app, dictionary objects and synthetic audio are
present on every step. This test reproduces that condition and checks that:
  1. the per-step cache returns exactly the same forecasts / plan reliability
  2. executed plans are evaluated (no "unobserved" outcomes)
  3. an observed failed prefix lowers reliability, a matched pending prefix
     raises it only for the executed prefix
  4. injected input does not change plan evidence
  5. save/restore keeps the plan evidence
Run from a directory that contains baby.py and audio.py (see run_round118.py).
Uses a temporary memory file; never touches the user's memory.
"""
from collections import Counter, deque
import copy
import json
import pathlib
import random
import tempfile

import baby


def dumps(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, default=str)


with tempfile.TemporaryDirectory() as td:
    baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
    # Image download runs in a background thread (timing differs per run);
    # synthetic audio is synchronous and already makes every step reference media.
    baby.HAS_VISION = False
    baby.set_setting("world", "legacy")   # 118차 시험은 예전 빛·소리 세상 조건
    assert baby.HAS_AUDIO, "audio.py (numpy) is required to reproduce app conditions"
    b = baby.Baby()
    b.world.objects = {}
    for word in ["사과", "공", "컵", "개", "고양이", "물", "책", "신발"]:
        b.world.add_object(word, word, "ko")
    random.seed(42)
    b.world.rng.seed(73)

    # 1) Cache equivalence on a real mid-history state.
    b.live(40)
    b._frozen_choice = {}
    cached = b.experience_forecasts()
    cached_again = b.experience_forecasts()
    paths = b.imagine_action_sequences(depth=2, width=8)
    cached_rel = [b.plan_reliability(p["steps"]) for p in paths]
    b._frozen_choice = None
    plain = b.experience_forecasts()
    plain_paths = b.imagine_action_sequences(depth=2, width=8)
    plain_rel = [b.plan_reliability(p["steps"]) for p in plain_paths]
    assert dumps(cached) == dumps(plain) == dumps(cached_again), "cached forecast differs"
    assert dumps(paths) == dumps(plain_paths), "cached imagination differs"
    assert cached_rel == plain_rel, "cached plan reliability differs"
    print("cache equivalence ok: forecasts, imagined paths", len(paths), flush=True)

    # 2) Plans are evaluated even though every step carries reference media.
    b.live(80)
    history = list(b.episodes)
    media = sum(1 for e in history if e.get("reference_media"))
    outcomes = Counter((e.get("experiential_plan") or {}).get("outcome") for e in history)
    executed = sum(1 for e in history
                   if type((e.get("experiential_plan") or {}).get("executed_steps")) is int)
    print("reference media steps", media, "/", len(history), "outcomes", dict(outcomes),
          "executed_steps recorded", executed, flush=True)
    assert media == len(history), "app condition (reference media on every step) not reproduced"
    assert "unobserved" not in outcomes, "plans with reference media still left unobserved"
    assert outcomes["failed"] and executed, "no evaluated plan under app conditions"

    # 3a) An observed failed first step lowers reliability of that prefix.
    failures = 0
    for i, e in enumerate(history):
        p = e.get("experiential_plan") or {}
        path = p.get("full_path", [])
        if (p.get("outcome") != "failed" or p.get("origin") not in ("formed", "repaired")
                or not e.get("reference_media") or len(path) < 1):
            continue
        assert p.get("executed_steps") == 1
        before, after = copy.copy(b), copy.copy(b)
        before.episodes = deque(history[:i], maxlen=b.episodes.maxlen)
        after.episodes = deque(history[:i + 1], maxlen=b.episodes.maxlen)
        prior, updated = before.plan_reliability(path[:1]), after.plan_reliability(path[:1])
        assert updated < prior, ("failed prefix did not reduce reliability", e["tick"], prior, updated)
        failures += 1
    assert failures, "no qualifying failed plan with reference media"
    print("failed prefixes lowering reliability", failures, flush=True)

    # 3b) A matched pending step raises only the executed prefix.
    successes = 0
    for i, e in enumerate(history):
        p = e.get("experiential_plan") or {}
        path, n = p.get("full_path", []), p.get("executed_steps")
        if p.get("outcome") != "pending" or type(n) is not int or not 1 <= n < len(path):
            continue
        before, after = copy.copy(b), copy.copy(b)
        before.episodes = deque(history[:i], maxlen=b.episodes.maxlen)
        after.episodes = deque(history[:i + 1], maxlen=b.episodes.maxlen)
        assert after.plan_reliability(path[:n]) > before.plan_reliability(path[:n])
        assert after.plan_reliability(path) == before.plan_reliability(path)
        successes += 1
    assert successes, "no matched pending prefix under app conditions"
    print("matched pending prefixes", successes, flush=True)

    # 4) Injected input is not plan evidence.
    query = next((e.get("experiential_plan") or {})["full_path"][:1] for e in reversed(history)
                 if (e.get("experiential_plan") or {}).get("outcome") == "failed")
    score = b.plan_reliability(query)
    b.live_one(injected=["unverified-input"])
    assert b.plan_reliability(query) == score, "injected input changed plan evidence"

    # 5) Save / restore keeps the evidence and keeps living.
    b.save()
    c = baby.Baby()
    assert c.load_recovering()
    assert c.plan_reliability(query) == score, "plan evidence lost on restore"
    tick = c.lived
    c.live(3)
    assert c.lived == tick + 3
    print("ROUND118_REAL_APP_CONDITIONS_OK", flush=True)
