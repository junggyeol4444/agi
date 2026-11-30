"""꺼내 보기(recall_practice.py) 시험.

  1. 시간이 지나면 기억이 흐려진다(남은 정도가 줄어듦).
  2. 꺼내기에 성공하면 다시 읽기보다 훨씬 세진다(시험 효과). 흐릿할 때 꺼낼수록 더.
  3. 못 꺼내면 약해진다.
  4. 성공할수록 꺼내 보는 간격이 저절로 벌어진다(띄엄띄엄 복습).
  5. 엔진: 처음 읽으면 기억 세기 시작, 흐려진 것을 떠올려 보고, 못 떠올리면 다시 읽으러 가서 읽는다. 저장 후에도 그대로.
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
    TRUTH = ["바다", "포유류", "숨", "새끼", "젖"]
    m = rp.RecallPractice(random.Random(1))
    m.learned("고래", 0)
    results.append(check("시간이 지나면 흐려짐", m.retention("고래", 0) == 1.0
                         and m.retention("고래", 30) > m.retention("고래", 90) > m.retention("고래", 300)))

    a = rp.RecallPractice(random.Random(2))
    a.learned("고래", 0)
    a.reread("고래", 10)
    for seed in range(50):                          # 꺼내기에 성공한 경우와 비교
        b = rp.RecallPractice(random.Random(seed))
        b.learned("고래", 0)
        r = b.attempt("고래", TRUTH, TRUTH, 10)
        if r["ok"]:
            break
    results.append(check("꺼내기 성공은 다시 읽기보다 훨씬 세짐", r["ok"] and b.items["고래"]["S"] > 1.5 * a.items["고래"]["S"]))

    c, d = rp.RecallPractice(random.Random(3)), rp.RecallPractice(random.Random(3))
    for x in (c, d):
        x.learned("고래", 0)
    c.items["고래"]["S"] = 1000.0
    d.items["고래"]["S"] = 1000.0
    c.attempt("고래", TRUTH, TRUTH, 10)             # 아직 또렷할 때
    d.rng = random.Random(0)
    while True:                                     # 흐릿할 때 애써 꺼냄(성공할 때까지 다른 날)
        d.items["고래"]["last"] = 0
        rr = d.attempt("고래", TRUTH, TRUTH, 400)
        if rr["ok"]:
            break
        d.items["고래"]["S"] = 1000.0
    results.append(check("흐릿할 때 꺼낼수록 더 세짐", d.items["고래"]["S"] > c.items["고래"]["S"]))

    e = rp.RecallPractice(random.Random(4))
    e.learned("고래", 0)
    before = e.items["고래"]["S"]
    r = e.attempt("고래", [], TRUTH, 200)            # 아무것도 못 꺼냄
    results.append(check("못 꺼내면 약해짐", not r["ok"] and e.items["고래"]["S"] < before and r["missed"]))

    f = rp.RecallPractice(random.Random(5))
    f.learned("고래", 0)
    t, gaps = 0, []
    for _ in range(400):
        t += 1
        if f.due(t):
            r = f.attempt("고래", TRUTH, TRUTH, t)
            if r["ok"]:
                gaps.append(r["gap"])
        if len(gaps) >= 4:
            break
    results.append(check("성공할수록 간격이 벌어짐(띄엄띄엄 복습)", len(gaps) >= 3 and gaps == sorted(gaps) and gaps[-1] > gaps[0]))
    g = rp.RecallPractice()
    g.restore(f.snapshot())
    results.append(check("저장·되살리기", g.items == f.items))

    # 엔진
    import baby
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(11)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        text = "고래는 바다에 사는 포유류이다. 새끼를 낳고 젖을 먹인다. 숨을 쉬러 물 위로 올라온다."
        src = env.source
        src.entries["고래"] = {"definition": text, "category": None}
        src.vocab.add("고래")
        src._pages["고래"] = (cw.split_words(text), set())
        src._index.setdefault("고래", set()).add("고래")
        env.step("search", query="고래")
        bb._after_computer_step(env, "search")
        env.focus = "고래"
        env.step("follow")
        bb._after_computer_step(env, "follow")
        results.append(check("엔진: 처음 읽으면 기억 세기 시작", "고래" in bb._recall().items
                             and bb._recall().items["고래"]["reads"] == 1))
        rc = bb._recall()
        rc.items["고래"]["last"] = bb.lived - 10 ** 5          # 아주 오래전에 읽은 것처럼(다 잊음)
        bb.RECALL_PROB = 1.0
        bb.current_goal = {}
        baby.SELF_GOAL_PROB = 0.0
        baby.REVISIT_PROB = 0.0
        bb.HYPO_TEST_PROB = 0.0
        bb.IMITATE_PROB = 0.0
        r = bb._practice_recall(bb.lived)
        results.append(check("엔진: 흐려진 것을 떠올려 보고, 못 떠올리면 다시 읽으러 감", r is not None and not r["ok"]
                             and bb.current_goal.get("word") == "고래" and bb.current_goal.get("from") == "recall"))
        bb.RECALL_PROB = 0.0
        for _ in range(60):
            bb.live(10)
            if bb._recall().items["고래"]["reads"] >= 2:
                break
        results.append(check("엔진: 다시 읽어서 기억이 다시 세짐", bb._recall().items["고래"]["reads"] >= 2
                             and bb._recall().retention("고래", bb.lived) > 0.5))
        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        results.append(check("엔진: 저장 후에도 그대로, 성장 보기에 '꺼내 보기'", c2._recall().items == bb._recall().items
                             and "꺼내 보기" in c2.growth_view()))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
