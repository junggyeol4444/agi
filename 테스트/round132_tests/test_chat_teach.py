"""채팅으로 묻고 가르치기 시험 — 사람(채팅)이 'X 뭐야?' 하고 물어서 아기가 '몰라'라고 하거나 틀리게 대답한 뒤, 그 사람이
이어서 X를 넣어 말하면 알려 주는(고쳐 주는) 말로 듣고 기억한다. 다시 물으면 들은 걸로 대답한다. 부탁받은 걸 찾는 중에도
묻는 말로 겪어 온 말투면 대답한다.

  근거: 아이는 모른다고 하면 어른이 해 주는 설명으로 배우고(Harris·Koenig 2006), 틀리게 말하면 어른이 고쳐 말해 준 것으로
  배운다(Chouinard·Clark 2003). 묻는 말인지 알려 주는 말인지는 말끝이 올라가는지로도 가린다(아기는 일찍부터 가림 —
  Frota·Butler·Vigário 2014). 전에는 '몰라' 뒤에 '고양이는 귀여운 동물이야' 하고 알려 주면 새 부탁으로 듣고 찾으러 가서
  들은 말이 남지 않았고, 고양이를 찾던 중에 '고양이 뭐야?' 하고 물으면 찾기를 돕는 말로만 들었다.

  1. '몰라' 뒤에 이어서 알려 주면 들은 말로 기억하고(그 물음엔 대답하는 게 맞았다는 것도 배움), 다시 물으면 들은 걸로 대답.
  2. 틀리게 대답한 뒤 '아니야' 하고 다음 말로 고쳐 주면, 또는 한 말에 '아니야, …' 하고 고쳐 주면 고쳐 준 말로 기억
     (앞의 '아니야'는 빼고).
  3. 이어서 한 말이 묻는 말(…?)이거나 해 보고 반응을 겪어 온 말투(부탁·물음 — 해 봤는데 안 됐던 것도)면 알려 주는 말로
     안 들음(처음 듣는 말투로 알려 주면 같은 말투로 다른 걸 또 알려 줘도 들음). 그 사람의 다음 말 한 번만 봄.
  4. 부탁받은 걸 찾는 중에 그것을 묻는 말: 묻는 말로 겪어 온 말투면 대답하고, 아니면 예전처럼 하던 일을 돕는 말로 들음.
  5. 반응 말은 좋음이나 아님 한쪽과 늘 같이 들은 말만(끝부분 '~야'나 양쪽과 다 들은 말은 아님): 'X 뭐야?'를 연달아 물어도
     두 번째 물음을 반응으로 듣고 넘기지 않음(전에는 그랬음). 반응 말에 다른 말이 더 있으면('맞아, 이제 Y 찾아줘') 반응도
     듣고 그 말도 들음. 글로 짐작한 반응으로는 같이 쓴 다른 말을 반응 말로 배우지 않음.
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
        random.seed(47)
        bb = baby.Baby()
        bb.live(20)
        env = bb._env
        person = env.person
        person.talk_rate = 0.0
        person.AWAY_RATE = 0.0
        person.pending = None
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        m, fl = bb._language()
        titles = sorted(t for t in env.source.titles()
                        if (env.source.page(t) or {}).get("text") and t not in bb.read_pages and not bb.heard_answers.get(t))
        w1, w2, w3, w4, w5 = titles[:5]
        m.add_names(titles[:5])                                  # 화면에서 본 적 있는 이름(통째로 알아들음)
        bb.current_goal = {}
        bb.pending_utterance = {}

        def answer_frame(word, text):
            fr = fl.frame_of(m.segments(text), word)
            fl.last[fr] = ["answer", True]                       # 이 말투엔 대답하는 게 맞았다(이긴 건 또 함)
            fl.values[fr]["answer"] = [4.0, 1.0]
            return fr

        def chat(text):
            r = bb.chat(text)
            return r.get("say"), r.get("source")

        # 1. '몰라' 뒤에 알려 주면 기억, 다시 물으면 들은 걸로 대답
        q1 = f"{w1} 뭐야?"
        fr1 = answer_frame(w1, q1)
        say1, src1 = chat(q1)
        before = list(fl.values[fr1]["answer"])
        teach = f"{w1}는 털이 있는 귀여운 동물이야"
        say2, src2 = chat(teach)
        heard = [a.get("text") for a in bb.heard_answers.get(w1, [])]
        after = list(fl.values[fr1]["answer"])
        say3, src3 = chat(q1)
        bb.feedback(True)                                      # 👍 (다음 물음에 앞의 대답이 틀린 걸로 끝나지 않게)
        w6 = titles[6]
        chat(f"{w6} 뭐야?")                                    # 몰라
        teach6 = f"{w6}는 털이 있는 귀여운 동물이야"           # 앞에서 알려 줄 때 쓴 것과 같은 말투로 또 알려 줌
        _, src6b = chat(teach6)
        heard6 = [a.get("text") for a in bb.heard_answers.get(w6, [])]
        results.append(check(f"'{q1}' → {say1!r}, 이어서 알려 줌 → {src2!r}, 들은 말 {heard}, 대답이 맞았다고 배움 {before} → {after}, "
                             f"다시 물으면 → {say3!r} ({src3}); 같은 말투로 다른 걸 알려 줘도 → {src6b!r} {heard6}",
                             say1 == "몰라" and "알려 준" in str(src2) and heard == [teach] and after[0] == before[0] + 1
                             and str(src3).startswith("👂 들은") and say3 not in ("몰라", "…")
                             and "알려 준" in str(src6b) and heard6 == [teach6]))

        # 2. 틀리게 대답한 뒤 고쳐 주기(두 번에 나눠, 한 번에)
        for said_, good_ in (("아니야", False), ("그거 말고", False), ("맞아", True)):
            for s_ in m.segments(said_):
                if not s_.startswith("~"):
                    fl.tone_words[s_] = [6, 0] if good_ else [0, 6]       # 좋음·아님과 늘 같이 들은 말
        bb.read_pages[w2] = {"text": "바다에 사는 큰 물고기", "times": 1, "first_tick": bb.lived, "last_tick": bb.lived}
        q2 = f"{w2} 뭐야?"
        answer_frame(w2, q2)
        say4, _ = chat(q2)
        say5, src5 = chat("아니야")
        fix = f"{w2}는 날개가 있는 새야"
        say6, src6 = chat(fix)
        heard2 = [a.get("text") for a in bb.heard_answers.get(w2, [])]
        bb.read_pages[w3] = {"text": "산에 사는 작은 짐승", "times": 1, "first_tick": bb.lived, "last_tick": bb.lived}
        q3 = f"{w3} 뭐야?"
        answer_frame(w3, q3)
        chat(q3)
        say7, src7 = chat(f"아니야, {w3}는 하늘에 뜨는 별이야")
        heard3 = [a.get("text") for a in bb.heard_answers.get(w3, [])]
        results.append(check(f"틀린 대답 {say4!r} → '아니야'({src5}) → 고쳐 줌 {src6!r} {heard2}; 한 말로 고쳐 줌 {src7!r} {heard3}",
                             say4 not in ("몰라", "…") and "알려 준" in str(src6) and heard2 == [fix]
                             and "알려 준" in str(src7) and heard3 == [f"{w3}는 하늘에 뜨는 별이야"]))

        # 3. 묻는 말·찾아 달라는 말투는 알려 주는 말이 아님, 다음 말 한 번만 봄
        q4 = f"{w4} 뭐야?"
        answer_frame(w4, q4)
        chat(q4)                                               # 몰라
        _, src8 = chat(f"{w4} 몰라?")                          # 묻는 말 — 알려 주는 말 아님
        heard4a = list(bb.heard_answers.get(w4, []))
        chat(q4)                                               # 몰라
        rq = f"{w4} 찾아줘"
        rfr = fl.frame_of(m.segments(rq), w4)
        fl.values[rfr]["find"] = [6.0, 1.0]
        fl.last[rfr] = ["find", True]
        _, src9 = chat(rq)                                     # 찾아 달라는 말투 — 찾으러 감
        heard4b = list(bb.heard_answers.get(w4, []))
        goal4 = (bb.current_goal or {}).get("word")
        bb.current_goal = {}
        bb.pending_utterance = {}
        chat(q4)                                               # 몰라
        rq2 = f"{w4} 실행해줘"
        rfr2 = fl.frame_of(m.segments(rq2), w4)
        fl.values[rfr2]["find"] = [1.0, 2.0]                   # 해 봤는데 안 됐던 부탁 말투(겪어 온 말)
        fl.values[rfr2]["answer"] = [1.0, 2.0]
        fl.last.pop(rfr2, None)
        _, src9b = chat(rq2)
        heard4b = heard4b + list(bb.heard_answers.get(w4, []))
        bb.current_goal = {}
        bb.pending_utterance = {}
        chat(q4)                                               # 몰라
        chat("아니야")                                          # 반응만(다음 말 아님)
        bb._answered_about["tick"] -= 100                       # 오래 지남
        fl.tell_endings.clear()                                 # (묻지 않고 알려 주는 말로 듣기(89)와 섞이지 않게 — 그건 따로 시험)
        _, src10 = chat(f"{w4}는 노란 꽃이야")
        heard4c = list(bb.heard_answers.get(w4, []))
        results.append(check(f"이어서 한 말이 묻는 말 → {src8!r}, 찾아 달라는 말투 → {src9!r}(찾는 것 {goal4}), "
                             f"해 봤는데 안 됐던 부탁 말투 → {src9b!r}, "
                             f"오래 지나서 → {src10!r}: 들은 말로 안 남김 {len(heard4a)}·{len(heard4b)}·{len(heard4c)}",
                             "알려 준" not in str(src8) and "알려 준" not in str(src9) and goal4 == w4
                             and "알려 준" not in str(src9b)
                             and "알려 준" not in str(src10) and not heard4a and not heard4b and not heard4c))

        # 4. 찾는 중에 그것을 묻는 말
        bb.current_goal = {}
        bb.pending_utterance = {}
        bb._answered_about = None
        rq5 = f"{w5} 보여줘"
        r5 = fl.frame_of(m.segments(rq5), w5)
        fl.last[r5] = ["find", True]
        chat(rq5)
        on = dict(bb.current_goal or {})
        q5 = f"{w5} 뭐 하는 거야?"
        f5 = fl.frame_of(m.segments(q5), w5)
        fl.values[f5] = {"find": [1.0, 1.0], "answer": [1.0, 1.0], "ignore": [1.0, 2.0]}
        fl.last.pop(f5, None)
        b5 = fl._backoff(f5)
        if b5 is not None:
            fl.values[b5] = {"find": [1.0, 1.0], "answer": [1.0, 1.0], "ignore": [1.0, 2.0]}
        _, src11 = chat(q5)                                    # 묻는 말로 겪은 적 없음 → 하던 일을 돕는 말
        step11 = getattr(bb, "_step", None)
        f5 = (step11 or {}).get("frame") or f5                 # 들을 때 실제로 알아본 말투
        bb.current_goal = dict(on)
        bb.pending_utterance = {"frame": on.get("frame"), "word": w5, "option": "find", "tick": bb.lived,
                                "text": rq5, "source": "human"}
        bb._step = None
        fl.values[f5]["answer"] = [5.0, 1.0]                   # 이 말투엔 대답하는 게 맞았다
        fl.last[f5] = ["answer", True]
        say12, src12 = chat(q5)
        pend12 = dict(bb.pending_utterance or {})
        results.append(check(f"찾는 중('{w5}')에 묻는 말: 겪은 적 없으면 돕는 말로 {src11!r}(해 볼 것 {(step11 or {}).get('action')}), "
                             f"묻는 말로 겪어 온 말투면 대답 {say12!r} ({src12}), 내 행동 '{pend12.get('option')}'",
                             on.get("word") == w5 and (step11 or {}).get("goal") == w5
                             and pend12.get("option") == "answer" and pend12.get("frame") == f5 and say12 == "몰라"))
        # 5. 반응 말 짐작
        bb.current_goal = {}
        bb.pending_utterance = {}
        bb._answered_about = None
        fl.tone_words["~야"] = [4, 4]                            # 끝부분은 좋음·아님 양쪽과 다 들었다
        fl.tone_words["그거"] = [3, 3]
        k1, k2 = w2, w3                                          # 위에서 읽은 것
        answer_frame(k1, f"{k1} 뭐야?")
        a1, s1 = chat(f"{k1} 뭐야?")
        a2, s2 = chat(f"{k2} 뭐야?")
        a3, s3 = chat("아니야")
        nxt = titles[5]
        rq6 = f"{nxt} 찾아줘"
        r6 = fl.frame_of(m.segments(rq6), nxt)
        fl.last[r6] = ["find", True]
        fl.values[fl._backoff(r6)] = {"find": [200.0, 1.0], "answer": [1.0, 50.0], "ignore": [1.0, 50.0]}   # '_ 찾아줘' 꼴은 찾아 달라는 말
        before_tw = {w: list(fl.tone_words.get(w, [0, 0])) for w in (nxt, "이제")}
        chat(f"{k1} 뭐야?")
        a4, s4 = chat(f"맞아, 이제 {nxt} 찾아줘")
        after_tw = {w: list(fl.tone_words.get(w, [0, 0])) for w in (nxt, "이제")}
        goal6 = (bb.current_goal or {}).get("word")
        results.append(check(f"연달아 물음: {a1!r}({s1}) → {a2!r}({s2}), 반응만 '아니야' → {s3!r}, "
                             f"'맞아, 이제 {nxt} 찾아줘' → {s4!r}(찾는 것 {goal6}), 같이 쓴 말은 반응 말로 안 배움 {before_tw} → {after_tw}",
                             "반응" not in str(s2) and a2 not in ("…",) and s3 == "반응으로 알아들음"
                             and goal6 == nxt and before_tw == after_tw))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
