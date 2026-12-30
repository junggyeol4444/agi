"""바로 따라 하기는 아직 내 말로 안 해 본 것만 시험(진행기록 154).

  1. 처음엔(내 말로 해 본 게 없으면) 들은 말을 바로 따라 할 수 있음.
  2. 그 낱말을 내 말로 한 번 했으면 그 낱말만 나올 따라 하기는 없음(157부터는 그 말 속 새 낱말을 따라 함) — 바로 따라 해
     본 것은 내 말로 안 침.
  3. 여러 낱말을 따라 할 수 있으면(내 말 길이 2) 아는 낱말이라도 아직 내 말로 안 해 본 낱말 잇기는 따라 할 수 있고,
     그 잇기를 내 말로 했으면 없음.
  4. 내 말로 해 본 것은 저장됨(저장 목록에 있음, 저장 꼴(dict)에서 되살아남).
"""
import json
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
        random.seed(54)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        m, f = bb._language()
        segs = ["가지", "나무", "다리", "라면", "마루", "바다"]
        real_segments = m.segments
        m.segments = lambda text, _r=real_segments: (text.split() if text and all(w in segs for w in text.split())
                                                     else _r(text))
        bb.said_units, bb.own_said_max, bb.own_units = {}, 0, {}
        bb._said_units().update(segs)                       # 다 말해 본 조각(따라 해 본 것 포함)
        frame = "가지 나무 _ 라면"
        heard = "가지 나무 다리 라면"
        first = ll.SAY_ECHO in bb._responses_for("다리", frame, heard)
        results.append(check(f"내 말로 해 본 게 없으면 바로 따라 할 수 있음({first})", first))

        bb._note_said("다리")                                # 내 말(물음·읽은 것 말하기 같은 것)로 '다리'
        # (157부터: 눈길 간 낱말이 이미 내 말이면 그 말 속 아직 배우는 낱말 — 가리키는 것이 있는 것 — 을 따라 함. 여기선 없음)
        own_echo = bb._echo_text("다리", heard) if ll.SAY_ECHO in bb._responses_for("다리", frame, heard) else None
        bb._say(env, "나무", why=ll.SAY_ECHO)                # 바로 따라 해 본 '나무'
        echoed = ll.SAY_ECHO in bb._responses_for("나무", "가지 _ 다리 라면", heard)
        results.append(check(f"내 말로 한 낱말은 그것만 바로 따라 하지 않음(따라 하면 '{own_echo}'), 따라만 해 본 낱말은 아직 "
                             f"따라 함({echoed})", own_echo != "다리" and echoed))

        bb._note_said("가지 바다")                           # 내 말로 두 낱말 → 따라 하는 말도 두 낱말까지
        heard2 = "다리 라면 마루"
        two = bb._reproduce(heard2, "다리", limit=bb._own_reach())
        pair_ok = ll.SAY_ECHO in bb._responses_for("다리", "_ 라면 마루", heard2)
        bb._note_said("다리 라면")
        pair_own = ll.SAY_ECHO in bb._responses_for("다리", "_ 라면 마루", heard2)
        results.append(check(f"아는 낱말이라도 내 말로 안 해 본 잇기('{two}')는 따라 함({pair_ok}), 해 봤으면 안 함({not pair_own})",
                             two == "다리 라면" and pair_ok and not pair_own))

        kept = "own_units" in baby.Baby._SIMPLE_STATE
        bb.own_units = json.loads(json.dumps(bb.own_units, ensure_ascii=False))   # 저장했다 되살린 꼴
        back = bb._own_units().get("다리 라면", 0) >= 1 and not bb._in_progress("다리")
        results.append(check(f"내 말로 해 본 것 저장({kept}), 되살린 뒤에도 앎({back})", kept and back))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
