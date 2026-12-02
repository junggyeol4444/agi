"""사람마다 아는 것 시험 — 놀러 오는 친구는 엄마(시뮬 사람)와 아는 게 다르다.

  근거: 아이는 누가 무엇을 잘 아는지 가려 묻고 믿는다(Koenig & Harris 2005 — 맞게 말하던 사람을 더 믿음,
  Lutz & Keil 2002 — 사람마다 잘 아는 분야가 다름을 앎). 정말 몰라서 묻는 사람은 그걸 모르는 것.

  1. (세상) 친구가 오고 감. 아는 것만 대답하고 모르는 건 '몰라'. 아기 화면에 보이는 것 중 모르는 걸 정말 몰라서 묻고,
     대답을 들으면 알게 되어 고마워함('몰라'면 '그렇구나'). 묻지 않았는데 아기가 '무엇 + 뜻'을 말해 줘도 알게 됨.
  2. (세상) 아기가 친구에게 물으면 친구가 대답. 자리에 없는 엄마는 대답 못 함.
  3. 아기: 물어서 들은 대로 사람마다 아는 것(그 말·그 말이 든 무리·전체)을 셈 → 곁에 있는 사람 중 알 것 같은 사람에게 묻고,
     다 모를 것 같거나 아무도 없으면 직접 찾음.
  4. 아기: 친구가 물으면 친구에게 대답. 대답을 듣고 알게 되면 '정말 몰라서 묻는 사람'으로 앎(엄마는 맞다·아니다 하는 사람
     — 알면서 떠봄) → 정말 몰라서 묻는 사람이 물었던 건 그 사람이 모르는 것. 엄마가 시킨 일을 하는 중에 친구가 물어도
     엄마 일과 엄마 반응 기다리기는 그대로.
  5. 친구가 물었을 땐 몰랐는데 나중에 읽어서 알게 되면, 친구가 와 있을 때 알려 줌 → 친구가 알게 됨.
  6. 친구가 오고 가는 건 엄마가 자리를 비우고 돌아오는 것과 따로(남의 마음 알기는 그대로).
  7. 엔진: 친구가 자주 오면 살면서 친구에게도 묻고 사람마다 아는 걸 셈. 저장 후에도 그대로, 성장 보기에 '사람마다 아는 것'.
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
        random.seed(61)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        person, friend = env.person, env.friend
        person.pending = None
        person.talk_rate = 0.0
        bb.RECALL_PROB = 0.0
        titles = sorted(t for t in env.source.titles() if len(t) >= 2)
        known = [t for t in titles if friend.knows(t)]
        unknown = [t for t in titles if not friend.knows(t)]

        # 1. 세상: 오고 감·아는 것만 대답·정말 몰라서 묻기
        friend.VISIT_RATE = 1.0
        came = friend.step(env.screen)
        friend.VISIT_RATE = 0.0
        ans_k, ans_u = friend.answer(known[0]), friend.answer(unknown[0])
        u = unknown[0]
        env.screen = cw.Screen("results", "x", [u], {u}, source="search")
        friend.ASK_RATE = 1.0
        q = friend.step(env.screen)
        friend.ASK_RATE = 0.0
        friend.hear(f"{u} 이런 거야")
        learned = friend.step(env.screen)
        u2 = unknown[1]
        friend.asking = {"word": u2, "age": 0}
        friend.hear("몰라")
        dunno = friend.step(env.screen)
        u3 = unknown[2]
        friend.hear(f"{u3} 은 이러이러한 것이다")
        told_unasked = friend.step(env.screen)
        results.append(check("친구가 옴, 아는 것만 대답·모르면 '몰라', 보이는 것 중 모르는 걸 물음 → 들으면 알게 됨·'몰라'면 그렇구나, "
                             "묻지 않아도 알려 주면 알게 됨",
                             (came or {}).get("what") == "came" and ans_k["text"] != "몰라" and ans_u["text"] == "몰라"
                             and (q or {}).get("type") == "utter" and q["text"].startswith(u)
                             and (learned or {}).get("what") == "learned" and friend.knows(u)
                             and (dunno or {}).get("what") == "dunno" and not friend.knows(u2)
                             and (told_unasked or {}).get("what") == "learned" and friend.knows(u3)))

        # 2. 세상: 친구에게 묻기, 자리에 없는 엄마
        env.screen = env._home()
        env.focus = known[0]
        env.ask_to = "친구"
        env.ask_text = f"{known[0]} 뭐야?"
        env.step("ask")
        a_friend = dict(env.last_answer or {})
        person.away = 3
        env.focus = known[1]
        env.ask_text = f"{known[1]} 뭐야?"
        env.step("ask")
        a_nobody = dict(env.last_answer or {})
        person.away = 0
        results.append(check("친구에게 물으면 친구가 대답, 자리에 없는 엄마는 대답 못 함",
                             a_friend.get("who") == "친구" and a_friend.get("text") != "몰라" and a_nobody.get("nobody")))

        # 3. 아기: 사람마다 아는 것 셈 → 알 것 같은 사람에게, 다 모를 것 같으면 직접 찾음
        bb.people_state = {}
        bb.mind_state = {}
        st = bb._people()
        main = person.kind
        for t in unknown[3:7]:
            bb._note_knows("친구", t, False)
        for t in known[1:3]:
            bb._note_knows("친구", t, True)
        for t in titles[:3]:
            bb._note_knows(main, t, True)
        st["here"]["친구"] = True
        env.focus = unknown[3]
        to_main = bb._ask_who(env, "ask"), env.ask_to
        env.focus = known[1]
        bb._mind()["present"] = False
        to_friend = bb._ask_who(env, "ask"), env.ask_to
        env.ask_to = None
        env.focus = unknown[4]
        alone_unknown = bb._ask_who(env, "ask")
        st["here"]["친구"] = False
        nobody = bb._ask_who(env, "ask")
        bb._mind()["present"] = True
        results.append(check(f"알 것 같은 사람에게 묻고(엄마 {to_main}, 친구 {to_friend}), 곁에 있는 사람이 모를 것 같거나 아무도 없으면 직접 찾음",
                             to_main == ("ask", None) and to_friend == ("ask", "친구")
                             and alone_unknown == "search" and nobody == "search"
                             and st["redirected"] == 1 and st["self_search"] == 2))

        # 4. 친구의 물음에 친구에게 대답 → 알게 되면 '정말 몰라서 묻는 사람', 그 사람이 물은 건 모르는 것
        said = []
        real_say = env.agent_say
        env.agent_say = lambda text, to=None: said.append((text, to))
        st["here"]["친구"] = True
        w1 = known[2]
        bb.read_pages[w1] = {"text": f"{w1}는 이런 것이다.", "times": 1}
        bb._friend_heard({"type": "utter", "who": "친구", "text": f"{w1} 뭐야?"}, env, bb.lived)
        reply = list(said)
        pend_src = ((bb._people().get("_friend_pend") or {}).get("source"))
        bb._friend_heard({"type": "friend", "what": "learned", "word": w1, "text": "아 그렇구나, 고마워"}, env, bb.lived)
        row = bb._people_row("친구")
        bb.pending_utterance = {"frame": "_ 뭐야", "word": w1, "option": "answer", "tick": bb.lived,
                                "text": f"{w1} 뭐야", "source": main}
        bb._hear_tone("맞아", True)
        w2 = unknown[5]
        st["asked_by"].setdefault("친구", {})[w2] = bb.lived
        p_asked = bb._knows_p("친구", w2)
        results.append(check(f"친구가 물으면 친구에게 대답 {reply[:1]}, 알게 되면 정말 몰라서 묻는 사람, 엄마는 떠보는 사람, 친구가 물은 건 모르는 것({p_asked})",
                             reply and reply[0][1] == "친구" and pend_src == "친구" and row["genuine"] == 1
                             and bb._people_row(main)["verdicts"] == 1 and p_asked == 0.1
                             and w1 in st["told"]["친구"]))

        # 4-2. 엄마가 시킨 일을 하는 중에 친구가 물어도 엄마 일과 엄마 반응 기다리기는 그대로
        mom_goal = {"word": known[0], "since": bb.lived, "from": main, "frame": "_ 찾아 ~줘"}
        mom_pend = {"frame": "_ 찾아 ~줘", "word": known[0], "option": "find", "tick": bb.lived,
                    "text": f"{known[0]} 찾아줘", "source": main}
        bb.current_goal = dict(mom_goal)
        bb.pending_utterance = dict(mom_pend)
        m_, f_ = bb._language()
        ev_before = f_.evidence("_ 찾아 ~줘", "find")
        bb._friend_heard({"type": "utter", "who": "친구", "text": f"{unknown[6]} 뭐야?"}, env, bb.lived)
        results.append(check("엄마가 시킨 일을 하는 중에 친구가 물어도 엄마 일·엄마 반응 기다리기는 그대로",
                             bb.current_goal == mom_goal and bb.pending_utterance == mom_pend
                             and f_.evidence("_ 찾아 ~줘", "find") == ev_before))
        bb.current_goal = {}
        bb.pending_utterance = {}
        bb._people().pop("_friend_pend", None)

        # 5. 그땐 몰랐는데 나중에 알게 되면 알려 줌
        said.clear()
        bb._spoke_tick = None
        bb.lived += 1
        bb._people_step(env, bb.lived)
        before_read = list(said)
        bb.read_pages[w2] = {"text": f"{w2}는 저런 것이다.", "times": 1}
        bb.lived += 1
        bb._people_step(env, bb.lived)
        informed = list(said)
        bb._friend_heard({"type": "friend", "what": "learned", "word": w2, "text": "아 그거였구나, 고마워"}, env, bb.lived)
        env.agent_say = real_say
        results.append(check(f"친구가 물었던 걸 나중에 읽어 알게 되면 친구에게 알려 줌 {informed}",
                             before_read == [] and informed and informed[0][0].startswith(w2) and informed[0][1] == "친구"
                             and st["informed"] == 1 and bb._knows_p("친구", w2) == 0.9))

        # 6. 친구가 오고 가는 건 엄마가 자리를 비우는 것과 따로
        bb.mind_state = {}
        bb._mind()["present"] = True
        bb._friend_heard({"type": "friend", "what": "left", "text": "나 갈게"}, env, bb.lived)
        left_ok = bb._mind()["present"] is True and st["here"]["친구"] is False
        bb._friend_heard({"type": "friend", "what": "came", "text": "안녕"}, env, bb.lived)
        results.append(check("친구가 오고 가도 엄마가 곁에 있는지는 그대로", left_ok and bb._mind()["present"] is True))

        # 7. 엔진
        bb.people_state = {}
        friend.here = 0
        friend.VISIT_RATE = 1.0
        friend.ASK_RATE = 0.5
        person.talk_rate = 0.2
        baby.SELF_GOAL_PROB = 0.3
        events = 0
        for _ in range(120):
            bb.live_one()
            events += bool(getattr(env, "friend_event", None))
        pv = bb._people_view()
        results.append(check(f"엔진: 친구가 오가며 묻고, 사람마다 아는 것을 셈 {pv['누구에게 물었나']} {list(pv['사람'])}",
                             events > 0 and "친구" in pv["사람"] and pv["사람"]["친구"]["물어봄"] + bb._people_row("친구")["genuine"] > 0))

        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        results.append(check("저장 후에도 그대로, 성장 보기에 '사람마다 아는 것'",
                             c2.people_state == bb.people_state and "사람마다 아는 것" in str(c2.growth_view())))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
