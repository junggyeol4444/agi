"""같은 낱말에 익숙해짐 시험(진행기록 151).

  1. 사람이 같은 낱말로 계속 말을 이으면(다른 데서 새로 아는 게 생겨 149의 '새로 아는 게 없는 이야기'로는 익숙해지지 않아도)
     그 낱말에 NO_NEW_AFTER번 연달아 눈길이 간 뒤엔 그 낱말엔 눈길이 가지 않음('익숙한 이야기') — 그 차례도 받아 줌으로 셈.
     주고받는 동안처럼 화면의 내 눈길이 그 낱말에 가 있어도 같음(할 일 없이 주고받을 땐 눈길이 하던 이야기의 그것에 감).
  2. 익숙해진 동안에도 다른 낱말(본 적 있는 이름)엔 눈길이 감.
  3. 그 낱말이 계속 들리면 익숙한 채, NO_NEW_AFTER걸음 동안 안 들리면 다시 눈길이 감.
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
        random.seed(43)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        m, fl = bb._language()
        titles = sorted(t for t in env.source.titles() if len(t) >= 2 and (env.source.page(t) or {}).get("text"))
        w, w2 = titles[:2]
        m.add_names([w, w2])
        bb._maps()["seen"].setdefault("사전:결과", {}).update({w: [1, 0], w2: [1, 0]})   # 본 적 있는 낱말(진행기록 143)
        bb.current_goal = None
        bb.pending_utterance = {}
        bb._talk_quiet = None
        bb._responses_for = lambda *a, **k: [ll.JUST]        # 하던 대로만(몸 동작으로 화면이 바뀌지 않게)
        fillers = [f"푸르{c}릉" for c in "가나다라마바사아자차카타파하"]
        outs, words, taken = [], [], []
        n = bb.NO_NEW_AFTER + 1
        for i in range(n):
            bb.lived += 1
            bb._wonder(f"둘러보다본것{i}")                    # 그 사이 다른 데서 새로 안 것(149로는 익숙해지지 않음)
            env.focus = w                                      # 주고받는 동안 화면의 눈길도 하던 이야기의 그것에(_computer_focus)
            before = bb._growth()["counts"].get("taken_up", 0)
            r = bb._hear_utterance(f"{w} 정말 {fillers[i]} 같아", "ollama", env)
            outs.append(r.get("source"))
            words.append((bb.pending_utterance or {}).get("word"))
            taken.append(bb._growth()["counts"].get("taken_up", 0) - before)
        results.append(check(f"같은 낱말 '{w}'로 계속 이음: {n - 1}차례는 눈길이 감({set(words[:-1])}), 그다음은 '{outs[-1]}' "
                             f"— 그 차례도 받아 줌으로 셈({taken[-1]}), 149로는 안 익숙함({bb._talk_bored()})",
                             words[:-1] == [w] * (n - 1) and outs[-1] == "익숙한 이야기" and taken[-1] == 1
                             and not bb._talk_bored()))

        bb.lived += 1
        bb._wonder("둘러보다본것x")
        r2 = bb._hear_utterance(f"{w} 하고 {w2} 같이 있네", "ollama", env)
        other = (bb.pending_utterance or {}).get("word")
        bb.lived += 1
        r3 = bb._hear_utterance(f"{w} 정말 {fillers[n]} 같아", "ollama", env)
        results.append(check(f"익숙해진 동안 다른 낱말엔 눈길이 감('{other}', {r2.get('source')}), '{w}'만 또 들으면 "
                             f"'{r3.get('source')}'",
                             other == w2 and r2.get("source") != "익숙한 이야기" and r3.get("source") == "익숙한 이야기"))

        bb.lived += bb.NO_NEW_AFTER
        bb._wonder("둘러보다본것y")
        r4 = bb._hear_utterance(f"{w} 다시 {fillers[n + 1]} 같아", "ollama", env)
        back = (bb.pending_utterance or {}).get("word")
        results.append(check(f"'{w}'가 {bb.NO_NEW_AFTER}걸음 동안 안 들린 뒤엔 다시 눈길이 감('{back}', {r4.get('source')})",
                             back == w and r4.get("source") != "익숙한 이야기"))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
