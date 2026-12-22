"""마음(감정)이 기억을 세게 하는지 시험 (recall_practice.feel, baby._feel).

  사람: 마음이 크게 움직이면(칭찬·꾸중, 놀람, '아하') 바로 전에 겪은 것까지 더 오래 기억한다.
  가까운 일일수록 더. 그렇게 표시된 기억은 잠에서도 더 굳는다(McGaugh 2004, 행동 꼬리표 Moncada & Viola 2007).

  1. 마음이 움직이면 바로 전에 익힌 것이 더 세짐, 가까울수록 더, 더 크게 움직이면 더.
  2. 오래전에 익힌 것·그 뒤에 익힌 것은 그대로.
  3. 같은 일에 마음이 여러 번 움직여도 가장 큰 것 하나만(겹쳐서 끝없이 커지지 않음).
  4. 잠: 이번에 깨어 있는 동안 마음이 움직였던 기억이 더 굳음. 지난번 일의 표시로는 더 굳지 않음.
  5. 저장·되살리기, 보기.
  6. 엔진: 사람이 찾아 달란 것을 찾아서 칭찬받으면 그 페이지를 혼자 읽은 페이지보다 더 세게 기억.
     놀람에도 마음이 움직임. 알려 줌엔 안 움직임(2026-12-22부터 — 진행기록 139). 저장 후에도 그대로, 성장 보기에
     '마음이 움직인 일'.
"""
import pathlib
import random
import tempfile

import recall_practice as rp


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    S0 = rp.START_STRENGTH

    m = rp.RecallPractice(random.Random(1))
    m.learned("고래", 10)
    m.learned("상어", 14)
    m.learned("문어", 0)          # 오래전
    m.feel(15, 0.8, "칭찬")
    m.learned("오징어", 20)       # 그 뒤
    ratio_far = m.items["고래"]["S"] / S0
    ratio_near = m.items["상어"]["S"] / S0
    results.append(check("마음이 움직이면 바로 전에 익힌 것이 더 세짐, 가까울수록 더",
                         ratio_near > ratio_far > 1.0))
    results.append(check("오래전에 익힌 것·그 뒤에 익힌 것은 그대로",
                         m.items["문어"]["S"] == S0 and m.items["오징어"]["S"] == S0
                         and m.items["문어"].get("emo", 0.0) == 0.0))

    a, b = rp.RecallPractice(), rp.RecallPractice()
    a.learned("고래", 10)
    b.learned("고래", 10)
    a.feel(10, 0.3)
    b.feel(10, 0.9)
    results.append(check("더 크게 움직이면 더 세짐", b.items["고래"]["S"] > a.items["고래"]["S"] > S0))

    c = rp.RecallPractice()
    c.learned("고래", 10)
    c.feel(10, 0.5)
    after_one = c.items["고래"]["S"]
    c.feel(11, 0.5)              # 같은 일, 더 작게(조금 지난 뒤) → 그대로
    same = c.items["고래"]["S"] == after_one
    c.feel(10, 0.9)              # 더 크게 → 가장 큰 것만큼만
    results.append(check("같은 일엔 가장 크게 움직인 마음 하나만(겹쳐 커지지 않음)",
                         same and abs(c.items["고래"]["S"] - S0 * 1.9) < 1e-6))

    d = rp.RecallPractice()
    d.learned("고래", 100)
    d.feel(100, 0.9, "놀람")
    d.learned("상어", 100)                                    # 마음이 움직인 뒤에 익힘(표시 없음)
    d.items["고래"]["S"] = d.items["상어"]["S"] = 80.0        # 세기는 같게 맞추고 표시만 다르게
    d.consolidate(50, 120)
    results.append(check("잠: 이번에 마음이 움직였던 기억이 더 굳음", d.items["고래"]["S"] > d.items["상어"]["S"]))

    e = rp.RecallPractice()
    for w in ("고래", "상어"):
        e.learned(w, 10)
    e.feel(10, 0.9, "놀람")
    for w in ("고래", "상어"):
        e.items[w]["S"] = 80.0
        e.reread(w, 100)                                          # 다시 읽음(마음은 그대로)
    e.consolidate(50, 120)
    results.append(check("잠: 지난번 일의 표시로는 더 굳지 않음", e.items["고래"]["S"] == e.items["상어"]["S"]))

    f = rp.RecallPractice()
    f.restore(d.snapshot())
    v = d.view(120)
    results.append(check("저장·되살리기, 보기에 '마음이 움직였던 기억'", f.items == d.items
                         and [r["말"] for r in v["마음이 움직였던 기억"]] == ["고래"]))

    # 엔진
    import baby
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(11)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        src = env.source

        def add(word, text):
            src.entries[word] = {"definition": text, "category": None}
            src.vocab.add(word)
            src._pages[word] = (cw.split_words(text), set())
            src._index.setdefault(word, set()).add(word)

        def read(word):
            env.step("search", query=word)
            bb._after_computer_step(env, "search")
            env.focus = word
            env.step("follow")
            bb._after_computer_step(env, "follow")

        add("고래", "고래는 바다에 사는 포유류이다. 새끼를 낳고 젖을 먹인다.")
        add("상어", "상어는 바다에 사는 물고기이다. 이빨이 여러 줄로 난다.")
        add("문어", "문어는 다리가 여덟 개인 연체동물이다. 먹물을 뿜는다.")
        add("해파리", "해파리는 몸이 말랑하고 촉수로 먹이를 잡는다.")
        rc = bb._recall()
        bb.lived += 30                                 # 처음 몇 걸음 동안 사람이 한 말과 떨어뜨림(사람과 함께 배우기와 섞이지 않게)
        bb.current_goal, bb.pending_utterance = {}, {}
        read("고래")                                   # 아무도 없을 때 혼자 읽음
        bb.lived += 30                                 # 한참 뒤
        env.person.pending = {"intent": "request", "word": "상어", "age": 0}
        read("상어")                                   # 사람이 찾아 달란 것을 찾음 → 칭찬
        sa, go = rc.items.get("상어", {}), rc.items.get("고래", {})
        log = (bb.emotion_state or {}).get("log", [])
        results.append(check("엔진: 칭찬받은 페이지를 혼자 읽은 페이지보다 더 세게 기억",
                             sa.get("S", 0) > 1.5 * go.get("S", 1e9) and sa.get("emo", 0) >= 0.7
                             and go.get("emo", 0) == 0.0
                             and any(r["왜"] == "칭찬" and "상어" in r["더 세게 기억한 것"] for r in log)))

        bb.lived += 30
        read("문어")
        forecast = {"alternatives": [{"weight": 0.9, "signal": ("새것",)}]}
        bb._notice_surprise(env, "follow", forecast, 0.0, ("같음",), None)
        mu = rc.items.get("문어", {})
        results.append(check("엔진: 놀라면 바로 전에 읽은 것이 더 세짐", mu.get("emo", 0) >= 0.8
                             and mu.get("emo_why") == "놀람" and mu.get("S", 0) > 1.5 * go.get("S", 1e9)))

        bb.lived += 30
        read("해파리")
        bb._hear_utterance("해파리는 촉수로 먹이를 잡는다.", "simulation", env)   # 알려 주는 말(그냥 사람 말로 들음 — 진행기록 142)
        hp = rc.items.get("해파리", {})
        # (전엔 사람이 알려 주면 0.4만큼 마음이 움직였다. 알려 주는 건 타고난 신호가 아니라서 뺌 — 진행기록 139.
        #  마음은 칭찬·'아니야'와 놀람에만 움직이고, 사람과 함께 익힌 건 _social_boost로 더 세게 기억함)
        results.append(check("엔진: 사람이 알려 줘도 마음은 안 움직임(칭찬·놀람만)",
                             hp.get("emo", 0) == 0.0 and not any(r["왜"] == "사람이 알려 줌" for r in
                                                              (bb.emotion_state or {}).get("log", []))))

        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        gv = c2.growth_view()
        results.append(check("엔진: 저장 후에도 그대로, 성장 보기에 '마음이 움직인 일'",
                             c2._recall().items == rc.items and c2.emotion_state == bb.emotion_state
                             and "마음이 움직인 일" in str(gv)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
