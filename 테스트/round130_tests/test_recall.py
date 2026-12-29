"""기억 세기(recall_practice.py) 시험 — 기억은 흐려지지 않는다(사용자가 정함 2026-12-08).

  1. 시간이 아무리 지나도 기억 세기는 그대로(망각 곡선·꺼내 보기 없음).
  2. 다시 읽으면 세진다. 안 쓴 기억은 세지지 않을 뿐 약해지지 않는다.
  3. 여러 기억 중 많이 쓴 것이 더 세다(먼저 떠오르는 쪽). 모르는 말은 0.
  4. 저장·되살리기.
  5. 엔진: 처음 읽으면 기억 세기 시작. 아주 오래 지나도 읽은 그대로 기억(요지로 줄지 않음) — 입으로 내는 건 말해 본 만큼(148).
     혼자 떠올려 보다가 다시 읽으러 가는 일은 없음. 저장 후에도 그대로, 성장 보기에 '기억 세기'.
"""
import pathlib
import random
import tempfile

import recall_practice as rp


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    m = rp.RecallPractice(random.Random(1))
    m.learned("고래", 0)
    s0 = m.strength("고래")
    results.append(check("시간이 지나도 흐려지지 않음(세기 그대로, 흐려짐을 재는 것이 없음)",
                         s0 == rp.START_STRENGTH and not hasattr(m, "retention") and not hasattr(m, "due")
                         and not hasattr(m, "attempt")))

    m.learned("상어", 0)
    m.reread("고래", 10)
    results.append(check("다시 읽으면 세지고, 안 쓴 것은 그대로",
                         m.strength("고래") > s0 and m.strength("상어") == rp.START_STRENGTH))
    results.append(check("많이 쓴 것이 더 셈(먼저 떠오르는 쪽), 모르는 말은 0",
                         m.strength("고래") > m.strength("상어") and m.strength("문어") == 0.0))

    m.consolidate(5, 20)
    results.append(check("잠: 깨어 있는 동안 읽은 것만 굳힘(앞서 읽은 것은 그대로)",
                         m.strength("고래") > s0 * rp.REREAD_GAIN and m.strength("상어") == rp.START_STRENGTH))

    g = rp.RecallPractice()
    g.restore(m.snapshot())
    results.append(check("저장·되살리기", g.items == m.items))

    # 엔진
    import baby
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(11)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        text = "고래는 바다에 사는 포유류이다. 새끼를 낳고 젖을 먹인다. 숨을 쉬러 물 위로 올라온다."
        src = env.source
        src.entries["고래"] = {"definition": text, "category": None}
        src.vocab.add("고래")
        src._pages["고래"] = (cw.split_words(text), set())
        src._index.setdefault("고래", set()).add("고래")
        env.step("search", query="고래")
        bb._after_computer_step(env, "search")
        env.focus = "고래"
        env.step("follow")
        bb._after_computer_step(env, "follow")
        results.append(check("엔진: 처음 읽으면 기억 세기 시작", "고래" in bb._recall().items
                             and bb._recall().items["고래"]["reads"] == 1))
        said_now = bb._say_content("말:읽은 것", "고래")
        bb.lived += 10 ** 5                                   # 아주 오래 지난 것처럼
        said = bb._say_content("말:읽은 것", "고래")
        # 기억은 읽은 그대로, 입으로 내는 건 말해 본 만큼(진행기록 148) — 오래 지나도 둘 다 그대로
        results.append(check(f"엔진: 아주 오래 지나도 읽은 그대로 기억하고 말도 그대로 {str(said[0])[:20]}",
                             bb.read_pages["고래"]["text"] == text and said == said_now and "고래" in str(said[0])))
        results.append(check("엔진: 혼자 떠올려 보다가 다시 읽으러 가는 일 없음(꺼내 보기·요지 없음)",
                             not hasattr(bb, "_practice_recall") and not hasattr(bb, "_recall_text")
                             and "읽음·흐림" not in bb._knows()["bins"]))
        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        results.append(check("엔진: 저장 후에도 그대로, 성장 보기에 '기억 세기'", c2._recall().items == bb._recall().items
                             and "기억 세기" in c2.growth_view()))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
