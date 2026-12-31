"""기억에서 꺼내 하는 말도 이어진 한 토막에서 시험(진행기록 171).

  1. 들은 말에서 꺼낼 때 아직 낼 수 없는 낱말을 건너뛰지 않음: '사전 단어 알려줄 거야'('알려줄'은 낼 수 없음) → '사전 단어'
     (170까지는 '알려줄'을 건너뛰어 '사전 거').
  2. 쉼표 너머로 잇지 않음: '내파일 곳, 사전 좋아'('내파일'·'좋아'는 낼 수 없음) → '사전'(170까지는 '곳 사전').
  3. 읽은 설명처럼 그 낱말이 글에 없으면 그 낱말 + 토막 하나: '나무 풀 열리는 열매'에서 내 말 '과일 열매'가 있으면 '과일 열매'.
  4. 말해 본 낱말끼리면 전처럼 건너뛰어 줄여 말함: '사과 빨갛다 과일' → 내 말 '사과 과일'(163).
"""
import pathlib
import random
import tempfile

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


WORDS = {"사전", "단어", "알려줄", "거야", "거", "내파일", "곳", "좋아", "나무", "풀", "열리는", "열매", "과일", "사과", "빨갛다"}
SPLIT = {"거야": ["거", "~야"]}


def main():
    results = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(71)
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
            if ws and all(w in WORDS for w in ws):
                return [s for w in ws for s in SPLIT.get(w, [w])]
            return _r(text)
        m.segments = segs
        bb.said_units, bb.own_units, bb.own_said_max = {}, {}, 0
        bb._said_units().update(["사전", "단어", "거", "곳", "나무", "열매", "과일", "사과", "빨갛다"])
        for u in ("사전", "거", "곳", "과일 열매", "사과 과일"):
            bb._note_said(u)                                # 내 말로 해 본 것

        heard = bb._reproduce_one("사전 단어 알려줄 거야", "사전", own=True)
        results.append(check(f"낼 수 없는 낱말을 건너뛰지 않음: '{heard}'", heard == "사전 단어"))

        comma = bb._reproduce_one("내파일 곳, 사전 좋아", "사전", own=True)
        results.append(check(f"쉼표 너머로 잇지 않음: '{comma}'", comma == "사전"))

        bb.read_pages["과일"] = {"text": "나무 풀 열리는 열매", "source": "dict", "tick": bb.lived}
        read = bb._say_content(ll.SAY_READ, "과일")[0]
        results.append(check(f"글에 없는 낱말은 그 낱말 + 토막 하나: '{read}'", read == "과일 열매"))

        bb.read_pages["사과"] = {"text": "사과 빨갛다 과일", "source": "dict", "tick": bb.lived}
        short = bb._say_content(ll.SAY_READ, "사과")[0]
        results.append(check(f"말해 본 낱말끼리면 건너뛰어 줄여 말함: '{short}'", short == "사과 과일"))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
