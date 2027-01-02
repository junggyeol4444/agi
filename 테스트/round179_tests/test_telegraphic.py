"""입으로 낼 때 바탕으로 들리는 낱말은 빠짐 시험(진행기록 179).

  '사람'·'생각'·'수'를 모두 말해 본 아기, '수'는 40 이야기에서 들음('사람'·'생각'은 셋):
  1. 기억한 말 '사람 생각 수'를 입으로 내면 '사람 생각'(178까지는 '사람 생각 수').
  2. 빠진 자리에서 끊기지 않음: 내 말 '사람'에서 한 군데 바꿔 꺼내 할 때 '사람 수 생각' → '사람 생각'(178까지는 '사람 수').
  3. 지금 배우는 그 낱말이면 그대로: '수'에 대해 '수 생각' → '수'가 남음.
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


def main():
    results = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(79)
        bb = baby.Baby()
        bb.live(3)
        m, fl = bb._language()
        if not hasattr(fl, "heard_in"):
            fl.heard_in = {}
        for w_, n_ in {"수": 40, "사람": 3, "생각": 3}.items():
            fl.heard_in.setdefault(w_, set()).update(f"이야기{i}" for i in range(n_))
        bb._said_units().update(["사람", "생각", "수"])
        a = bb._reproduce("사람 생각 수", "사람")
        results.append(check(f"'사람 생각 수' → {a!r}", a == "사람 생각"))
        bb.own_units, bb.own_said_max = {}, 0
        bb._note_said("사람", own=True)
        b = bb._reproduce("사람 수 생각", "사람", own=True)
        results.append(check(f"내 말 '사람'에서 꺼내 '사람 수 생각' → {b!r} (끊기지 않음)", b == "사람 생각"))
        c = bb._reproduce("수 생각", "수")
        results.append(check(f"'수'에 대해 '수 생각' → {c!r}", bool(c) and c.split()[0] == "수"))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
