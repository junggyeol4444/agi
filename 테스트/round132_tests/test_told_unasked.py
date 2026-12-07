"""묻지 않았는데 알려 주는 말 기억하기 시험 — 사람이 'X는 …야' 하고 그냥 알려 줘도, 그 말끝이 사람이 무엇을 알려 줄 때(아기가
'몰라' 한 뒤 등) 늘 듣던 끝부분이면 알려 주는 말로 듣고 기억한다. 어떤 말끝이 알려 주는 말인지는 겪어서 안다.

  근거: 아이는 어른이 해 주는 말로 직접 못 본 것도 배운다(Harris·Koenig 2006). 132차 따라가 보기: 묻지 않고 그냥 알려 준
  말은 새 부탁·물음으로 듣고 찾으러 가거나 '몰라'라고 해서 기억하지 않았다(86의 남은 것).

  1. 알려 주는 말끝을 겪기 전에는 그냥 한 말을 알려 주는 말로 듣지 않음(전처럼 들음).
  2. '몰라' 뒤에 알려 준 말들의 말끝(마지막 소리)을 쌓음 — 같은 말끝을 두 번 넘게 겪으면, 묻지 않았는데 그 말끝으로 하는 말을 알려 주는
     말로 듣고 기억. 다시 물으면 그걸로 대답.
  3. 묻는 말(…?), 해 보고 반응을 겪어 온 말투(부탁·물음), 그것 말고 다른 말이 없는 말은 알려 주는 말로 안 들음.
  4. 알려 주는 말끝을 겪은 것은 다시 켜도 그대로(기억에 남음).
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
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(53)
        bb = baby.Baby()
        bb.live(20)
        env = bb._env
        person = env.person
        person.talk_rate = 0.0
        person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        m, fl = bb._language()
        titles = sorted(t for t in env.source.titles()
                        if (env.source.page(t) or {}).get("text") and t not in bb.read_pages and not bb.heard_answers.get(t))
        w = titles[:8]
        m.add_names(w)
        m.observe("사과 바나나 포도 우유 나무 기차 바다 아기 배")                 # 혼자 들어 본 낱말들
        m.observe("사과야 바나나야 포도야 우유야 나무야 기차야 바다야 아기야")     # '야'가 여러 말 뒤에 붙는 끝부분이라는 걸 앎
        bb.current_goal = {}
        bb.pending_utterance = {}

        def chat(text):
            r = bb.chat(text)
            return r.get("say"), r.get("source")

        def ask_frame(word):
            fr = fl.frame_of(m.segments(f"{word} 뭐야?"), word)
            fl.last[fr] = ["answer", True]
            fl.values[fr]["answer"] = [4.0, 1.0]

        # 1. 겪기 전엔 그냥 한 말을 알려 주는 말로 안 들음
        t0 = f"{w[0]}는 하얀 배야"
        e0 = fl.ending_of(t0)
        _, s0 = chat(t0)
        heard0 = list(bb.heard_answers.get(w[0], []))
        bb.current_goal = {}
        bb.pending_utterance = {}
        results.append(check(f"알려 주는 말끝을 겪기 전: '{t0}'(말끝 {e0}) → {s0!r}, 들은 말 {len(heard0)}개",
                             e0 == "야" and "알려 준" not in str(s0) and not heard0))

        # 2. '몰라' 뒤에 알려 준 말의 말끝을 쌓음 → 그 뒤엔 묻지 않고 알려 줘도 기억
        for i, (word, tell) in enumerate(((w[1], f"{w[1]}는 큰 기차야"), (w[2], f"{w[2]}는 작은 나무야"))):
            ask_frame(word)
            chat(f"{word} 뭐야?")                              # 몰라
            chat(tell)                                        # 알려 줌
        ends = dict(fl.tell_endings)
        t3 = f"{w[3]}는 노란 바다야"
        _, s3 = chat(t3)
        heard3 = [a.get("text") for a in bb.heard_answers.get(w[3], [])]
        ask_frame(w[3])
        say3b, s3b = chat(f"{w[3]} 뭐야?")
        bb.feedback(True)
        results.append(check(f"알려 준 말끝 {ends} → 묻지 않고 '{t3}' → {s3!r}, 들은 말 {heard3}, 다시 물으면 {say3b!r}({s3b})",
                             ends.get("야", 0) >= 2 and "알려 준" in str(s3) and heard3 == [f"{w[3]}는 노란 바다야"]
                             and str(s3b).startswith("👂 들은")))

        # 3. 묻는 말·겪어 온 말투·다른 말이 없는 말은 아님
        bb.current_goal = {}
        bb.pending_utterance = {}
        _, s4 = chat(f"{w[4]}는 파란 우유야?")
        rq = f"{w[5]} 찾아야"
        rfr = fl.frame_of(m.segments(rq), w[5])
        fl.values[rfr]["find"] = [3.0, 1.0]                   # 해 보고 반응을 겪어 온 말투
        bb.current_goal = {}
        bb.pending_utterance = {}
        _, s5 = chat(rq)
        bb.current_goal = {}
        bb.pending_utterance = {}
        _, s6 = chat(f"{w[6]}야")
        heard_none = [len(bb.heard_answers.get(x, [])) for x in (w[4], w[5], w[6])]
        results.append(check(f"묻는 말 → {s4!r}, 겪어 온 말투 → {s5!r}, 그것만 말함 → {s6!r}: 들은 말 {heard_none}",
                             "알려 준" not in str(s4) and "알려 준" not in str(s5) and "알려 준" not in str(s6)
                             and heard_none == [0, 0, 0]))

        # 4. 다시 켜도 그대로
        bb.save()
        bb._close_long_memory()
        b2 = baby.Baby()
        b2.load_recovering()
        ends2 = dict(b2._language()[1].tell_endings)
        b2._close_long_memory()
        results.append(check(f"다시 켜도 알려 주는 말끝 그대로 {ends2}", ends2 == ends))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
