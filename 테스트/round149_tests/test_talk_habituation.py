"""이야기에 익숙해짐 시험(진행기록 149).

  1. 그 사람이 이미 마주친 것 둘을 번갈아 새 말로 계속 이어 가는데 새로 아는 게 없으면: 새로 아는 게 없는 차례가
     NO_NEW_AFTER번 쌓일 때까지는 눈길이 가고, 그다음 차례엔 눈길이 가지 않음('익숙한 이야기' — 반응 없음).
     (같은 낱말 하나만 되풀이하면 151의 '같은 낱말에 익숙해짐'이 먼저 옴 — 그 차례를 받아 줌으로 세는 것도 round151에서 봄)
  2. 익숙해진 동안에도 내가 하던 일의 그것엔 눈길이 감.
  3. 익숙해진 동안에도 처음 마주친 것엔 눈길이 감 — 그러면 새로 안 게 생겨 다시 다 새로워짐(앞서 익숙해진 것에도
     다시 눈길이 감).
  4. 들은 말 속 새 조각은 '새로 안 것'이 아님 — 새것에 눈길이 가면(궁금해한 것이 늚) 새로 안 것.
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
        random.seed(37)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        person = env.person
        person.talk_rate = 0.0
        person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        m, fl = bb._language()
        titles = sorted(t for t in env.source.titles() if len(t) >= 2 and (env.source.page(t) or {}).get("text"))
        w, w2, w3 = titles[:3]
        m.add_names([w, w2, w3])
        bb._maps()["seen"].setdefault("사전:결과", {}).update({w: [1, 0], w2: [1, 0], w3: [1, 0]})   # 본 적 있는 낱말(143)
        bb.current_goal = None
        bb.pending_utterance = {}
        bb._talk_quiet = None
        # 하던 대로만 대답하게 함(몸 동작으로 새 곳을 보지 않게 — 새로 아는 게 없는 이야기만 보려고)
        bb._responses_for = lambda *a, **k: [ll.JUST]
        fillers = ["푸르릉", "다라락", "쿠르릉", "보로롱", "치리릭", "모라랑", "subaru", "노로롱", "카라락", "타르릉",
                   "파라랑", "하르릉", "자르릉", "바르릉", "가르릉"]
        bb.curiosity = dict(getattr(bb, "curiosity", None) or {})
        for x_ in (w, w3):
            bb.curiosity[x_] = bb.curiosity.get(x_, 0) + 1              # 이미 마주친 것(새로 안 것 아님)
        outs = []
        n_turns = bb.NO_NEW_AFTER + 2
        pair = [w, w3]
        for i in range(n_turns):
            bb.lived += 1
            r = bb._hear_utterance(f"{pair[i % 2]} 정말 {fillers[i]} 같아", "ollama", env)
            outs.append(r.get("source"))
        attended = outs[:-1]
        results.append(check(f"새로 아는 게 없이 이미 마주친 것 둘을 번갈아 이어 감: {len(attended)}차례는 눈길이 감"
                             f"({set(attended)}), 그다음은 '{outs[-1]}'",
                             len(attended) == bb.NO_NEW_AFTER + 1 and "익숙한 이야기" not in attended
                             and all(a != "무엇에 대한 말인지 모름" for a in attended)
                             and outs[-1] == "익숙한 이야기" and bb._talk_bored()))

        bb.current_goal = {"word": w, "since": bb.lived, "from": "self", "methods": {}}
        bb.lived += 1
        r_goal = bb._hear_utterance(f"{w} 또 {fillers[n_turns]} 같아", "ollama", env)
        bb.current_goal = None
        bb.lived += 1
        r_still = bb._hear_utterance(f"{w3} 그래 {fillers[n_turns + 1]} 같아", "ollama", env)
        results.append(check(f"익숙해진 동안 하던 일의 그것엔 눈길이 감('{r_goal.get('source')}'), 하던 일이 없으면 "
                             f"다시 '{r_still.get('source')}'",
                             r_goal.get("source") != "익숙한 이야기" and r_goal.get("source") != "무엇에 대한 말인지 모름"
                             and bb.pending_utterance.get("word") != w2 and r_still.get("source") == "익숙한 이야기"))

        bb.lived += 1
        r_new = bb._hear_utterance(f"{w} 하고 {w2} 같이 있네", "ollama", env)
        new_word = bb.pending_utterance.get("word")
        bb.lived += 1
        r_back = bb._hear_utterance(f"{w} 정말 {fillers[n_turns + 2]} 같아", "ollama", env)
        back_word = bb.pending_utterance.get("word")
        results.append(check(f"익숙해진 동안 처음 마주친 것엔 눈길이 감('{new_word}', {r_new.get('source')}) → 다시 새로워져 "
                             f"앞의 것에도 눈길이 감('{back_word}', {r_back.get('source')})",
                             new_word == w2 and r_new.get("source") != "익숙한 이야기"
                             and back_word == w and r_back.get("source") != "익숙한 이야기"))

        before = bb._knowing_size()
        fl.hear_units(m.segments("멍멍 부릉부릉 와글와글 동글동글"))   # 새 조각을 들음
        same = bb._knowing_size() == before
        bb._wonder("동글동글")                                        # 새것에 눈길이 감
        newer = bb._knowing_size() != before
        results.append(check(f"들은 말 속 새 조각은 새로 안 것 아님({same}), 새것에 눈길이 가면 새로 안 것({newer})",
                             same and newer))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
