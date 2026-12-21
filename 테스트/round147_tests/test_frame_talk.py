"""Round 147: 들은 틀로 말하기(진행기록 131) — 사람 말에서 자주 들은 짧은 틀에 낱말을 넣어 스스로 말함.

  1. 물음꼴이 아니게 들은 짧은 틀(빈자리 하나, 그 밖의 말 하나나 둘)만 쓰고, 많이 들은 틀일수록 자주 고름
  2. 들은 횟수·말해 본 낱말은 기억에 남음
  3. 들은 말에 반응할 때 말해 본 낱말이 50개 아래면 못 고르고, 50개가 되면 고를 수 있음 — '이건 _야' 틀로 '이건 시계야'.
     스스로 말 걸 때(묻는 자리)는 고르지 않음
"""
import pathlib
import random
import tempfile

import baby
import language_learning as ll


def check(name, cond):
    print(("통과 " if cond else "실패 ") + name, flush=True)
    return bool(cond)


def part_frames():
    out = []
    f = ll.FrameLearner(random.Random(3))
    for fr, n in (("이건 _ ~야", 3), ("_ 켜 봐", 1), ("_ 화면으로 가 봐", 5), ("_ 켜 봐 _ ~는 프로그램이야", 4),
                  ("_ ~네", 6), ("_", 2)):
        for _ in range(n):
            f.note_statement(fr)
    f.note_question("_ ~는 뭐야")
    frames = f.statement_frames()
    picks = [f.choose_statement_frame() for _ in range(400)]
    share = picks.count("이건 _ ~야") / len(picks)
    out.append(check(f"짧은 틀만 {frames}, 많이 들은 '이건 _ ~야'를 {share:.0%} 고름(3:1)",
                     frames == {"이건 _ ~야": 3, "_ 켜 봐": 1} and 0.6 < share < 0.9))
    f.produced["사과"] += 2
    g = ll.FrameLearner(random.Random(4))
    g.restore(f.snapshot())
    out.append(check("기억에 남음(들은 횟수·말해 본 낱말)", g.stated_heard == f.stated_heard and g.produced == f.produced))
    return out


def part_baby():
    out = []
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(7)
        b = baby.Baby()
        b.live(3)
        _, f = b._language()
        f.stated_heard.clear()
        f.note_statement("이건 _ ~야")
        seen = []
        orig = f.choose

        def spy(frame, allowed=ll.OPTIONS):
            seen.append(list(allowed))
            return orig(frame, allowed=allowed)

        f.choose = spy
        f.produced.clear()
        for i in range(10):
            f.produced[f"낱말{i}"] += 1
        before = ll.SAY_FRAME in b._responses_for("시계", "_ 시계 ~야")
        for i in range(10, ll.VOCAB_FOR_COMBINING):
            f.produced[f"낱말{i}"] += 1
        after = ll.SAY_FRAME in b._responses_for("시계", "_ 시계 ~야")
        b._speak_self("시계")
        self_talk = ll.SAY_FRAME in seen[-1]
        f.choose = orig
        text, _ = b._say_content(ll.SAY_FRAME, "시계")
        out.append(check(f"말해 본 낱말 10개: 틀로 말하기 {before}, 50개: {after} — '{text}', 스스로 말 걸 때 {self_talk}",
                         not before and after and text == "이건 시계야" and not self_talk))
    return out


def main():
    results = part_frames() + part_baby()
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
