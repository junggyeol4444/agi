"""이긴 건 또 하기 시험 — 맞았던 반응은 또 하고, 틀렸을 때만 겪은 만큼 골라 본다.

  근거: 아이는 맞았던 생각은 그대로 두고 틀렸을 때만 다른 걸 골라 본다(win-stay, lose-sample — Bonawitz 외 2014).
  전에는 '찾아 줘'에 찾기가 여러 번 맞았어도 해 본 적 없는 '말로 대답'을 가끔 골라 봤고(부탁 267번 중 16번),
  찾다가 시간이 다 돼 사람이 그만둔 것도 '찾기를 고른 게 틀렸다'로 배웠다.

  1. 그 말투에서 마지막으로 한 찾기가 맞았으면 200번 다 찾기(전 방식은 같은 셈으로도 가끔 다른 걸 고름).
  2. 마지막 게 틀렸으면 겪은 만큼 골라 봄(다른 것도 나옴).
  3. 저장했다 다시 켜도 그대로, 예전 기억(마지막 것 없음)은 겪은 기록에서 찾아 채움.
  (4. 찾다가 못 끝낸 것을 따로 보던 규칙은 2026-12-08에 뺌 — 아기처럼_바꾸기_목록.txt 나)
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    import language_learning as ll

    # 1. 이긴 건 또 함
    f = ll.FrameLearner(random.Random(5))
    frame = "_ 파일 열어줘"
    for _ in range(4):
        f.update(frame, "찾아보기", True, 1)
    picks = [f.choose(frame) for _ in range(200)]
    old = ll.FrameLearner(random.Random(5))
    old.values[frame] = {o: list(v) for o, v in f.values[frame].items()}
    old_picks = []
    for _ in range(200):
        c = old._counts(frame)
        s = {o: old.rng.betavariate(c[o][0], c[o][1]) for o in ll.OPTIONS}
        old_picks.append(max(s, key=s.get))
    results.append(check(f"마지막 찾기가 맞았으면 200번 다 찾기({picks.count('find')}), "
                         f"전 방식(같은 셈)은 다른 것도 고름({200 - old_picks.count('find')}번)",
                         picks.count("찾아보기") == 200 and old_picks.count("찾아보기") < 200))

    # 2. 진 뒤엔 골라 봄
    f.update(frame, "찾아보기", False, 2)
    after_loss = [f.choose(frame) for _ in range(200)]
    results.append(check(f"마지막 게 틀렸으면 겪은 만큼 골라 봄(찾기 {after_loss.count('find')}, "
                         f"다른 것 {200 - after_loss.count('find')})",
                         0 < after_loss.count("찾아보기") < 200))

    # 3. 저장·다시 켜기
    f.update(frame, "찾아보기", True, 3)
    g = ll.FrameLearner(random.Random(1))
    g.restore(f.snapshot())
    snap = f.snapshot()
    snap.pop("last")
    h = ll.FrameLearner(random.Random(1))
    h.restore(snap)
    results.append(check(f"다시 켜도 그대로 {g.last.get(frame)}, 예전 기억은 기록에서 채움 {h.last.get(frame)}",
                         g.last.get(frame) == ["찾아보기", True] and h.last.get(frame) == ["찾아보기", True]))

    # 4. 엔진: 찾다가 못 끝냄
    import baby
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
