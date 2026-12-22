"""사람에게 들어서 안 것을 화면에 보이기 시험 — 채팅으로 가르친 것(‘몰라’ 뒤에 알려 준 말, 고쳐 준 말)이 화면의 '아기가 배운 것'
칸에 보여야 내가 가르친 게 들어갔는지 안다(사용자: "저렇게 되어 있는데 내가 어떻게 학습 시키고 알 수 있을까").

  1. /view(site_view)의 배운 것에 '들어서 안 것'(최근 것부터): 무슨 말을, 누가 알려 줬나, 읽어서 확인했나(맞음·다름·아직).
  2. '몰라'·'응?' 같은 건 안 넣음 — 무엇을 물어도 같던 대답이라는 걸 겪어서 앎(진행기록 137, 전엔 처음부터 앎).
  3. 화면(index.html)에 그 칸이 있고, 밖에서 온 글은 esc로 감싸서 그림.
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
        random.seed(59)
        bb = baby.Baby()
        bb.live(20)
        env = bb._env
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        m, fl = bb._language()
        titles = sorted(t for t in env.source.titles()
                        if (env.source.page(t) or {}).get("text") and t not in bb.read_pages and not bb.heard_answers.get(t))
        w1, w2 = titles[:2]
        m.add_names([w1, w2])
        # 토씨 '는'을 끝부분으로 알 만큼 들어 둠('개는' → '개'+'~는'). 전에는 바탕화면에 사전 낱말이 떠 있어 20걸음 안에 글을
        # 많이 읽어 저절로 알았는데, 집이 윈도우처럼 바뀐 뒤(2026-12-09)엔 덜 읽어서 '개는'을 통째로 들었다
        for t in titles[:8]:
            for e in ("는", "가", "를"):
                m.observe(t + e)
        bb.current_goal = {}
        bb.pending_utterance = {}
        fr = fl.frame_of(m.segments(f"{w1} 뭐야?"), w1)
        fl.last[fr] = ["말:읽은 것", True]
        # 이 물음엔 읽은 것으로 대답하게(안 읽어서 '몰라') — 무엇으로 반응할지는 겪은 대로 뽑혀서, 세상이 조금만 달라져도
        # 몸 동작이 나와 시험이 운에 걸렸다(2026-12-09 집이 바뀌며 드러남). 이 시험은 화면에 보이는 것을 봄
        choose = fl.choose
        fl.choose = lambda frame, allowed=None: "말:읽은 것" if frame == fr else choose(frame, allowed=allowed)
        bb.chat(f"{w1} 뭐야?")                                  # 몰라
        fl.choose = choose
        bb.chat(f"{w1}는 털이 있는 동물이야")                   # 알려 줌
        # '몰라'가 그것에 대해 아무것도 알려 주지 않는 말이라는 건 겪어서 앎(진행기록 137): 서로 다른 것 둘을 물었을 때 같은
        # '몰라'를 들었음(전에는 '몰라'·'응?'을 처음부터 알았다)
        for other in titles[2:4]:
            bb.heard_answers.setdefault(other, []).append({"text": "몰라", "tick": bb.lived, "from": "simulation",
                                                           "asked": f"{other} 뭐야?"})
        bb.heard_answers.setdefault(w2, []).append({"text": "몰라", "tick": bb.lived, "from": "simulation"})
        bb.heard_answers[w2].append({"text": "바다에 사는 것", "tick": bb.lived + 1, "from": "simulation",
                                     "matches_reading": False})
        allv = (bb.site_view().get("learned") or {}).get("들어서 안 것") or []
        view = [r for r in allv if r.get("말") in (w1, w2)]    # 앞서 산 동안 들은 다른 말은 빼고 봄(들은 말은 모두 남음)
        first = view[0] if view else {}
        results.append(check(f"배운 것에 '들어서 안 것'(최근 것부터): {view}",
                             len(view) == 3 and first.get("말") == w2 and first.get("읽어서") is False
                             and view[1].get("말") == w1 and view[1].get("누가") == "human" and view[1].get("읽어서") is None
                             and view[1].get("들은 말") == f"{w1}는 털이 있는 동물이야"
                             and view[2].get("들은 말") == f"{w1} 뭐야?"))     # 들은 말은 모두 남김(2026-12-08)
        results.append(check("'몰라'는 안 넣음", all(r.get("들은 말") != "몰라" for r in view)))
    html = (pathlib.Path(__file__).resolve().parent / "index.html").read_text(encoding="utf-8")
    results.append(check("화면에 '사람에게 들어서 안 것' 칸이 있고 밖에서 온 글은 esc로 감쌈",
                         'id="l_heard"' in html and '${esc(h["말"])}' in html and '${esc(h["들은 말"])}' in html))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
