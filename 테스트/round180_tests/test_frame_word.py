"""물음 틀의 빈자리엔 그 틀의 낱말 자신을 넣지 않음 시험(진행기록 180).

  'X이 뭐야?'(틀 '_ ~이 뭐 ~야')를 물음꼴로 여러 번 들은 아기:
  1. '사과'로는 물을 수 있음(그 틀로), '뭐'로는 못 함 — 179까지는 "뭐이 뭐야?".
  2. 들은 말에 할 반응: '뭐'에 눈길이 갔으면 물음(말:물음)은 없음, '사과'면 있음.
"""
import pathlib
import random
import tempfile

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


def main():
    results = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(80)
        bb = baby.Baby()
        bb.live(3)
        m, f = bb._language()
        m.add_names(["사과", "뭐"])
        f.asked_heard["_ ~이 뭐 ~야"] = 3
        f.heard_units.update({"~이": 5, "뭐": 5, "~야": 5, "사과": 5})
        usable = bb._usable_question_frames()
        q1, _ = bb._compose_question("사과")
        q2, _ = bb._compose_question("뭐")
        results.append(check(f"쓸 수 있는 틀 {usable}: '사과' → {q1!r}, '뭐' → {q2!r}",
                             "_ ~이 뭐 ~야" in usable and bool(q1) and q1.startswith("사과") and not q2))
        r1 = bb._responses_for("뭐", "_ ~가 보이 ~네", "뭐가 보이네")
        r2 = bb._responses_for("사과", "_ ~가 보이 ~네", "사과가 보이네")
        results.append(check(f"'뭐'에 대한 반응에 물음 {ll.SAY_ASK in r1} / '사과'엔 {ll.SAY_ASK in r2}",
                             ll.SAY_ASK not in r1 and ll.SAY_ASK in r2))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
