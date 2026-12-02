"""Round 120: lifelong memory — nothing is forgotten, recall stays fast.

  1. same history → same predictions as the round 117 engine (which rescanned
     every episode each step): forecasts, reliability, discriminators, mix,
     plan reliability (float rounding only; mood state uses 0.01 buckets)
  2. every experience stays in the ledger, past the recent window
  3. recall by word / screen title / time finds old experiences
  4. a failed executed prefix lowers its plan reliability, a matched pending
     prefix raises only that prefix (checked at the moment each is learned)
  5. save → restart → rebuilt statistics give the same forecasts, and the
     language learning and the meaning of a read word stay the same
  6. unsaved tail after a crash is rolled back to the saved file
  7. a new learner never deletes an old ledger (it is kept aside)
  8. an old memory file (episodes in JSON, no ledger) is moved into the ledger
Run via run_round120.py (isolated folder, temporary memory, no network).
"""
from collections import deque
import copy
import json
import os
import pathlib
import random
import tempfile

import baby
import baby_old          # round 117 engine (batch rescans), for comparison
import long_memory


def dumps(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, default=str)


def close(a, b, path=""):
    if isinstance(a, dict):
        assert set(a) == set(b), (path, set(a) ^ set(b))
        return max([close(a[k], b[k], f"{path}/{k}") for k in a] or [0.0])
    if isinstance(a, list):
        assert len(a) == len(b), (path, len(a), len(b))
        return max([close(x, y, f"{path}[{i}]") for i, (x, y) in enumerate(zip(a, b))] or [0.0])
    if isinstance(a, float) or isinstance(b, float):
        return abs(a - b) / max(1e-12, abs(a), abs(b))
    assert a == b, (path, a, b)
    return 0.0


with tempfile.TemporaryDirectory() as td:
    td = pathlib.Path(td)

    # 1) equivalence with the round 117 engine (legacy world, no objects)
    baby_old.MEMORY_FILE = str(td / "old.json")
    baby.MEMORY_FILE = str(td / "eq.json")
    baby.set_setting("world", "legacy")
    random.seed(5)
    old = baby_old.Baby(); old.world.objects = {}
    old.live(160)
    new = baby.Baby(); new.world.objects = {}
    for k in ("sensory_contexts", "reported_sensory_contexts", "mood", "last_signal", "lived", "pair_experiences"):
        setattr(new, k, copy.deepcopy(getattr(old, k)))
    for ep in old.episodes:
        new._remember(ep)
    fo, fn = old.experience_forecasts(), new.experience_forecasts()
    for a in fo:
        so, sn = fo[a].pop("state_support"), fn[a].pop("state_support")
        assert abs(so - sn) <= 0.01 * max(1e-12, so), ("state support", so, sn)
        fo[a].pop("exploration_weight"); fn[a].pop("exploration_weight")
    assert close(fo, fn) < 1e-9
    assert close(old.action_forecast_reliability(old.last_signal), new.action_forecast_reliability(new.last_signal)) < 1e-9
    assert close(old.experiential_context_discriminators(), new.experiential_context_discriminators()) < 1e-9
    assert close(old.representation_mix(), new.representation_mix()) < 1e-12
    paths = old.imagine_action_sequences(depth=2, width=8)
    plans = [e["experiential_plan"]["full_path"] for e in old.episodes
             if (e.get("experiential_plan") or {}).get("outcome") in ("failed", "pending", "completed")]
    queries = [p["steps"] for p in paths] + [p[:k] for p in plans for k in (1, 2) if len(p) >= k]
    assert queries
    assert max(abs(old.plan_reliability(q) - new.plan_reliability(q)) for q in queries) < 1e-12
    print("equivalence with round 117 engine ok:", len(queries), "plan queries", flush=True)
    new._close_long_memory()

    # 2-4) computer world, long enough to pass the recent window
    baby.MEMORY_FILE = str(td / "memory.json")
    baby.set_setting("world", "computer")
    random.seed(9)
    b = baby.Baby()
    seen = {"fail_down": 0, "pend_up": 0}
    _, stats = b._ltm()
    orig_add = stats.add
    def add_with_check(ep):
        p = ep.get("experiential_plan") or {}
        path, n = p.get("full_path") or [], p.get("executed_steps")
        check = None
        if ep.get("source") == long_memory.SIM and type(n) is int and path:
            if p.get("outcome") == "failed" and p.get("origin") in ("formed", "repaired"):
                check = ("fail", path[:n], b.plan_reliability(path[:n]))
            elif p.get("outcome") == "pending" and 1 <= n < len(path):
                check = ("pend", path[:n], b.plan_reliability(path[:n]), b.plan_reliability(path))
        orig_add(ep)
        if check and check[0] == "fail":
            after = b.plan_reliability(check[1])
            assert after < check[2], ("failed prefix did not lower reliability", ep["tick"], check[2], after)
            seen["fail_down"] += 1
        elif check:
            assert b.plan_reliability(check[1]) > check[2], ("matched prefix not raised", ep["tick"])
            assert b.plan_reliability(path) == check[3], ("unexecuted suffix changed", ep["tick"])
            seen["pend_up"] += 1
    stats.add = add_with_check
    steps = baby.RECENT_EPISODES + 250
    b.live(steps)
    stats.add = orig_add
    store, stats = b._ltm()
    assert len(b.episodes) == baby.RECENT_EPISODES
    assert store.count() == steps and stats.total == steps, (store.count(), stats.total)
    # the first step has no previous observation: remembered, but not a transition
    assert steps - 1 <= stats.counts[4] <= steps, stats.counts[4]
    assert seen["fail_down"] and seen["pend_up"], seen
    print("remembered", store.count(), "recent window", len(b.episodes), "plan checks", seen, flush=True)
    early = b.recall(since=0, until=20, limit=100)
    assert len(early) >= 20 and min(e["tick"] for e in early) <= 1, [e["tick"] for e in early]
    read_title = next(iter(b.read_pages))
    hits = b.recall(title=read_title, limit=500)
    assert hits and all(h.get("screen_title") == read_title for h in hits)
    assert b.recall(word=read_title, limit=500)
    print("recall ok:", read_title, len(hits), "moments", flush=True)

    # 5) save → restart → same forecasts, same language and meanings
    before = b.experience_forecasts()
    meaning_before = b.meaning_of(read_title)
    assert meaning_before["기억 속 순간"] == len(b.recall(read_title, limit=10 ** 6))
    b.save()
    lang = lambda x: dumps(x.language_state)
    lang_before = lang(b)
    lived = b.lived
    b._close_long_memory()
    c = baby.Baby()
    assert c.load_recovering() and c.lived == lived
    assert dumps(c.experience_forecasts()) == dumps(before), "rebuilt statistics differ"
    assert c.memory_size()["remembered"] == steps
    assert lang(c) == lang_before, "language learning changed on restart"
    assert dumps(c.meaning_of(read_title)) == dumps(meaning_before), "meaning changed on restart"
    print("language and meaning kept across restart:", read_title, flush=True)

    # 6) crash: ledger ahead of the saved file → roll back to the saved file
    st, _ = c._ltm()
    for t in range(lived + 1, lived + 6):
        st.append({"tick": t, "source": "simulated_environment", "observation_schema": 4,
                   "executed_action": "wait", "before": ["scr:home"], "after": ["scr:home"]})
    st.commit()
    c._close_long_memory()
    d = baby.Baby()
    assert d.load_recovering()
    assert d.memory_size()["remembered"] == steps, "unsaved tail not rolled back"
    d._close_long_memory()

    # 7) a brand-new learner keeps the old ledger aside
    e = baby.Baby()
    e.live(2)
    kept = [p for p in os.listdir(td) if ".보관-" in p and not p.endswith(("-wal", "-shm"))]
    assert kept, "old ledger was not kept"
    assert e.memory_size()["remembered"] == 2
    e._close_long_memory()

    # 8) old memory file without a ledger is moved in
    old_file = td / "legacy.json"
    baby.MEMORY_FILE = str(old_file)
    f = baby.Baby()
    f.live(30)
    f.save()
    f._close_long_memory()
    for suffix in ("", "-wal", "-shm"):
        lp = baby.long_memory_path() + suffix
        if os.path.exists(lp):
            os.remove(lp)
    data = json.loads(old_file.read_text(encoding="utf-8"))
    assert len(data["episodes"]) == 30
    g = baby.Baby()
    assert g.load_recovering()
    assert g.memory_size()["remembered"] == 30
    print("ROUND120_LONG_MEMORY_OK", flush=True)
