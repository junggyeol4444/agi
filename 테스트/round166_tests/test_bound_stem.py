"""혼자 서지 못하는 줄기는 붙은 끝부분과 함께 시험(진행기록 166).

  1. 사전에 낱말로 없는 조각(줄기 '있')을 사람 말에서 되풀이해 들었으면, 말해 본 '있'을 입으로 낼 때 들은 끝부분까지
     ('나무가 있구나' → '나무 있구나'). 165까지는 말해 본 끝부분만 붙여 '나무 있'.
  2. 사전 낱말('나무')은 혼자 설 수 있으니 말해 본 적 없는 끝부분('~가')은 빠짐.
  3. 한 번만 들은 줄기는 아직 모름 — 붙여 내지 않음(되풀이해 들어야 앎, UNIT_AFTER).
  4. 부모가 아기 말을 받아 줄기를 혼자 말해도("있 글자 찾았구나") 줄기는 그대로 붙여 냄 — 붙어 나온 게 더 많음(166 보탬).
  5. 아는 이름의 한 토막('메모장.exe'의 'exe')은 혼자 설 수 있음 — 끝부분을 붙이지 않음(166 보탬).
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


SPLIT = {"있어": ["있", "~어"], "있네": ["있", "~네"], "있구나": ["있", "~구나"], "나무가": ["나무", "~가"],
         "사전이": ["사전", "~이"], "좋아": ["좋", "~아"], "공이": ["공", "~이"], "찾았구나": ["찾", "~았구나"],
         "쓰네": ["쓰", "~네"], "exe도": ["exe", "~도"]}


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
            if toks and all(t in SPLIT or t in ("나무", "있", "글자", "메모장") for t in toks):
                return [s for t in toks for s in SPLIT.get(t, [t])]
            return _r(text)
        m.segments = segs
        bound = getattr(bb, "_bound_piece", lambda s: None)
        bb.said_units, bb.own_units, bb.own_said_max = {}, {}, 0
        bb._said_units().update(["나무", "있", "쓰", "글자"])        # 말해 본 조각(끝부분은 말해 본 적 없음)
        m.observe("나무가 쓰네")
        f.hear_units(m.segments("나무가 쓰네"))                     # '쓰'는 한 번만 들음
        for heard in ("나무가 있어", "사전이 있네"):
            m.observe(heard)
            f.hear_units(m.segments(heard))
        one = bb._reproduce("나무가 있구나", "나무")
        results.append(check(f"사전에 없는 줄기는 들은 끝부분까지: '{one}' (혼자 서지 못함 {bound('있')}, 사전 낱말 '있' "
                             f"{'있' in m.prior})", one == "나무 있구나" and bound("있")))
        results.append(check(f"사전 낱말은 끝부분 없이: '나무' 혼자 서지 못함 = {bound('나무')} (사전 낱말 {'나무' in m.prior})",
                             bound("나무") is False and one.split()[0] == "나무"))
        once = bb._reproduce("나무가 쓰네", "나무")
        results.append(check(f"한 번만 들은 줄기는 아직 붙여 내지 않음: '{once}'", once == "나무 쓰"))
        m.observe("있 글자 찾았구나")
        f.hear_units(m.segments("있 글자 찾았구나"))               # 부모가 아기 말을 받아 줄기를 혼자 말함
        quoted = bb._reproduce("나무가 있구나", "나무")
        results.append(check(f"부모가 줄기를 혼자 말해도 그대로 붙여 냄: '{quoted}'", quoted == "나무 있구나"))
        m.add_names(["메모장.exe"])
        bb._said_units().update(["exe"])
        for heard in ("메모장 exe도 있어", "메모장 exe도 있네"):
            m.observe(heard)
            f.hear_units(m.segments(heard))
        part = bb._reproduce("메모장 exe도 있어", "exe")
        results.append(check(f"아는 이름의 한 토막은 끝부분 없이: '{part}' (혼자 서지 못함 {bound('exe')})",
                             bound("exe") is False and part.split()[0] == "exe"))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
