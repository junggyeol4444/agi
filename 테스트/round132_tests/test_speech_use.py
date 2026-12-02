"""말하기가 자라기(써 보며 늘기) 시험 — 처음엔 한 낱말, 사람이 알아들을수록 길어지고, 못 알아들으면 더 말해 본다.

  근거: 한 낱말 시기의 말은 어른 말에서 가장 뜻있는 말 하나. 어른이 아이의 짧은 말을 늘려 다시 말해 주면 아이 말이
  빨리 자란다(Brown & Bellugi 1964, Nelson 외 1973). 상대가 못 알아들으면 아이도 말을 고쳐 더 해 준다(Golinkoff 1986).
  (전에 해 본 '말하기가 자라기'는 아는 낱말 수(50·200·500개)로 길이를 정했음 — 이번엔 말해 보고 통한 만큼 자람)

  1. 처음엔 한 낱말: 대답은 물은 말 말고 가장 뜻있는 말 하나, '몰라'는 그대로.
  2. 지금 길이로 한 말을 사람이 세 번 알아들으면 한 낱말 더 길게(두 낱말: 물은 말 + 그 말).
  3. 못 알아들은 일(알려 주기)엔 다음에 한 낱말 더 말해 봄 — 다른 일(대답)은 그대로.
  4. 사람이 늘려 말해 주면 그것도 익힘으로 셈, 들은 뜻으로도 기억.
  5. 시뮬 사람: 뜻풀이에 든 말로 한 짧은 대답은 맞다고 하고 늘려 말해 줌, 틀린 말이면 아니라고 함.
  6. 다 자라면(6낱말) 다 말함, 저장했다 다시 켜도 그대로, 성장 보기에 '말하기'.
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    import baby
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(79)
        bb = baby.Baby()
        bb.live(2)
        text = "바다에 사는 아주 큰 동물."

        # 1. 한 낱말
        one = bb._fit_answer("고래", text)
        results.append(check(f"처음엔 한 낱말: '{one}', '몰라'는 그대로({bb._fit_answer('고래', '몰라')})",
                             len(one.split()) == 1 and one != "고래" and bb._fit_answer("고래", "몰라") == "몰라"))

        # 2. 알아들은 만큼 자람
        for i in range(3):
            bb._spoke("answer", one)
            bb._speech_outcome(True, "answer")
        two = bb._fit_answer("고래", text)
        results.append(check(f"세 번 알아들으면 두 낱말: '{two}' (낱말 {bb._talk()['len']})",
                             bb._talk()["len"] == 2 and two.split()[0] == "고래" and len(two.split()) == 2))

        # 3. 못 알아들은 일엔 더 말해 봄
        bb._spoke("tell", "부엌")
        bb.lived += bb.SPEAK_WAIT + 1
        bb._speech_tick()
        caps = (bb._speak_cap("tell"), bb._speak_cap("answer"))
        results.append(check(f"못 알아들은 알려 주기엔 다음에 더 말함 {caps}(알려 주기, 대답)", caps == (3, 2)))

        # 4. 늘려 말해 준 것
        ok_before = bb._talk()["ok"]
        bb._hear_expansion("고래", text, "simulation")
        results.append(check(f"늘려 말해 준 걸 들으면 익힘으로 셈({ok_before}→{bb._talk()['ok']}), 들은 뜻으로도 기억",
                             bb._talk()["ok"] == ok_before + 1 and bb.heard_answers["고래"][-1].get("expanded")))

        # 5. 시뮬 사람
        src = cw.SimSource([{"word": "고래", "definition": text}, {"word": "사과", "definition": "빨갛고 둥근 과일."}])
        person = cw.SimPerson(src, random.Random(1))
        scr = cw.Screen("home", "처음", [], [])

        def ask(said):
            person.pending = {"intent": "question", "word": "고래", "age": 0}
            person.hear(said)
            return person.maybe_talk(scr)

        good, bad = ask("바다"), ask("과일")
        results.append(check(f"시뮬 사람: 뜻풀이에 든 짧은 대답은 맞다·늘려 말함({good.get('good')}, "
                             f"'{(good.get('expand') or '')[:12]}'), 틀린 말은 아니라고 함({bad.get('good')})",
                             good.get("good") is True and good.get("expand") == text and bad.get("good") is False))

        # 6. 다 자람·저장
        bb._talk()["len"] = bb.SPEAK_FULL
        full = bb._fit_answer("고래", text)
        bb._talk()["len"] = 2
        bb.save()
        bb._close_long_memory()
        b2 = baby.Baby()
        b2.load_recovering()
        view = b2.growth_view().get("말하기") or {}
        results.append(check(f"다 자라면 다 말함('{full}'), 다시 켜도 그대로(낱말 {b2._talk()['len']}), "
                             f"성장 보기 {view.get('한 번에 말하는 낱말')}",
                             full == text and b2._talk()["len"] == 2 and view.get("한 번에 말하는 낱말") == 2))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
