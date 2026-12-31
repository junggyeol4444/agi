"""한 번 깨어 있는 길이는 깬 때의 나이로 시험(진행기록 172).

  1. 350걸음에 깬 아기는 그 나이에 맞는 만큼(350걸음) 깨어 있다가 700걸음에 잠(171까지는 깨어 있는 동안 나이가 같이 늘어
     700걸음엔 700걸음을 깨어 있어야 해서 안 잠 — 1850걸음에야 잠).
  2. 1400걸음 넘게 살고 깬 아기는 1500걸음 깨어 있음(같은 만큼 깨어 있어도 1000걸음이면 아직 안 잠).
  3. 처음 살기 시작한 아기의 첫 잠은 250걸음(132 그대로).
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
        random.seed(72)
        bb = baby.Baby()
        bb.live(2)
        bb.current_goal = {}
        lived0 = bb.lived

        bb.lived = 700
        bb.sleep_state = {"last": 350, "count": 1, "log": []}
        at700 = bb._maybe_sleep(700)
        results.append(check(f"350걸음에 깬 아기는 700걸음에 잠: {bool(at700)}", at700 is not None))

        bb.lived = 2400
        bb.sleep_state = {"last": 1400, "count": 2, "log": []}
        early = bb._maybe_sleep(2400)
        bb.lived = 2900
        bb.sleep_state = {"last": 1400, "count": 2, "log": []}
        late = bb._maybe_sleep(2900)
        results.append(check(f"1400걸음에 깬 아기는 1500걸음 깨어 있음(1000걸음엔 아직 {early is None}, 1500걸음엔 잠 {late is not None})",
                             early is None and late is not None))

        bb.lived = lived0
        bb.sleep_state = {"last": lived0, "count": 0, "log": []}
        first = [bb._maybe_sleep(lived0 + k) for k in (249, 250)]
        results.append(check(f"첫 잠은 250걸음({first[0] is None} → {first[1] is not None})",
                             first[0] is None and first[1] is not None))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
