"""물은 것에 그 사람이 받아 대답했으면 같은 주고받음에선 또 묻지 않음 시험(진행기록 175).

  1. 묻는 말투('_ ~야')를 되풀이해 들은 아기: 둘이 아는 것이 없으면 물음(말:물음)을 할 수 있고, 그 낱말이 이 주고받음에서 이미
     둘이 아는 것이면 못 함.
  2. 주고받기: '머리 정말 크네' → '머리야?'(물음) → 그 사람이 받아 이어 감('머리 위에 모자가 있네') → 또 묻지 않음(174까지는
     '머리야?'를 또 함) → 주고받음이 끝난 뒤 '머리 정말 크네'를 다시 들으면 다시 물을 수 있음.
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
        random.seed(75)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        m, f = bb._language()
        m.add_names(["머리"])
        bb._maps()["seen"].setdefault("사전:결과", {}).update({"머리": [1, 0]})
        bb.current_goal = None
        bb.pending_utterance = {}
        bb._talk_quiet = None
        bb._talk_shared = None
        f.asked_heard["_ ~야"] = 3                   # '…야?'를 물음꼴로 여러 번 들음
        f.heard_units.update({"~야": 5, "머리": 5})
        usable = bb._usable_question_frames()
        free = bb._responses_for("머리", "_ 정말 크네", "머리 정말 크네")
        tied = bb._responses_for("머리", "_ 정말 크네", "머리 정말 크네", given=["머리"])
        results.append(check(f"쓸 수 있는 물음 틀 {usable} / 둘이 아는 것 없으면 물음 됨({ll.SAY_ASK in free}), '머리'가 이미 둘이 "
                             f"아는 것이면 안 됨({ll.SAY_ASK not in tied})",
                             bool(usable) and ll.SAY_ASK in free and ll.SAY_ASK not in tied))

        real_choose = f.choose
        f.choose = lambda frame_, allowed=ll.OPTIONS, heard=False: (ll.SAY_ASK if ll.SAY_ASK in allowed else ll.JUST)
        bb.lived += 1
        first = bb._hear_utterance("머리 정말 크네", "ollama", env)
        bb.lived += 1
        second = bb._hear_utterance("머리 위에 모자가 있네", "ollama", env)
        given = list((bb.pending_utterance or {}).get("given") or [])
        bb._end_exchange(None)
        bb._talk_shared = None
        bb.pending_utterance = {}
        bb.lived += bb.UTTERANCE_PATIENCE + 1
        third = bb._hear_utterance("머리 정말 크네", "ollama", env)
        f.choose = real_choose
        said = [first.get("say"), second.get("say"), third.get("say")]
        results.append(check(f"주고받기: {said}, 받아들여진 낱말 {given}",
                             said[0] == "머리야?" and said[1] != "머리야?" and "머리" in given and said[2] == "머리야?"))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
