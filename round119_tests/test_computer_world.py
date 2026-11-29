"""Round 119: the baby lives as a body-less computer.

Checks (no network; built-in pages because dict_loader is not copied):
  1. computer world is active: computer actions, observation schema 4
  2. per-step cache gives the same forecasts / imagination / plan reliability
  3. it starts on its own: curiosity fills from what it sees, pages get read
  4. plans are evaluated; reading is remembered with its source
  5. a person's request becomes a goal and gets found
  6. what a person says is kept as heard (not as read) and checked against reading
  7. going "back" to an old answer screen is not a new answer
  8. chat answers from reading with its source; unknown -> it becomes a goal
  9. save / restore keeps reading, goal and the screen
 10. real-internet source works with an injected fetch (fake pages, no network)
 11. switching to the legacy world and back works
Uses a temporary memory file; never touches the user's memory.
"""
from collections import Counter
import json
import pathlib
import random
import tempfile

import baby
import computer_world as cw


def dumps(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, default=str)


with tempfile.TemporaryDirectory() as td:
    baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
    baby.set_setting("world", "computer")
    baby.set_setting("internet", False)
    assert baby.ACTIONS == cw.ACTIONS and baby.OBS_SCHEMA == 4
    random.seed(7)
    b = baby.Baby()
    assert getattr(b, "curiosity", {}) == {} and b.read_pages == {}, "should start knowing nothing"

    # 2) cache equivalence at a real mid-history state
    b.live(120)
    b._frozen_choice = {}
    c1 = b.experience_forecasts(); paths = b.imagine_action_sequences(depth=2, width=8)
    rel = [b.plan_reliability(p["steps"]) for p in paths]
    c2 = b.experience_forecasts()
    b._frozen_choice = None
    p1 = b.experience_forecasts(); ppaths = b.imagine_action_sequences(depth=2, width=8)
    prel = [b.plan_reliability(p["steps"]) for p in ppaths]
    assert dumps(c1) == dumps(c2) == dumps(p1) and dumps(paths) == dumps(ppaths) and rel == prel
    print("cache equivalence ok", flush=True)

    # 3, 4) lived on its own
    b.live(280)
    eps = list(b.episodes)
    assert all(e.get("observation_schema") == 4 for e in eps if e.get("source") == "simulated_environment")
    assert all(e.get("environment") == "computer:simulation" for e in eps if e.get("source") == "simulated_environment")
    outcomes = Counter((e.get("experiential_plan") or {}).get("outcome") for e in eps)
    print("steps", b.lived, "read", len(b.read_pages), "curious", len(b.curiosity),
          "outcomes", dict(outcomes), "goals", len(b.goal_history), flush=True)
    assert b.curiosity or b.explored, "curiosity never started on its own"
    assert len(b.read_pages) >= 3, "did not read pages on its own"
    assert all(p.get("source", "").startswith("sim:") for p in b.read_pages.values())
    assert outcomes["failed"] and (outcomes["pending"] or outcomes["completed"])
    assert "unobserved" not in outcomes

    # 5) requests become goals and get found
    found = [g for g in b.goal_history if g["found"]]
    assert found, "no request was ever found"
    print("requests found", len(found), "steps each", [g["steps"] for g in found], flush=True)

    # 6) heard answers are kept as heard, and checked against reading when possible
    assert b.heard_answers, "never asked anyone"
    checked = [a for v in b.heard_answers.values() for a in v if "matches_reading" in a]
    for word, answers in b.heard_answers.items():
        page = b.read_pages.get(word)
        for a in answers:
            if "matches_reading" in a:
                assert a["matches_reading"] == (a["text"] == page["text"])
    print("heard answers", sum(len(v) for v in b.heard_answers.values()), "checked vs reading", len(checked), flush=True)

    # 7) back to an old answer screen is not a new answer
    env = b._active_world()
    env.focus = "사과"
    before = sum(len(v) for v in b.heard_answers.values())
    env.step("ask"); b._after_computer_step(env, "ask")
    after_ask = sum(len(v) for v in b.heard_answers.values())
    env.step("search"); b._after_computer_step(env, "search")
    env.step("back"); b._after_computer_step(env, "back")
    assert sum(len(v) for v in b.heard_answers.values()) == after_ask == before + 1

    # 8) chat
    title = sorted(b.read_pages)[0]
    r = b.chat(f"{title} 뭐야?")
    assert "직접 읽음" in r["source"] and b.read_pages[title]["text"] in r["say"], r
    heard_only = [t for t, v in b.heard_answers.items()
                  if t not in b.read_pages and any(a.get("text") not in (None, "몰라") for a in v)]
    if heard_only:
        r = b.chat(f"{heard_only[0]} 뭐야?")
        assert "들은 것" in r["source"] and "확실하지 않아" in r["say"], r
    candidates = [t for t in env.source.titles() if t not in b.read_pages and t not in b.heard_answers]
    unknown = candidates[0] if candidates else next(t for t in env.source.titles() if t not in b.read_pages)
    b.heard_answers.pop(unknown, None)
    r = b.chat(f"{unknown} 뭐야?")
    assert b.current_goal.get("word") == unknown and "찾아볼게" in r["say"], r
    tick = b.lived
    for _ in range(baby.Baby.GOAL_PATIENCE + 5):
        b.live_one()
        if not b.current_goal:
            break
    last = b.goal_history[-1]
    assert last["word"] == unknown, last
    print("chat request:", unknown, "found" if last["found"] else "gave up", "after", b.lived - tick, "steps", flush=True)

    # 9) save / restore
    b.computer_request("나무")
    b.save()
    c = baby.Baby()
    assert c.load_recovering()
    assert c.read_pages == b.read_pages and c.current_goal.get("word") == "나무"
    screen = (b._env.screen.kind, b._env.screen.title)
    c_env = c._active_world()
    assert (c_env.screen.kind, c_env.screen.title) == screen
    n = c.lived; c.live(3); assert c.lived == n + 3

    # 10) real-internet source with a fake fetch (no network here)
    pages = {"사과": {"summary": "사과는 과일이다. 나무에서 열린다.", "links": ["과일", "나무"], "url": "https://example.invalid/사과"},
             "과일": {"summary": "과일은 먹을 수 있는 열매다.", "links": ["열매"]}}
    def fetch(t):
        if t == "끊김":
            raise OSError("network down")
        return pages.get(t)
    src = cw.RealSource(fetch=fetch, seed_titles=["사과"])
    src.MIN_INTERVAL = 0
    w = cw.ComputerWorld(src, person=cw.RealPerson(), seed=1)
    assert w.screen.kind == "home" and w.screen.words == ["사과"]
    w.focus = "사과"; obs, *_ = w.step("follow")
    assert w.screen.kind == "page" and w.screen.source.startswith("https://") and "match:yes" in obs
    w.choose_focus(); w.step("read"); w.focus = "과일"; w.step("follow")
    assert w.screen.title == "과일" and src.page("과일")["links"] == {"열매"}
    w.focus = "끊김"; w.step("search")
    assert w.screen.kind == "error" and "network down" in src.last_error
    w.person.say({"type": "request", "word": "과일", "text": "과일 찾아줘"})
    w.step("wait"); assert w.last_event["type"] == "request"
    print("real source (fake fetch) ok", flush=True)

    # 11) legacy world and back
    baby.set_setting("world", "legacy")
    assert baby.OBS_SCHEMA == 3 and baby.ACTIONS == baby.LEGACY_ACTIONS
    c.live(3)
    assert c.episodes[-1]["observation_schema"] == 3
    baby.set_setting("world", "computer")
    c.live(3)
    assert c.episodes[-1]["observation_schema"] == 4
    print("ROUND119_COMPUTER_WORLD_OK", flush=True)
