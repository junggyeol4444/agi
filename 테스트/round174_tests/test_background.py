"""문법 낱말처럼 들리는 것엔 눈길이 덜 감 시험(진행기록 174) — 정해 둔 낱말 목록 없이.

  1. 바탕으로 들리는 낱말: 한 글자이고 그 말의 조각들을 들은 이야기 수의 평균보다 더 여러 이야기에서 들은 것('것') — 한
     글자라도 덜 들은 '눈', 여러 이야기에서 들었어도 두 글자인 '시계'는 아님.
  2. 아는 것('것'·'눈' 모두 본 이름)이 든 말을 들으면: '것 정말 좋아'엔 '것'으로 눈길이 가지 않음(173까지는 '것'), '눈 정말
     좋아'엔 '눈'으로 감.
  3. 따라 할 다른 낱말을 찾을 때도 '것'은 고르지 않음(173까지는 '것').
  4. 한 이야기 속에서 거듭 말한 한 글자 낱말('곧' — 되풀이 횟수는 그 말의 다른 조각보다 많음)은 바탕이 아님: 이야기 수로 봄.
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
        random.seed(74)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        m, fl = bb._language()
        m.add_names(["것", "눈", "사과"])
        bb._maps()["seen"].setdefault("사전:결과", {}).update({"것": [1, 0], "눈": [1, 0], "사과": [1, 0]})
        bb.current_goal = None
        bb.pending_utterance = {}
        bb._talk_quiet = None
        bb._responses_for = lambda *a, **k: [ll.JUST]
        if not hasattr(fl, "heard_in"):
            fl.heard_in = {}                     # 173까지의 코드(이야기 수를 모름)와 견줄 때
        talks = {"것": 40, "정말": 6, "좋아": 6, "눈": 2, "시계": 50, "사과": 3}
        for w_, n_ in talks.items():
            fl.heard_in.setdefault(w_, set()).update(f"이야기{i}" for i in range(n_))

        bg = getattr(bb, "_background_pieces", lambda c, s: set())
        got = bg(["것", "눈", "시계"], ["것", "눈", "시계", "정말", "좋아"])
        results.append(check(f"바탕으로 들리는 낱말: {sorted(got)}", got == {"것"}))

        bb.lived += 1
        bb._hear_utterance("것 정말 좋아", "ollama", env)
        w1 = (bb.pending_utterance or {}).get("word")
        bb.pending_utterance = {}
        bb.lived += 1
        bb._hear_utterance("눈 정말 좋아", "ollama", env)
        w2 = (bb.pending_utterance or {}).get("word")
        results.append(check(f"'것 정말 좋아' → 눈길 {w1!r} / '눈 정말 좋아' → 눈길 {w2!r}", w1 != "것" and w2 == "눈"))

        bb.read_pages["것"] = {"text": "사물이나 일을 이르는 말", "source": "dict", "tick": bb.lived}
        bb.read_pages["사과"] = {"text": "빨간 과일", "source": "dict", "tick": bb.lived}
        bb._said_units().update(["사과", "것"])
        bb.own_units = {}
        bb._note_said("사과")
        tgt = bb._echo_target("사과", "사과 것 좋아")
        results.append(check(f"따라 할 다른 낱말로 '것'을 고르지 않음: {tgt!r}", tgt != "것"))

        # 4. 한 이야기('곧')에서 '곧'을 여러 번 들음: 되풀이 횟수는 많아도 들은 이야기는 하나
        fl.heard_units.update({"곧": 30, "이라는": 30, "글자": 30, "또": 1})
        for w_ in ("곧", "이라는", "글자", "또"):
            fl.heard_in.setdefault(w_, set()).add("곧")
        got4 = bg(["곧", "글자", "또"], ["곧", "이라는", "글자", "~가", "또", "보이네"])
        results.append(check(f"한 이야기에서 거듭 들은 '곧'은 바탕 아님: {sorted(got4)}", "곧" not in got4))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
