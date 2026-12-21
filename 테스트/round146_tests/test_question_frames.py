"""Round 146: 물음 틀은 들은 물음에서만(진행기록 130, 132에서 고침).

  1. 말해 줘서 좋아했던 틀이라도 물음꼴('?')로 들은 적 없으면 물음 틀이 아님 — 물음으로 한 번 들으면 물음 틀(132부터는
     말해 줘서 좋아했는지는 안 봄, 말해 본 낱말이 50개가 된 뒤부터)
  2. 물음꼴로 들은 횟수는 기억에 남고(snapshot/restore), 같은 소리를 새로 나눠 들으면 새 틀로 옮겨 감
  3. 아기가 '사과는 뭐야?'를 들으면 그 틀이 물음꼴로 들은 틀이 되고, '이건 사과야'는 아님
"""
import pathlib
import random
import tempfile

import baby
import language_learning as ll


def check(name, cond):
    print(("통과 " if cond else "실패 ") + name, flush=True)
    return bool(cond)


def liked_telling(f, frame):
    f.values[frame][ll.SAY_READ] = [3.0, 1.0]           # 말해 줬을 때 좋아함(두 번)


def part_learner():
    out = []
    f = ll.FrameLearner(random.Random(1))
    for i in range(ll.VOCAB_FOR_COMBINING):
        f.produced[f"낱말{i}"] += 1                       # 말해 본 낱말 50개(여러 낱말 물음을 쓸 수 있는 때)
    label, ask = "이건 _ ~야", "_ ~는 뭐야"
    liked_telling(f, label)
    before = set(f.question_frames())
    f.note_question(ask)
    after = set(f.question_frames())
    out.append(check(f"물음꼴로 들은 적 없으면 물음 틀 아님({sorted(before)}) — '{ask}'를 물음으로 들은 뒤 {sorted(after)}",
                     not before and after == {ask}))
    g = ll.FrameLearner(random.Random(2))
    g.restore(f.snapshot())
    kept = g.asked_heard.get(ask) == 1 and set(g.question_frames()) == {ask}
    f.note_question("_ 뭐야")
    f._carry("_ 뭐야", "_ ~는 뭐야")
    moved = f.asked_heard.get("_ ~는 뭐야") == 2 and "_ 뭐야" not in f.asked_heard
    out.append(check(f"기억에 남음({kept}), 새로 나눠 들은 틀로 옮겨 감({moved})", kept and moved))
    return out


def part_baby():
    out = []
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(5)
        b = baby.Baby()
        b.live(3)
        env = b._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        _, f = b._language()
        f.asked_heard.clear()
        b._hear_utterance("사과는 뭐야?", "simulation", env)
        q = dict(f.asked_heard)
        b._hear_utterance("이건 사과야", "simulation", env)
        same = dict(f.asked_heard) == q
        out.append(check(f"'사과는 뭐야?'를 들으면 물음꼴로 들은 틀 {q}, '이건 사과야'는 아님({same})",
                         sum(q.values()) == 1 and same))
    return out


def main():
    results = part_learner() + part_baby()
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
