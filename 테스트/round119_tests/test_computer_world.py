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
 11. there is only the computer world (no switch to the removed legacy light/sound world)
 12. simulated files open; a text file never runs; a program runs only if the guard allows
 13. real files: only inside the allowed folder (no ../ escape), read only, nothing changes
 14. on the real PC a program runs only when a person asked for that program;
     a question to a real person waits for the answer typed on the screen
 15. meaning comes from reading/hearing (unknown word: nothing made up)
 16. sentences and questions come from learned frames (a question answered from reading and praised);
     feedback 👍/👎 applies to what it just heard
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
    assert all(p.get("source", "").startswith(("sim:", "file:", "run:")) for p in b.read_pages.values())
    # 스스로 파일을 열어 읽기까지: 2026-12-14 다시 짜기 ④·⑤로 사람(가짜 부모)이 보이는 것으로 시키고 '적어 줘'를 늦추면서
    # 이 씨앗의 400걸음 안엔 안 생기기도 함(50걸음씩 살리면 250걸음에 생김 — 걸음 길이 갈래에 따라 흔들림). 그래서 400걸음에
    # 아직이면 1500걸음까지 더 살려 보고 그 안에 생기는지 본다(사용자 12-14 "round119 시험도 같이 손봄").
    while not any(p["source"].startswith("file:") for p in b.read_pages.values()) and b.lived < 1500:
        b.live(50)
    assert any(p["source"].startswith("file:") for p in b.read_pages.values()), "never opened a file on its own (1500걸음 안)"
    homes = sum(1 for e in eps if e.get("action") == "home")
    print("went home", homes, "files read", sum(1 for p in b.read_pages.values() if p["source"].startswith("file:")), flush=True)
    assert outcomes["failed"] and (outcomes["pending"] or outcomes["completed"])
    assert "unobserved" not in outcomes

    # 5) people speak in varied ways; the baby tries something and learns from their tone
    m, f = b._language()
    # 좋다·아니다 반응(목소리)은 사람이 시킨 걸 해냈을 때 주로 듣는다 — 언제 처음 듣는지는 걸어온 길에 따라 흔들린다
    # (사전 세상 3000걸음 씨앗 7·13: 처음 들은 걸음 225·612 → 121 고친 뒤 131·104). 2026-12-15 121(낱말만 올려 묻기·
    # 귀띔 사이 두기)로 이 씨앗은 400걸음 안엔 안 들어서, 아직이면 1500걸음까지 더 살려 보고 그 안에 듣는지 본다
    # (파일 열기와 같게 — 사용자 12-15 "알아서 수정해").
    while not f.tone_words and b.lived < 1500:
        b.live(50)
    tried = [h for h in f.history if h[2] != "그냥"]
    assert tried, "never tried to act on what a person said"
    assert f.tone_words, "never heard a reaction (1500걸음 안)"
    print("utterances acted on", len(tried), "good", sum(1 for h in tried if h[3]), flush=True)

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
    talk_, pend_ = env.person.talk_rate, env.person.pending
    env.person.talk_rate, env.person.pending = 0.0, None   # 이 확인 동안은 사람이 다른 말을 걸지 않게(들은 말은 모두 남으므로)
    if getattr(env, "friend", None) is not None:
        env.friend.VISIT_RATE = 0.0
    before = sum(len(v) for v in b.heard_answers.values())
    env.step("ask"); b._after_computer_step(env, "ask")
    after_ask = sum(len(v) for v in b.heard_answers.values())
    env.step("search"); b._after_computer_step(env, "search")
    env.step("back"); b._after_computer_step(env, "back")
    assert sum(len(v) for v in b.heard_answers.values()) == after_ask == before + 1
    env.person.talk_rate = talk_

    # 8) chat: no fixed patterns — the reply comes from what it has learned
    env = b._active_world()
    r = b.chat("사과 찾아줘")
    assert "틀 '" in r["mind"] and r["say"], r
    assert b.pending_utterance.get("source") == "human"
    title = sorted(b.read_pages)[0]
    b._recall().reread(title, b.lived)            # 다시 읽음(기억 세기만 붙음)
    full = b.read_pages[title]["text"]
    text, _how = b._say_content("말:읽은 것", title)      # 읽은 건 그대로 기억하고, 입으로는 낼 수 있는 것만(진행기록 148)
    # 내 말을 내는 길로 — 전에 한 내 말에서 한 군데만, 한 마디에서(진행기록 162·167; 169에서 맞춤)
    assert full and text == (b._reproduce_one(full, title, own=True) or "…") and title in text

    # 9) save / restore
    b.computer_request("나무")
    lang_before = b._language()[1].snapshot()
    b.save()
    c = baby.Baby()
    assert c.load_recovering()
    assert c.read_pages == b.read_pages and c.current_goal.get("word") == "나무"
    assert c._language()[1].snapshot()["values"] == lang_before["values"], "language learning lost on restore"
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
    # 집은 윈도우처럼(2026-12-09): 바탕화면엔 인터넷 아이콘, 두 번 누르면 브라우저 시작 페이지(링크)
    assert w.screen.kind == "home" and w.screen.words == [cw.INTERNET_LINK]
    w.focus = cw.INTERNET_LINK; w.step("follow"); assert w.screen.kind == "home", "one click only selects an icon"
    w.step("run"); assert w.screen.kind == "web" and w.screen.words == ["사과"]
    w.focus = "사과"; obs, *_ = w.step("follow")
    assert w.screen.kind == "page" and w.screen.source.startswith("https://") and "match:yes" in obs
    w.choose_focus(); w.step("read"); w.focus = "과일"; w.step("follow")
    assert w.screen.title == "과일" and src.page("과일")["links"] == {"열매"}
    w.focus = "끊김"; w.step("search")
    assert w.screen.kind == "error" and "network down" in src.last_error
    w.person.say({"type": "request", "word": "과일", "text": "과일 찾아줘"})
    w.step("wait"); assert w.last_event["type"] == "request"
    print("real source (fake fetch) ok", flush=True)

    # 12) files and programs in the simulation world
    E = baby._sim_entries()
    w = cw.ComputerWorld(cw.SimSource(E), files=cw.SimFiles(E), seed=1)
    def go(name):
        for _ in range(20):                       # scroll until the icon is on screen
            if name in w.screen.visible():
                break
            w.step("read")
        w.focus = name; w.step("run")             # 아이콘은 두 번 눌러야 열린다(윈도우처럼)
        assert w.screen.title == name.rsplit(".", 1)[0] or w.screen.title == name, (name, w.screen.title)
    assert cw.FILES_LINK in w.screen.words
    go(cw.FILES_LINK); assert w.screen.kind == "folder"
    folder = next(n for n in w.screen.words if n != "프로그램")
    go(folder); name = w.screen.words[0]; go(name)
    path = f"{folder}/{name}"
    assert w.screen.kind == "file" and w.screen.text == w.files.read(path) and w.last_read["kind"] == "file"
    w.step("run"); assert w.screen.kind == "file", "double-clicking text in notepad does nothing"
    w.step("back"); w.step("back"); go("프로그램")
    w.focus = "시계.exe"; w.step("follow"); assert w.screen.kind == "folder" and w.selected == "시계.exe"
    w.run_guard = lambda p: False
    w.step("run"); assert w.screen.kind == "folder", "run guard ignored"
    w.run_guard = lambda p: True
    w.step("run"); assert w.screen.kind == "output" and "걸음째" in w.screen.text   # 두 번 누르면 바로 켜짐
    # start search (Win, type, Enter) opens the exact match at once — the program first; the extension does not break 'match'
    w.step("home"); w.focus = "시계"; obs, *_ = w.step("search")
    assert w.screen.kind == "output" and w.screen.title == "시계" and "match:yes" in obs
    w.step("home"); w.focus = name.rsplit(".", 1)[0]; obs, *_ = w.step("search")
    assert w.screen.kind == "file" and w.screen.title == name.rsplit(".", 1)[0] and "match:yes" in obs
    # 집엔 인터넷이 없다(2026-12-09): 바탕화면엔 사전 아이콘, 두 번 누르면 사전 첫 화면, 사전 창에서 찾기 = 사전에서 찾기
    w.step("home"); assert cw.INTERNET_LINK not in w.screen.words and cw.DICT_PROGRAM in w.screen.words
    w.focus = cw.DICT_PROGRAM; w.step("run"); assert w.screen.kind == "dict" and w.screen.source == "dict"
    word = E[0]["word"]; w.focus = word; w.step("search")
    assert w.screen.kind == "results" and w.screen.source == "dict" and w.screen.words[0] == word and not w.screen.targets
    # 시작 검색에 같은 이름의 내 것이 없으면 사전에서 찾은 것이 사전 창으로(밖에서 웹 결과가 뜨는 자리)
    w2 = cw.ComputerWorld(cw.SimSource(E), files=cw.SimFiles(cw.home_documents(E)), seed=1)
    nofile = next(e["word"] for e in E if cw.start_match(w2.files, e["word"]) is None and w2.source.search(e["word"]))
    w2.focus = nofile; w2.step("search")
    assert w2.screen.kind == "results" and w2.screen.source == "dict" and w2.screen.words[0] == nofile
    print("sim files and programs ok", flush=True)

    # 12b) saying "몰라" to a question gets taught, not scolded; the baby keeps it as heard
    sp = cw.SimPerson(w.source, random.Random(1))
    sp.DEMO_QUESTION_RATE = 0.0                    # 이 확인에선 같이 찾아보기 없이 바로 알려 줌
    sp.pending = {"intent": "question", "word": "사과", "age": 0}
    sp.hear("몰라"); ev = sp.maybe_talk(w.screen)
    assert ev["type"] == "teach" and ev["text"] == w.source.page("사과")["text"] and sp.pending is None
    b.pending_utterance = {"frame": "_ ~는 뭐야", "word": "사과", "option": "말:몰라", "tick": b.lived, "text": "사과는 뭐야?",
                           "did": [["_ ~는 뭐야", "말:몰라"]], "source": "simulation"}
    n_before = len(b.heard_answers.get("사과", []))
    # 알려 주는 말도 그냥 사람 말로 들음(진행기록 142): '몰라' 바로 뒤에 이어 준 말이라 사과 이야기로 남기고 주고받음은 이어짐
    b._hear_utterance(ev["text"], "simulation")
    assert b.heard_answers["사과"][-1]["text"] == ev["text"] and len(b.heard_answers["사과"]) == n_before + 1
    assert (b.pending_utterance or {}).get("word") == "사과"
    print("taught when it said it did not know ok", flush=True)

    # 13) real files: only inside the allowed folder, read only, nothing written
    root = pathlib.Path(td) / "허락"; (root / "속").mkdir(parents=True)
    (root / "메모.txt").write_text("사과는 과일이다.", encoding="utf-8")
    (root / "속" / "그림.png").write_bytes(b"\x89PNG")
    outside = pathlib.Path(td) / "밖"; outside.mkdir(); (outside / "비밀.txt").write_text("비밀", encoding="utf-8")
    snap = lambda: sorted((str(p), p.read_bytes()) for p in pathlib.Path(td).rglob("*") if p.is_file()
                          and p.suffix in (".txt", ".png"))
    before_files = snap()
    rf = cw.RealFiles([str(root)])
    assert rf.list("") == ["허락"] and rf.read("허락/메모.txt") == "사과는 과일이다."
    assert rf.read("허락/속/그림.png") == ""
    for bad in ("허락/../밖/비밀.txt", "허락/../밖", "밖/비밀.txt", "../밖/비밀.txt"):
        assert rf.read(bad) is None and rf.list(bad) is None, bad
    assert not rf.is_program("허락/메모.txt") and rf.run("허락/메모.txt", 0, random) is None
    assert rf.find("메모") == ["허락/메모.txt"] and rf.find("비밀") == [], "file search must stay inside the allowed folder"
    try:                                   # a shortcut (symlink) inside the allowed folder must not lead outside
        import os
        os.symlink(str(outside / "비밀.txt"), str(root / "링크.txt"))
        assert rf.read("허락/링크.txt") is None, "symlink escaped the allowed folder"
        os.unlink(str(root / "링크.txt"))
    except (OSError, NotImplementedError):
        pass
    w = cw.ComputerWorld(cw.RealSource(fetch=fetch, seed_titles=["사과"]), person=cw.RealPerson(), seed=1, files=rf)
    go(cw.FILES_LINK); go("허락"); go("메모.txt")
    assert w.screen.kind == "file" and w.screen.text == "사과는 과일이다."
    w.step("run"); assert w.screen.kind == "file"
    assert snap() == before_files, "files changed"
    print("real files (allowed folder only) ok", flush=True)

    # 14) on the real PC a program runs only when a person asked for it
    orig_real = cw.RealSource
    cw.RealSource = lambda seed_titles=(): orig_real(fetch=fetch, seed_titles=seed_titles)
    try:
        baby.set_setting("internet", True)
        env = c._active_world()
        assert env.source.kind == "internet"
        old_goal = c.current_goal
        c.current_goal = {"word": "메모장", "from": "human"}
        assert env.run_guard("프로그램/메모장.exe")
        assert not env.run_guard("프로그램/계산기.exe")
        c.current_goal = {"word": "메모장", "from": "curiosity"}
        assert not env.run_guard("프로그램/메모장.exe")
        c.current_goal = {}
        assert not env.run_guard("프로그램/메모장.exe")
        c.current_goal = old_goal
        # asking a real person: the answer comes later from the screen, not as "몰라"
        env.focus = "사과"; env.ask_text = "사과가 뭐야"; c._asked_frame = "_ ~가 뭐야"
        env.step("ask"); c._after_computer_step(env, "ask")
        assert [q["word"] for q in c.questions_for_person()] == ["사과"]
        assert all(a.get("text") is not None for a in c.heard_answers.get("사과", []))
        before = list(c._language()[1].ask_values["_ ~가 뭐야"])
        r = c.answer_question("사과", "빨갛고 둥근 과일이야")
        assert r["applied"] and c.heard_answers["사과"][-1]["from"] == "human" and not c.questions_for_person()
        assert c._language()[1].ask_values["_ ~가 뭐야"][0] == before[0] + 1
        env.focus = "과일"; env.ask_text = "과일"; c._asked_frame = None
        env.step("ask"); c._after_computer_step(env, "ask")
        assert c.answer_question("과일", understood=False)["understood"] is False
        assert c.answer_question("없던말")["applied"] is False
        print("asking a real person ok", flush=True)
    finally:
        cw.RealSource = orig_real
        baby.set_setting("internet", False)
    assert c._active_world().source.kind == "simulation"
    print("run only on request ok", flush=True)

    # 15) meaning learned from what it read and heard
    title = max(b.read_pages, key=lambda k: b.read_pages[k].get("times", 0))
    mm = b.meaning_of(title)
    assert mm["읽은 설명"] == b.read_pages[title]["text"] and mm["출처"] == b.read_pages[title]["source"]
    assert mm["읽은 횟수"] >= 1 and mm["기억 속 순간"] >= 1
    assert all(isinstance(mm[k], list) for k in ("함께 나온 말", "넓은 말 후보", "비슷한 말", "들은 말"))
    none = b.meaning_of("한번도없던말")
    assert none["읽은 설명"] is None and none["읽은 횟수"] == 0 and none["기억 속 순간"] == 0
    print("meaning of", title, "related", mm["함께 나온 말"][:3], flush=True)

    # 16) speaking: sentences and questions come from what it learned
    s = b.compose_sentence(title)
    assert s is None or (isinstance(s, str) and s.strip())
    asked_words = ("찾아줘", "보여줘", "열어줘", "어디", "실행해줘", "켜줘")   # people's request words
    for t in sorted(b.read_pages)[:6]:
        made = b.compose_sentence(t) or ""
        assert not any(x in made for x in asked_words), ("request phrasing in a description", t, made)
    f_ = b._language()[1]
    m_ = b._language()[0]
    if not b._usable_question_frames():
        # 묻는 말투는 사람이 물음꼴로 한 말을 되풀이해 들은 뒤에야 쓴다(진행기록 135): 400걸음 안에 그만큼 못 들었을 수
        # 있다 — 사람이 '알아?' 하고 묻는 걸 두 번 듣게 한다.
        for w_ in (title, next((t for t in sorted(b.read_pages) if t != title), title)):
            segs_ = m_.segments(f"{w_} 알아?")
            f_.hear_units(segs_)
            f_.note_question(f_.frame_of(segs_, w_))
    learned = b._usable_question_frames()
    assert learned, "no question phrasing learned from people"
    q, frame = b._compose_question(title, frame=learned[0])           # 사람에게 배운 묻는 말투로 묻는 말을 만든다
    assert title in q and "_" not in q and q.endswith("?") and frame == learned[0]
    # 스스로 고를 땐 쓸 수 있는 묻는 말투 중 대답이 잘 오던 것(처음부터 넣어 두던 '낱말?'은 없음 — 진행기록 135)
    q2, frame2 = b._compose_question(title)
    assert title in q2 and frame2 in learned
    assert b._compose_question("") == (None, None)
    g = b.growth_view()
    assert {"기억", "읽은 페이지", "나이(걸음)", "말"} <= set(g) and g["읽은 페이지"] == len(b.read_pages)
    b.pending_utterance = {}
    assert b.feedback(True)["applied"] is False
    b.chat("사과 찾아줘")
    fb = b.feedback(True, "좋아")
    assert fb["applied"] and fb["good"] and not b.pending_utterance
    print("sentence", repr(s), "question", repr(q), flush=True)

    # 11) only the computer world (the legacy light/sound world was removed 2026-12-09 — 아기처럼_바꾸기_목록.txt 바)
    assert baby.set_setting("world", "legacy") is False and "world" not in baby.SETTINGS
    c.live(3)
    assert baby.OBS_SCHEMA == 4 and c.episodes[-1]["observation_schema"] == 4
    print("ROUND119_COMPUTER_WORLD_OK", flush=True)
