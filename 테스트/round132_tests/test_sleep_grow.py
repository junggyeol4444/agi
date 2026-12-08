"""잠이 줄기 시험 — 어릴수록 자주 자고, 자랄수록 한 번에 오래 깨어 있다.

  근거: 하루 잠은 신생아 14~17시간 → 어른 7~9시간으로 줄고(NSF 2015), 낮잠도 자라며 줄어 없어진다.
  (단계마다 깨어 있는 걸음 숫자는 정해 둔 값 — 연구에서 온 건 방향뿐)

  (2026-12-08 사용자: 이정표 단계 대신 나이(살아온 걸음)로 — 단계는 지켜보는 잣대로만)
  1. 나이가 들수록 한 번에 깨어 있는 걸음이 늘어남(처음 250 … 1400걸음 넘게 살면 1500). 단계와는 상관없음.
  2. 갓난 아기는 250걸음 깨어 있으면 잠, 600걸음 넘게 산 아기는 같은 만큼 깨어 있어도 아직 안 잠.
  3. SLEEP_AFTER가 더 짧게 정해져 있으면 그걸 넘지 않음(예전 시험·설정 그대로).
  4. 엔진: 갓난 아기는 살면서 250걸음쯤에 스스로 잠.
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

        # 1. 나이마다(단계와 상관없음)
        lived0 = bb.lived
        spans = []
        for k in range(8):
            bb.lived = k * 200
            spans.append(bb._awake_span())
        bb.lived = 0
        g["stage"] = 7
        young_span = bb._awake_span()                # 단계가 높아도 갓난 아기면 짧게
        results.append(check(f"나이가 들수록 한 번에 깨어 있는 걸음이 늘어남 {spans}, 단계와는 상관없음({young_span})",
                             spans[0] == 250 and spans[-1] == 1500 and all(a < b for a, b in zip(spans, spans[1:]))
                             and young_span == 250))
        g["stage"] = 0

        # 2. 갓난 아기는 250걸음에 잠, 600걸음 넘게 산 아기는 아직
        bb.current_goal = {}
        bb.lived = lived0
        bb.sleep_state = {"last": bb.lived - 250, "count": 0, "log": []}
        young = bb._maybe_sleep(bb.lived)
        bb.lived = 650
        bb.sleep_state = {"last": bb.lived - 250, "count": 0, "log": []}
        older = bb._maybe_sleep(bb.lived)
        bb.lived = lived0
        results.append(check("갓난 아기는 250걸음 깨어 있으면 잠, 600걸음 넘게 산 아기는 같은 만큼이면 아직 안 잠",
                             young is not None and older is None))

        # 3. SLEEP_AFTER가 더 짧으면 그걸 따름
        bb.SLEEP_AFTER = 30
        bb.lived = 1000
        short = bb._awake_span()
        bb.lived = lived0
        del bb.SLEEP_AFTER
        results.append(check(f"SLEEP_AFTER가 더 짧게 정해져 있으면 그걸 넘지 않음({short})", short == 30))

        # 4. 엔진
        bb.milestone_state = {}
        bb._growth()
        for attr in ("talk_rate",):
            setattr(bb._active_world().person, attr, 0.0)     # 부탁이 없게(잠을 미루지 않게) — 0단계에 머묾
        bb.sleep_state = {"last": bb.lived, "count": 0, "log": []}
        bb.AWAKE_AGE_STEP = 10 ** 6                   # 이 확인 동안은 갓난 아기 나이에 머물게
        start = bb.lived
        for _ in range(270):
            bb.live_one()
            if bb.sleep_state.get("count"):
                break
        rec = (bb.sleep_state.get("log") or [{}])[-1]
        results.append(check(f"엔진: 갓난 아기는 250걸음쯤에 스스로 잠 {rec.get('깨어 있던 걸음')}걸음",
                             bb.sleep_state.get("count") == 1 and 250 <= rec.get("깨어 있던 걸음", 0) <= 260))

        gv = bb.growth_view()
        results.append(check("성장 보기 '잠'에 지금 한 번에 깨어 있는 걸음",
                             gv.get("잠", {}).get("한 번에 깨어 있는 걸음(나이에 따라)") == 250))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
