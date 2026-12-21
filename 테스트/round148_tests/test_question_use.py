"""Round 148: 여러 낱말 물음을 쓰는 때와 고르는 법(진행기록 132).

  1. 말해 본 낱말이 50개 아래면 물음꼴로 들은 틀이 있어도 낱말만 올려 묻기만, 50개가 되면 물음 틀도 씀
  2. 물음 틀은 들은 만큼 자주 고르고(6:2:1), 써 봤을 때 대답이 안 오던 틀은 덜 고름
  3. 가짜 부모: 해 달라는 말을 물음꼴로 한 것('사전 켜 줄래?')은 알려 달라는 물음으로 안 들음 — '사전이 뭐야?'·'사전?'·
     '사전 어디 있어?'는 알아들음
"""
import random

import computer_world as cw
import language_learning as ll


def check(name, cond):
    print(("통과 " if cond else "실패 ") + name, flush=True)
    return bool(cond)


def learner(seed=1):
    f = ll.FrameLearner(random.Random(seed))
    for fr, n in (("_ ~는 뭐야", 6), ("_ 알아", 2), ("_ 켜 줄래 _ ~는 프로그램이야", 3)):
        for _ in range(n):
            f.note_question(fr)
    return f


def share(f, fr, n=600):
    picks = [f.choose_question() for _ in range(n)]
    return picks.count(fr) / n


def part_gate():
    f = learner()
    for i in range(10):
        f.produced[f"낱말{i}"] += 1
    before = f.question_frames()
    only_word = all(f.choose_question() == ll.WORD_Q for _ in range(50))
    for i in range(10, ll.VOCAB_FOR_COMBINING):
        f.produced[f"낱말{i}"] += 1
    after = sorted(f.question_frames())
    return [check(f"말해 본 낱말 10개: 물음 틀 {before}·낱말만 올려 묻기만({only_word}) — 50개: {after}",
                  before == [] and only_word and after == sorted(["_ 알아", "_ ~는 뭐야"]))]


def part_choose():
    f = learner(2)
    for i in range(ll.VOCAB_FOR_COMBINING):
        f.produced[f"낱말{i}"] += 1
    a = share(f, "_ ~는 뭐야")
    f.ask_values["_ ~는 뭐야"] = [1.0, 12.0]                # 써 봤는데 대답이 안 옴(열두 번)
    b = share(f, "_ ~는 뭐야")
    return [check(f"많이 들은 '_ ~는 뭐야'를 {a:.0%} 고름(6:2:1이면 67%) — 대답이 안 오던 뒤엔 {b:.0%}",
                  0.5 < a < 0.8 and b < 0.25)]


def part_parent():
    cases = {"사전 켜 줄래?": False, "사전 눌러 볼래?": False, "사전이 뭐야?": True, "사전?": True,
             "사전 어디 있어?": True, "사전 알아?": True, "이건 사전이야": False}
    got = {t: cw._understands_question(t, "사전") for t in cases}
    p = cw.SimPerson.__new__(cw.SimPerson)
    same = all(p.understands(t, "사전") == v for t, v in cases.items())
    return [check(f"가짜 부모가 알려 달라는 물음으로 듣는 것 {[t for t, v in got.items() if v]}", got == cases and same)]


def main():
    results = part_gate() + part_choose() + part_parent()
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
