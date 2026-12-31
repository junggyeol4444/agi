"""바로 따라 하는 말은 들은 말의 이어진 한 토막에서 시험(진행기록 169).

  1. 쉼표 너머로 잇지 않음: '가지 나무, 다리 라면'에서 '나무'를 따라 하면 '가지 나무'(168은 쉼표를 넘어 '나무 다리').
  2. 사이의 낱말을 건너뛰지 않음: '그림 영상 눈'에서 아직 낼 수 없는 '영상'이 끼면 '눈' 하나(168은 '영상'을 빼고 '그림 눈').
  3. 기억에서 꺼내 하는 내 말은 전처럼 건너뛰어도 됨('사과 빨갛다 과일' → '사과 과일' — 163).
  4. 따라 할 토막: 그 낱말이 든 마지막 마디의 마지막 토막('사과 좋아, 바나나 좋아' → '바나나 좋아').
"""
import pathlib
import random
import tempfile

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


WORDS = {"가지", "나무", "다리", "라면", "그림", "영상", "눈", "사과", "빨갛다", "과일", "바나나", "좋아"}


def main():
    results = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(69)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        m, f = bb._language()
        real_segments = m.segments

        def segs(text, _r=real_segments):
            ws = [w.strip(".!?,") for w in str(text or "").split()]
            ws = [w for w in ws if w]
            return ws if ws and all(w in WORDS for w in ws) else _r(text)
        m.segments = segs
        bb.said_units, bb.own_units, bb.own_said_max = {}, {}, 0
        bb._said_units().update(["가지", "나무", "다리", "라면", "그림", "눈", "사과", "빨갛다", "과일", "바나나", "좋아"])
        bb._note_said("나무")                               # 내 말로 '나무' — 따라 할 새것은 '나무'가 든 잇기(165)
        bb._note_said("눈")
        bb._note_said("사과")
        bb._note_said("바나나")
        bb.own_said_max = 3

        comma = bb._say_content(ll.SAY_ECHO, "나무", "가지 나무, 다리 라면")[0]
        results.append(check(f"쉼표 너머로 잇지 않음: '{comma}'", comma == "가지 나무"))

        skip = bb._say_content(ll.SAY_ECHO, "눈", "그림 영상 눈")[0]          # '영상'은 말해 본 적 없음
        results.append(check(f"사이의 낱말을 건너뛰지 않음: '{skip}'", skip == "눈"))

        bb._note_said("사과 과일")
        bb.read_pages["사과"] = {"text": "사과 빨갛다 과일", "source": "dict", "tick": bb.lived}
        read = bb._say_content(ll.SAY_READ, "사과")[0]
        results.append(check(f"기억에서 꺼내 하는 내 말은 건너뛰어도 됨: '{read}'", read == "사과 과일"))

        part = getattr(bb, "_phrase_with", lambda t_, w_: None)("사과 좋아, 바나나 좋아", "바나나")
        last = bb._say_content(ll.SAY_ECHO, "바나나", "사과 좋아, 바나나 좋아")[0]
        results.append(check(f"그 낱말이 든 마지막 토막: '{part}' → '{last}'", part == "바나나 좋아" and last == "바나나 좋아"))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
