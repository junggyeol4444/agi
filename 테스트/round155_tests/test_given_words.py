"""받아 준 말은 이미 아는 것 시험(진행기록 155).

  1. 이 주고받음에서 받아들여진 낱말뿐인 말(읽은 것·들은 것·따라 하기)은 할 수 없고, 새것이 있는 말은 할 수 있음.
  2. 그 사람이 내 말을 받아 이어 가면 그 말의 낱말이 '둘이 아는 것'이 됨 — 말 없이(가만히·몸 동작) 지낸 차례는 안 됨.
  3. 들으며 주고받기: 처음엔 읽은 것("곧 바로")을 말하고, 그 사람이 받아 이어 가면 같은 주고받음에선 그 말을 또 안 함,
     주고받음이 끝나고 새로 시작하면 다시 할 수 있음.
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
        random.seed(55)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        m, f = bb._language()
        bb.read_pages["곧"] = {"text": "곧 바로 가는 것", "source": "dict", "tick": bb.lived}
        bb._said_units().update(["곧", "바로", "웃는"])
        bb.own_units, bb.own_said_max = {}, 0
        bb._note_said("곧 바로", own=True)                  # '곧 바로'를 내 말로 해 본 아기(꺼내 하는 내 말은 전에 한 말에서 한 군데만 바꿔 — 162)
        frame = "화면에 _ 이라는 글자가 보이네"
        heard = "화면에 곧 이라는 글자가 보이네"
        free = bb._responses_for("곧", frame, heard)
        tied = bb._responses_for("곧", frame, heard, given=["곧", "바로"])
        newer = bb._responses_for("곧", frame, "곧 웃는 이모티콘", given=["곧", "바로"])
        results.append(check(f"받아들여진 낱말뿐이면 읽은 것·따라 하기 없음({ll.SAY_READ not in tied and ll.SAY_ECHO not in tied}), "
                             f"아니면 있음({ll.SAY_READ in free}), 새 낱말이 든 따라 하기는 됨({ll.SAY_ECHO in newer})",
                             ll.SAY_READ in free and ll.SAY_READ not in tied and ll.SAY_ECHO not in tied
                             and ll.SAY_ECHO in newer))

        pend = {"did": [[frame, ll.SAY_READ]], "said": "곧 바로", "word": "곧", "tick": bb.lived}
        bb._credit_uptake(pend)
        quiet = {"did": [[frame, ll.SAY_READ], [frame, "몸:읽기"]], "said": "곧 바로", "credited": 1, "word": "곧"}
        bb._credit_uptake(quiet)
        results.append(check(f"받아 준 내 말의 낱말은 둘이 아는 것: {pend.get('given')} / 말 없이 지낸 차례 뒤엔 그대로: "
                             f"{quiet.get('given')}", pend.get("given") == ["곧", "바로"] and not quiet.get("given")))

        real_choose = f.choose
        f.choose = lambda frame_, allowed=ll.OPTIONS, heard=False: (ll.SAY_READ if ll.SAY_READ in allowed else ll.JUST)
        bb.pending_utterance = {}
        first = bb._hear_utterance("화면에 곧 이라는 글자가 보이네", "simulation", env)
        second = bb._hear_utterance("곧 이라는 글자 옆에 웃는 이모티콘도 있구나", "simulation", env)
        given = list((bb.pending_utterance or {}).get("given") or [])
        bb._end_exchange(None)
        third = bb._hear_utterance("곧 이라는 글자가 또 보이네", "simulation", env)
        f.choose = real_choose
        said = [first.get("say"), second.get("say"), third.get("say")]
        results.append(check(f"주고받기: {said}, 받아들여진 낱말 {given}",
                             said[0] == "곧 바로" and said[1] != "곧 바로" and second.get("source") == ll.JUST
                             and given == ["곧", "바로"] and said[2] == "곧 바로"))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
