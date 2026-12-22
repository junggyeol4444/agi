"""엔진에 붙인 '묶어서 생각하기·가설' 시험 — 시뮬 세상, 임시 기억, 인터넷 없음.
(예시를 보고 방법 배우기·수수께끼 부분은 2026-12-08에 method_learning.py를 빼면서 뺌 — 사람 아기에겐 없는 능력)

  1. 읽은 것들을 스스로 묶고(묶어서 생각하기), 안 읽은 말을 무리에 짐작해 가설로 세운다.
  2. 할 일이 없을 때 가설을 확인하러 스스로 찾아가 읽고, 맞았는지 기록한다. 저장 후에도 그대로.
"""
import pathlib
import random
import tempfile

import baby
import computer_world as cw

def add_page(src, title, text):
    src.entries[title] = {"definition": text, "category": None}
    src.vocab.add(title)
    src._pages[title] = (cw.split_words(text), set())
    src._index.setdefault(title, set()).add(title)


def search_and_read(b, env, title):
    """사람이 하듯: 찾기 → 결과에서 누르기. 엔진이 한 걸음 뒤에 하는 일도 그대로."""
    env.step("search", query=title)
    b._after_computer_step(env, "search")
    env.focus = title
    env.step("follow")
    b._after_computer_step(env, "follow")
    return env.screen.kind == "page" and env.screen.title == title


DESC = {
    "개": "개는 집에서 기르는 동물이다. 새끼를 낳고 젖을 먹인다. 고기를 먹는다.",
    "고양이": "고양이는 집에서 기르는 동물이다. 새끼를 낳고 젖을 먹인다. 쥐를 잡는다.",
    "소": "소는 풀을 먹는 동물이다. 새끼를 낳고 젖을 먹인다. 밭을 간다.",
    "말": "말은 빨리 달리는 동물이다. 새끼를 낳고 젖을 먹인다. 풀을 먹는다.",
    "자동차": "자동차는 바퀴로 움직이는 탈것이다. 사람을 태운다. 기름을 넣는다.",
    "기차": "기차는 철길로 움직이는 탈것이다. 사람을 태운다. 역에 선다.",
    "버스": "버스는 길로 움직이는 탈것이다. 사람을 태운다. 정류장에 선다.",
    "비행기": "비행기는 하늘로 움직이는 탈것이다. 사람을 태운다. 공항에 선다.",
    "동물원": "동물원에 호랑이가 있다. 호랑이는 새끼를 낳고 젖을 먹인다. 호랑이는 고기를 먹는 동물이다.",
}
with tempfile.TemporaryDirectory() as td:
    baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
    random.seed(5)
    b = baby.Baby()
    b.live(3)
    env = b._active_world()
    env.person.talk_rate = 0.0
    env.person.pending = None
    src = env.source
    for t, d in DESC.items():
        add_page(src, t, d)
    add_page(src, "호랑이", "호랑이는 숲에 사는 동물이다. 새끼를 낳고 젖을 먹인다. 고기를 먹는다.")
    b.CONCEPT_REBUILD = 3
    b.curiosity["호랑이"] = 9                    # 자꾸 마주친 말(아직 안 읽음)
    for t in DESC:
        assert search_and_read(b, env, t), t
    c = b._concepts()
    sets = [set(g["members"]) for g in c.groups.values()]
    assert any({"개", "고양이", "소", "말"} <= s_ for s_ in sets), c.groups
    assert any({"자동차", "기차", "버스", "비행기"} <= s_ for s_ in sets), c.groups
    print("grouped by itself:", [g["members"] for g in c.groups.values()], flush=True)
    hb = b._hypotheses()
    h = next((x for x in hb.items.values() if x["kind"] == "member" and x["about"] == "호랑이"), None)
    assert h and h["status"] == "확인 중" and c.groups[h["group"]]["members"][0] in ("개", "고양이", "소", "말"), hb.items
    print("hypothesis:", h["claim"], "—", h["why"], flush=True)

    # 할 일이 없는데 새로 아는 게 없는 걸음이 쌓여 심심함 → 가장 궁금한 것(호랑이 — 가설이 있는 말)을 하러 감
    # (진행기록 138 — 전엔 가설 확인 확률을 1로, 다른 건 0으로 했다). 이 시험에선 자꾸 마주친 말을 호랑이 하나로.
    b.curiosity = {"호랑이": b.curiosity.get("호랑이", 9)}
    b.current_goal = {}
    b._no_new = [b.NO_NEW_AFTER, b._knowing_size()]
    b.live(1)
    assert (b.current_goal or {}).get("from") == "hypothesis" and b.current_goal["word"] == "호랑이", b.current_goal
    for _ in range(60):
        b.live(10)
        if h["status"] != "확인 중":
            break
    assert h["status"] == "맞았음" and "호랑이" in b.read_pages, (h, b.current_goal)
    assert any("가설 확인" in line for line in b.computer_log)
    print("checked by going to read it:", h["status"], h["checks"][-1], flush=True)

    m = b.meaning_of("호랑이")
    assert m["가설"] and m["가설"][0]["상태"] == "맞았음", m
    b.save()
    b._close_long_memory()
    c2 = baby.Baby()
    assert c2.load_recovering()
    assert c2._hypotheses().items == hb.items and c2._concepts().groups == c.groups
    gv = c2.growth_view()
    assert gv["가설"]["확인한 것"] and gv["묶어 생각한 것"], (gv["가설"], gv["묶어 생각한 것"])
    print("kept across restart:", gv["가설"]["맞힌 비율(구성원 가설)"], flush=True)

print("ROUND129_ENGINE_THINKING_OK")
