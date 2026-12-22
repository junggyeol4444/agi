"""Round 128: persistent curiosity — never forget an unsolved problem, come back with other methods.

  1. a person's request it cannot find is kept as an unsolved problem (with the methods tried)
  2. after a while it takes the problem up again and tries again (the rule to try the least-tried methods first was
     removed 2026-12-08 — 아기처럼_바꾸기_목록.txt 다)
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
    random.seed(1)
    b = baby.Baby()
    b.live(5)
    env = b._active_world()
    env.person.talk_rate = 0.0; env.person.pending = None      # quiet person: only our requests
    b.pending_utterance = {}
    b.NO_NEW_AFTER = 10 ** 9      # 심심해서 다른 걸 꺼내지 않게(진행기록 138 — 전엔 확률을 0으로)
    b.GOAL_PATIENCE = 20
    b.computer_request("수수께끼")                              # not in the world (yet)
    b.live(25)
    p = b.open_problems.get("수수께끼")
    assert p and p["tries"] == 1 and p["from"] == "human" and sum(p["methods"].values()) >= 19, p
    print("kept unsolved:", p["methods"], flush=True)

    # 2) come back and try again
    baby.REVISIT_GAP = 0; b.NO_NEW_AFTER = 0; baby.SELF_PATIENCE = 16
    b.current_goal = {}
    before = dict(p["methods"])
    # 새로 아는 게 없는 걸음이 쌓여 심심함 → 꺼낼 것 중 가장 궁금한 것(진행기록 138 — 전엔 다시 해 보기 확률을 1로).
    # 이 시험에선 꺼낼 거리를 못 푼 '수수께끼' 하나로(자꾸 마주친 다른 말은 비움).
    b.curiosity = {"수수께끼": b.curiosity.get("수수께끼", 0)}
    b._no_new = [0, b._knowing_size()]
    b.live(1)
    g = b.current_goal
    assert g.get("word") == "수수께끼" and g.get("from") == "retry", g
    b.live(15)
    p2 = b.open_problems["수수께끼"]
    assert p2["tries"] == 2
    used = Counter({a: p2["methods"].get(a, 0) - before.get(a, 0) for a in baby.ACTIONS})
    # (다시 할 때 덜 해 본 방법을 먼저 고르던 규칙은 2026-12-08에 뺌 — 아기처럼_바꾸기_목록.txt 다)
    assert sum(used.values()) > 0, (before, used)
    print("retried:", dict(used), flush=True)

    # 3) the answer becomes reachable -> solved, with how and which try
    src = env.source
    text = "풀어야 알 수 있는 문제."
    src.entries["수수께끼"] = {"definition": text, "category": None}
    src.vocab.add("수수께끼")
    src._pages["수수께끼"] = (cw.split_words(text), set())
    src._index.setdefault("수수께끼", set()).add("수수께끼")
    baby.SELF_PATIENCE = 400
    b.current_goal = {}
    for _ in range(40):
        b.live(10)
        if "수수께끼" not in b.open_problems:
            break
    solved = [s for s in b.solved_problems if s["word"] == "수수께끼"]
    assert solved and solved[-1]["tries"] >= 3 and "수수께끼" in b.read_pages, (solved, b.open_problems.get("수수께끼"))
    print("solved:", solved[-1]["how"], "on try", solved[-1]["tries"], flush=True)

    # 4) its own goal from something it keeps running into
    b.curiosity["별자리"] = 10 ** 6
    b.current_goal = {}
    b._no_new = [0, b._knowing_size()]           # 심심함 — 가장 궁금한 건 자꾸 마주친 '별자리'(진행기록 138)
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
    # 끝부분 고르기를 보는 것이라 말투를 정해 줌(121부터 '낱말만 올려 묻기'도 같이 고를 수 있어서)
    Q = "_ ~는 뭐야"
    # (물음꼴로 들은 틀이라 물을 때 끝을 올림 '?' — 진행기록 135)
    assert n._compose_question("불", frame=Q)[0] == "불는 뭐야?"
    n._hear_recast("불은 뭐야", "불")
    assert n._compose_question("불", frame=Q)[0] == "불은 뭐야?" and n._compose_question("물", frame=Q)[0] == "물은 뭐야?"
    assert n._compose_question("사과", frame=Q)[0] == "사과는 뭐야?"
    w = cw.ComputerWorld(cw.SimSource(baby._sim_entries()), seed=1)
    w.focus = "불"; w.ask_text = "불는 뭐야"; w.step("ask")
    assert w.last_answer.get("recast") == "불은 뭐야"
print("recast ok", flush=True)
print("ROUND128_PERSISTENCE_OK", flush=True)
