"""입으로 낼 수 있는 것·익숙해지기 시험(진행기록 148).

  1. 들은 긴 말을 따라 할 때: 처음엔 눈길 간 낱말 하나만. 전에 말해 본 조각은 들은 차례대로 같이 나옴(나머지는 빠짐).
     끝부분은 붙을 앞 조각이 남아 있고 말해 본 것일 때만. 읽은 말에 낱말이 없으면 낱말부터.
  2. 기억은 들은·읽은 그대로(컴퓨터 강점) — 입으로 내는 것만 줄어듦.
  3. 말하면(소리 내 한 말) 말해 본 것이 늘고, 저장했다 다시 불러와도 남음.
  4. 익숙해지기: 이미 들어 본 조각들로만 된 새 말(새 말투)은 '새로 안 것'으로 안 침. 149부터는 새 조각을 들어도 안 침
     (눈길이 간 새것만 침 — round149_tests).
"""
import pathlib
import random
import tempfile

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


def main():
    results = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(31)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        m, f = bb._language()
        bb.said_units = {}
        heard = "아앙 네 친구들이 정말 재미있는 놀이 같네"
        segs = ["아앙", "네", "친구", "~들", "~이", "정말", "재미있", "~는", "놀이", "같", "~네"]   # 끝부분을 나눠 들은 아기로
        real_segments = m.segments
        m.segments = lambda text, _s=segs, _h=heard, _r=real_segments: list(_s) if text == _h else _r(text)
        first = bb._reproduce(heard, "놀이")
        bb._said_units().update(["친구", "정말", "~이"])
        second = bb._reproduce(heard, "놀이")
        bb._said_units().update(["~들"])
        third = bb._reproduce(heard, "놀이")
        m.segments = real_segments
        results.append(check(f"따라 하기: 처음 '{first}' → 말해 본 조각이 생기면 '{second}'(붙을 '~들'을 안 해 봐서 '~이'도 빠짐) "
                             f"→ 끝부분도 말해 봤으면 '{third}'",
                             first == "놀이" and second == "친구 정말 놀이" and third == "친구들이 정말 놀이"))

        text = "고래는 바다에 사는 포유류이다. 새끼를 낳고 젖을 먹인다."
        bb.read_pages["고래"] = {"text": text, "source": "sim:고래"}
        bb.said_units = {}
        said, _ = bb._say_content(ll.SAY_READ, "고래")
        results.append(check(f"읽은 것 말하기: 기억은 그대로({len(bb.read_pages['고래']['text'])}자), 입으로는 '{said}'",
                             bb.read_pages["고래"]["text"] == text and said == "고래"))

        bb.said_units = {}
        bb._say(env, "고양이 좋아")
        units = dict(bb._said_units())
        snap = bb._memory_snapshot() if hasattr(bb, "_memory_snapshot") else None
        kept = "said_units" in baby.Baby._SIMPLE_STATE
        results.append(check(f"말하면 말해 본 것이 늚 {units}, 저장할 것에 들어 있음({kept})",
                             units.get("고양이") == 1 and units.get("좋아", units.get("좋", 0)) >= 1 and kept
                             and snap is not None))

        # 익숙해지기
        f.hear_units(m.segments("고양이 정말 좋아"))
        before = bb._knowing_size()
        f.frame_of(m.segments("정말 고양이 좋아"), "고양이")      # 아는 조각으로만 된 새 말투
        f.values["정말 _ 좋아"]
        same = bb._knowing_size() == before
        f.hear_units(m.segments("고양이 멍멍"))                      # 새 조각(149부터 새로 안 것 아님)
        still = bb._knowing_size() == before
        results.append(check(f"익숙해지기: 아는 조각으로만 된 새 말투는 새로 안 것 아님({same}), 새 조각도 아님({still} — 149)",
                             same and still))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
