"""혼자 서지 못하는 줄기는 붙은 끝부분과 함께 시험(진행기록 166).

  1. 사람 말에서 '있'을 여러 번 들었는데 늘 끝부분이 붙어 나왔으면(있어·있네), 말해 본 '있'을 입으로 낼 때 들은 끝부분까지
     ('책상이 있구나' → '책상 있구나'). 165까지는 말해 본 끝부분만 붙여 '책상 있'.
  2. 혼자도 나온 낱말(이름말 '책상' — '책상 위')은 그대로 끝부분 없이(말해 본 적 없는 '~이'는 빠짐).
  3. 한 번만 들은 줄기는 아직 모름 — 붙여 내지 않음(되풀이해 들어야 앎, UNIT_AFTER).
  4. 166 전 기억(혼자 나온 횟수를 안 셈)을 불러오면, 그 전에 들은 것은 빼고 다시 셈 — 바로 붙여 내지 않음.
"""
import pathlib
import random
import tempfile

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


SPLIT = {"있어": ["있", "~어"], "있네": ["있", "~네"], "있구나": ["있", "~구나"], "책상이": ["책상", "~이"],
         "시계가": ["시계", "~가"], "사전이": ["사전", "~이"], "좋아": ["좋", "~아"], "공이": ["공", "~이"]}


def main():
    results = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(66)
        bb = baby.Baby()
        bb.live(3)
        m, f = bb._language()
        real_segments = m.segments

        def segs(text, _r=real_segments):
            toks = str(text or "").split()
            if toks and all(t in SPLIT or t in ("책상", "위", "공") for t in toks):
                return [s for t in toks for s in SPLIT.get(t, [t])]
            return _r(text)
        m.segments = segs
        bb.said_units, bb.own_units, bb.own_said_max = {}, {}, 0
        bb._said_units().update(["책상", "있", "좋", "공"])      # 말해 본 조각(끝부분은 말해 본 적 없음)
        for heard in ("시계가 있어", "사전이 있네", "책상 위", "공이 좋아"):
            f.hear_units(m.segments(heard))
        bound = getattr(bb, "_bound_piece", lambda s: None)
        one = bb._reproduce("책상이 있구나", "책상")
        results.append(check(f"늘 끝부분이 붙어 나온 줄기는 들은 그대로: '{one}' (혼자 서지 못함 {bound('있')})",
                             one == "책상 있구나" and bound("있")))
        results.append(check(f"혼자도 나온 낱말은 끝부분 없이: '책상' 혼자 서지 못함 = {bound('책상')}",
                             bound("책상") is False and one.split()[0] == "책상"))
        once = bb._reproduce("공이 좋아", "공")
        results.append(check(f"한 번만 들은 줄기는 아직 붙여 내지 않음: '{once}'", once == "공 좋"))

        snap = f.snapshot()
        snap.pop("heard_bare", None)
        snap.pop("bare_base", None)
        g = ll.FrameLearner(rng=random.Random(66))
        g.restore(snap)
        old_ok = (g.heard_units.get("있", 0) >= 2 and not getattr(g, "heard_bare", {}).get("있", 0)
                  and getattr(g, "bare_base", {}).get("있", 0) >= 2)
        results.append(check(f"166 전 기억은 그 전에 들은 것을 빼고 다시 셈(들은 {g.heard_units.get('있', 0)}, 뺄 것 "
                             f"{getattr(g, 'bare_base', {}).get('있', 0)})", old_ok))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
