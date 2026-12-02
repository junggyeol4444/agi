"""잠이 줄기 시험 — 어릴수록 자주 자고, 자랄수록 한 번에 오래 깨어 있다.

  근거: 하루 잠은 신생아 14~17시간 → 어른 7~9시간으로 줄고(NSF 2015), 낮잠도 자라며 줄어 없어진다.
  (단계마다 깨어 있는 걸음 숫자는 정해 둔 값 — 연구에서 온 건 방향뿐)

  1. 단계가 오를수록 한 번에 깨어 있는 걸음이 늘어남(0단계 250 … 7단계 1500).
  2. 0단계에서는 250걸음 깨어 있으면 잠, 3단계에서는 같은 만큼 깨어 있어도 아직 안 잠.
  3. SLEEP_AFTER가 더 짧게 정해져 있으면 그걸 넘지 않음(예전 시험·설정 그대로).
  4. 엔진: 0단계 아기는 살면서 250걸음쯤에 스스로 잠(잠 기록에 그때 단계).
  5. 성장 보기 '잠'에 지금 한 번에 깨어 있는 걸음.
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(47)
        bb = baby.Baby()
        bb.live(2)
        g = bb._growth()

        # 1. 단계마다
        spans = []
        for k in range(8):
            g["stage"] = k
            spans.append(bb._awake_span())
        results.append(check(f"단계가 오를수록 한 번에 깨어 있는 걸음이 늘어남 {spans}",
                             spans[0] == 250 and spans[-1] == 1500 and all(a < b for a, b in zip(spans, spans[1:]))))

        # 2. 0단계는 250걸음에 잠, 3단계는 아직
        bb.current_goal = {}
        g["stage"] = 0
        bb.sleep_state = {"last": bb.lived - 250, "count": 0, "log": []}
        young = bb._maybe_sleep(bb.lived)
        g["stage"] = 3
        bb.sleep_state = {"last": bb.lived - 250, "count": 0, "log": []}
        older = bb._maybe_sleep(bb.lived)
        results.append(check("0단계는 250걸음 깨어 있으면 잠, 3단계는 같은 만큼이면 아직 안 잠",
                             young is not None and older is None))

        # 3. SLEEP_AFTER가 더 짧으면 그걸 따름
        bb.SLEEP_AFTER = 30
        g["stage"] = 5
        short = bb._awake_span()
        del bb.SLEEP_AFTER
        results.append(check(f"SLEEP_AFTER가 더 짧게 정해져 있으면 그걸 넘지 않음({short})", short == 30))

        # 4. 엔진
        bb.milestone_state = {}
        bb._growth()
        for attr in ("talk_rate",):
            setattr(bb._active_world().person, attr, 0.0)     # 부탁이 없게(잠을 미루지 않게) — 0단계에 머묾
        bb.sleep_state = {"last": bb.lived, "count": 0, "log": []}
        start = bb.lived
        for _ in range(270):
            bb.live_one()
            if bb.sleep_state.get("count"):
                break
        rec = (bb.sleep_state.get("log") or [{}])[-1]
        results.append(check(f"엔진: 0단계 아기는 250걸음쯤에 스스로 잠 {rec.get('깨어 있던 걸음')}걸음, 단계 {rec.get('단계')}",
                             bb.sleep_state.get("count") == 1 and 250 <= rec.get("깨어 있던 걸음", 0) <= 260
                             and rec.get("단계") == 0))

        gv = bb.growth_view()
        results.append(check("성장 보기 '잠'에 지금 한 번에 깨어 있는 걸음",
                             gv.get("잠", {}).get("한 번에 깨어 있는 걸음(단계에 따라)") == 250))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
