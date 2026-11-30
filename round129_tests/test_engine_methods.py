"""엔진에 붙인 '예시를 보고 방법 배우기' 시험 — 시뮬 세상, 임시 기억, 인터넷 없음.

  1. 아기가 컴퓨터 세상에서 찾아 읽은 페이지의 예시(A → B)로 방법을 배운다.
  2. 읽은 페이지 속 이상한 글을 수수께끼로 남긴다.
  3. 살면서(걸음마다 조금씩) 수수께끼를 풀고, 기록에 남긴다.
  4. 저장하고 다시 켜도 배운 방법·푼 것이 그대로, 성장 보기에도 보인다.
  5. 읽은 것들을 스스로 묶고(묶어서 생각하기), 안 읽은 말을 무리에 짐작해 가설로 세운다.
  6. 할 일이 없을 때 가설을 확인하러 스스로 찾아가 읽고, 맞았는지 기록한다. 저장 후에도 그대로.
"""
import pathlib
import random
import tempfile

import baby
import computer_world as cw

ENG = ("the cat sat on the mat and the dog ran to the park. the sun is hot and the sky is blue. "
       "a cat and a dog like to play in the garden. we read books and learn new words every day. "
       "the bird can fly over the tree and sing a song. someone wrote a letter to a friend today. "
       "hello my friend, how are you. the children walk to school in the morning. ")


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


with tempfile.TemporaryDirectory() as td:
    baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
    baby.set_setting("world", "computer")
    random.seed(3)
    b = baby.Baby()
    b.live(3)
    env = b._active_world()
    env.person.talk_rate = 0.0
    env.person.pending = None
    src = env.source
    add_page(src, "영어 글", ENG * 3)
    add_page(src, "카이사르 암호", "카이사르 암호는 글자를 밀어서 쓴다. 예: abc → def, hello → khoor")
    add_page(src, "게시판", "누군가 이렇게 적었다: wkh grj udq wr wkh sdun today")

    assert search_and_read(b, env, "영어 글")
    assert search_and_read(b, env, "카이사르 암호")
    tools = b._methods().tools
    assert any(t["steps"] == "shift:latin:3" and t["name"] == "카이사르 암호" for t in tools.values()), tools
    assert any("방법 배움" in line for line in b.computer_log), b.computer_log[-5:]
    print("learned from example:", [t["steps"] for t in tools.values()], flush=True)

    assert search_and_read(b, env, "게시판")
    puzzles = list(b._methods().puzzles)
    assert any("wkh" in p for p in puzzles), puzzles
    print("kept puzzle:", puzzles, flush=True)

    b.PUZZLE_WORK_PROB = 1.0
    for _ in range(30):
        b.live(1)
        if not any("wkh" in p for p in b._methods().puzzles):
            break
    solved = [r for r in b._methods().solved if "wkh" in r["text"]]
    assert solved and solved[-1]["answer"].startswith("the dog ran to the"), (solved, b._methods().puzzles)
    assert any("수수께끼 풂" in line for line in b.computer_log)
    print("solved while living:", solved[-1]["answer"], "—", solved[-1]["how"], solved[-1]["tries"], flush=True)

    b.save()
    b._close_long_memory()
    c = baby.Baby()
    assert c.load_recovering()
    assert c._methods().tools == b._methods().tools and len(c._methods().solved) == len(b._methods().solved)
    gv = c.growth_view()
    assert "예시를 보고 배운 방법" in gv and gv["예시를 보고 배운 방법"]["푼 수수께끼"], gv.get("예시를 보고 배운 방법")
    print("kept across restart; growth view shows", len(gv["예시를 보고 배운 방법"]["배운 방법"]), "methods", flush=True)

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
    baby.set_setting("world", "computer")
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

    b.HYPO_TEST_PROB = 1.0
    baby.REVISIT_PROB = 0.0
    baby.SELF_GOAL_PROB = 0.0
    b.current_goal = {}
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
