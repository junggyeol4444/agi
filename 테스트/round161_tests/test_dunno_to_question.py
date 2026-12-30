"""'몰라'는 물음에 하는 대답 시험(진행기록 161).

  1. '몰라'를 되풀이해 들어 말할 수 있어도, 들은 말이 물음(끝이 올라감)일 때만 '몰라'로 대답할 수 있음 — 설명하는 말엔 아님.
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
        random.seed(61)
        bb = baby.Baby()
        bb.live(3)
        m, f = bb._language()
        f.heard_units["몰라"] = 10                       # '몰라'를 되풀이해 들음(말할 수 있음)
        asked = ll.SAY_DUNNO in bb._responses_for("사과", "_ ~는 뭐야", "사과는 뭐야?")
        told = ll.SAY_DUNNO in bb._responses_for("사과", "_ ~는 빨갛고 둥근 과일이야", "사과는 빨갛고 둥근 과일이야.")
        results.append(check(f"물음엔 '몰라'로 대답할 수 있음({asked}), 설명하는 말엔 아님({not told})", asked and not told))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
