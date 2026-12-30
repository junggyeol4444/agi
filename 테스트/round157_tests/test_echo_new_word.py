"""따라 하는 것은 그 말 속에서 아직 배우는 낱말 시험(진행기록 157).

  1. 눈길 간 낱말이 아직 배우는 중이면 그것을 따라 하고, 이미 내 말이면 그 말 속에서 아직 배우는 낱말(가리키는 것이 있는 것 —
     화면에 보이는 것·읽은 것·본 이름)을, 그런 게 없으면 따라 하지 않음. 사전에 있을 뿐인 낱말은 아님.
  2. 들으며 주고받기: 눈길 간 '감정'이 이미 내 말이면 같은 말 속 새 낱말 '빨래'를 따라 함 → 그 사람이 '빨래'를 받아 말하면(하던
     이야기의 그것은 없이) 받아 준 것이고, 그 말은 내가 한 '빨래'에 대한 말로 들음.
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
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(57)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        m, f = bb._language()
        for w_ in ("감정", "빨래"):
            bb.read_pages[w_] = {"text": f"{w_} 이야기", "source": "dict", "tick": bb.lived}
        bb.own_units, bb.own_said_max, bb.said_units = {}, 0, {}
        text = "감정 폴더에 빨래 그림이 있네"
        fresh = bb._echo_target("감정", text)
        bb._note_said("감정")                                     # 내 말로 '감정'
        new = bb._echo_target("감정", text)
        none = bb._echo_target("감정", "감정 폴더가 있네")
        dict_only = bb._echo_target("감정", "감정 폴더에 나무 그림이 있네")     # '나무'는 사전 낱말일 뿐(본 적·읽은 적 없음)
        results.append(check(f"따라 할 낱말: 새 낱말이면 그것 '{fresh}', 이미 내 말이면 그 말 속 새 낱말 '{new}', 없으면 {none}, "
                             f"사전에 있을 뿐인 낱말은 아님 {dict_only}",
                             fresh == "감정" and new == "빨래" and none is None and dict_only is None))

        env.screen = cw.Screen("page", "감정", ["감정", "이야기"], set(), source="dict", text="감정 이야기")
        bb.pending_utterance = {}
        bb._talk_shared = None
        real_choose = f.choose
        f.choose = lambda frame_, allowed=ll.OPTIONS, heard=False: (ll.SAY_ECHO if ll.SAY_ECHO in allowed else ll.JUST)
        first = bb._hear_utterance(text, "simulation", env)
        second = bb._hear_utterance("빨래 하는 그림이구나", "simulation", env)
        f.choose = real_choose
        pend = bb.pending_utterance or {}
        results.append(check(f"주고받기: '{first.get('say')}' → 그 사람이 받아 말함: 눈길 '{(second.get('mind') or '').split('눈길: ')[-1]}', "
                             f"받아 줌 {pend.get('uptakes')}, 둘이 아는 것 {pend.get('given')}",
                             first.get("say") == "빨래" and "눈길: 내가 한 말" in (second.get("mind") or "")
                             and pend.get("word") == "빨래" and (pend.get("uptakes") or 0) >= 1 and "빨래" in (pend.get("given") or [])))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
