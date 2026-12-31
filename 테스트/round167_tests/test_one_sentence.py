"""기억에서 꺼내 하는 내 말도 한 마디에서 시험(진행기록 167).

  1. 들은 것을 말할 때: 그 낱말이 든 마디만 — '나무가 있구나! 감각이랑 감정이 있어.'에서 '나무 있구나'
     (166까지는 두 마디를 건너 모아 '나무 감각 감정').
  2. 읽은 것을 말할 때도: 그 낱말이 든 마디가 없으면 마디마다 해 보고 가장 긴 것 하나 — 내 말 '동물 감각'이 있어도
     '동물이다. 감각 있어.'에서 '개 동물'(두 마디를 이은 '개 동물 감각'이 아님).
"""
import pathlib
import random
import tempfile

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


SPLIT = {"나무가": ["나무", "~가"], "있구나!": ["있", "~구나"], "감각이랑": ["감각", "~이랑"], "감정이": ["감정", "~이"],
         "있어.": ["있", "~어"], "동물이다.": ["동물", "~이다"], "있어": ["있", "~어"]}


def main():
    results = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(67)
        bb = baby.Baby()
        bb.live(3)
        m, f = bb._language()
        real_segments = m.segments

        def segs(text, _r=real_segments):
            toks = str(text or "").split()
            if toks and all(t in SPLIT or t in ("개", "감각", "감정", "나무") for t in toks):
                return [s for t in toks for s in SPLIT.get(t, [t])]
            return _r(text)
        m.segments = segs
        bb.said_units, bb.own_units, bb.own_said_max = {}, {}, 0
        bb._said_units().update(["나무", "있", "감각", "감정", "개", "동물"])
        for heard in ("나무가 있어", "감정이 있어"):
            m.observe(heard)
            f.hear_units(m.segments(heard))                  # '있'은 늘 끝부분과 함께 들음(166)
        bb._note_said("나무")
        bb._note_said("감각 감정")
        text = "나무가 있구나! 감각이랑 감정이 있어."
        bb.heard_answers["나무"] = [{"text": text, "tick": bb.lived, "from": "simulation", "how": "알려 줌"}]
        heard = bb._say_content(ll.SAY_HEARD, "나무")[0]
        whole = bb._reproduce(text, "나무", own=True)
        results.append(check(f"들은 것은 그 낱말이 든 마디만: '{heard}' (두 마디를 다 쓰면 '{whole}')",
                             heard == "나무 있구나"))

        bb._note_said("동물 감각")
        page = "동물이다. 감각 있어."
        bb.read_pages["개"] = {"text": page, "source": "dict", "tick": bb.lived}
        read = bb._say_content(ll.SAY_READ, "개")[0]
        whole2 = bb._reproduce(page, "개", own=True)
        results.append(check(f"그 낱말이 든 마디가 없으면 마디마다 해 보고 가장 긴 것 하나: '{read}' (두 마디를 다 쓰면 '{whole2}')",
                             read == "개 동물"))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
