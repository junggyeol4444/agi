"""Round 128: persistent curiosity — never forget an unsolved problem, come back with other methods.

  1. a person's request it cannot find is kept as an unsolved problem (with the methods tried)
  2. after a while it takes the problem up again and tries the least-tried methods first
  3. when the answer becomes reachable it solves it and records how and on which try
  4. something unknown it keeps running into becomes its own goal
  5. unsolved and solved problems are kept across save and restart
  6. a person recasts a wrong ending and the baby learns the right one by hearing it
Simulated world only; temporary memory; no network.
"""
import pathlib
import random
import tempfile
from collections import Counter

import baby
import computer_world as cw

with tempfile.TemporaryDirectory() as td:
    baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
    baby.set_setting("world", "computer")
    random.seed(1)
    b = baby.Baby()
    b.live(5)
    env = b._active_world()
    env.person.talk_rate = 0.0; env.person.pending = None      # quiet person: only our requests
    b.pending_utterance = {}
    baby.SELF_GOAL_PROB = 0.0; baby.REVISIT_PROB = 0.0
    b.GOAL_PATIENCE = 20
    b.computer_request("수수께끼")                              # not in the world (yet)
    b.live(25)
    p = b.open_problems.get("수수께끼")
    assert p and p["tries"] == 1 and p["from"] == "human" and sum(p["methods"].values()) >= 19, p
    print("kept unsolved:", p["methods"], flush=True)

    # 2) come back, least-tried methods first
    baby.REVISIT_GAP = 0; baby.REVISIT_PROB = 1.0; baby.TRY_NEW_PROB = 1.0; baby.SELF_PATIENCE = 16
    b.current_goal = {}
    before = dict(p["methods"])
    b.live(1)
    g = b.current_goal
    assert g.get("word") == "수수께끼" and g.get("from") == "retry" and g.get("tried") == before, g
    b.live(15)
    p2 = b.open_problems["수수께끼"]
    assert p2["tries"] == 2
    used = Counter({a: p2["methods"].get(a, 0) - before.get(a, 0) for a in baby.ACTIONS})
    least = [a for a in baby.ACTIONS if before.get(a, 0) == min(before.get(x, 0) for x in baby.ACTIONS)]
    assert all(used[a] > 0 for a in least), (before, used)
    spread_before = max(before.get(a, 0) for a in baby.ACTIONS) - min(before.get(a, 0) for a in baby.ACTIONS)
    spread_after = max(p2["methods"].get(a, 0) for a in baby.ACTIONS) - min(p2["methods"].get(a, 0) for a in baby.ACTIONS)
    assert spread_after <= spread_before, (before, p2["methods"])
    print("retried with less-tried methods:", dict(used), flush=True)

    # 3) the answer becomes reachable -> solved, with how and which try
    src = env.source
    text = "풀어야 알 수 있는 문제."
    src.entries["수수께끼"] = {"definition": text, "category": None}
    src.vocab.add("수수께끼")
    src._pages["수수께끼"] = (cw.split_words(text), set())
    src._index.setdefault("수수께끼", set()).add("수수께끼")
    baby.TRY_NEW_PROB = 0.5; baby.SELF_PATIENCE = 400
    b.current_goal = {}
    for _ in range(40):
        b.live(10)
        if "수수께끼" not in b.open_problems:
            break
    solved = [s for s in b.solved_problems if s["word"] == "수수께끼"]
    assert solved and solved[-1]["tries"] >= 3 and "수수께끼" in b.read_pages, (solved, b.open_problems.get("수수께끼"))
    print("solved:", solved[-1]["how"], "on try", solved[-1]["tries"], flush=True)

    # 4) its own goal from something it keeps running into
    baby.REVISIT_PROB = 0.0; baby.SELF_GOAL_PROB = 1.0
    b.curiosity["별자리"] = 10 ** 6
    b.current_goal = {}
    b.live(1)
    assert b.current_goal.get("word") == "별자리" and b.current_goal.get("from") == "self", b.current_goal
    b.GOAL_PATIENCE = 300; baby.SELF_PATIENCE = 5
    b.live(6)
    assert "별자리" in b.open_problems and b.open_problems["별자리"]["from"] == "self"
    print("own goal kept:", b.open_problems["별자리"]["tries"], flush=True)

    # 5) kept across restart
    b.save(); b._close_long_memory()
    c = baby.Baby()
    assert c.load_recovering()
    assert c.open_problems.keys() == b.open_problems.keys() and len(c.solved_problems) == len(b.solved_problems)
    gv = c.growth_view()
    assert "풀지 못한 것(잊지 않음)" in gv and "푼 것" in gv
# 6) a person recasts a wrong ending ("불는 뭐야" -> "불은 뭐야"); the baby learns it from hearing
sp = cw.SimPerson(cw.SimSource([]), random.Random(1))
assert sp.recast("불는 뭐야", "불") == "불은 뭐야" and sp.recast("사과은 뭐야", "사과") == "사과는 뭐야"
assert sp.recast("불은 뭐야", "불") is None and sp.recast("물가 뭐야", "물") == "물이 뭐야"
with tempfile.TemporaryDirectory() as td:
    baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
    n = baby.Baby(); m, f = n._language()
    f.values["_ ~는 뭐야"]["말:읽은 것"] = [5.0, 1.0]
    assert n._compose_question("불")[0] == "불는 뭐야"
    n._hear_recast("불은 뭐야", "불")
    assert n._compose_question("불")[0] == "불은 뭐야" and n._compose_question("물")[0] == "물은 뭐야"
    assert n._compose_question("사과")[0] == "사과는 뭐야"
    w = cw.ComputerWorld(cw.SimSource(baby._sim_entries()), seed=1)
    w.focus = "불"; w.ask_text = "불는 뭐야"; w.step("ask")
    assert w.last_answer.get("recast") == "불은 뭐야"
print("recast ok", flush=True)
print("ROUND128_PERSISTENCE_OK", flush=True)
