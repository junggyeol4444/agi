"""부모 자리 대답도 세상 속 대답처럼 듣기 시험(진행기록 152).

  1. 가설을 확인하러 간 일: 부모 자리(올라마)에 물어 알맹이 있는 대답을 들으면 '물어서 들음'으로 끝냄, 그 대답으로 가설을 확인함.
  2. 스스로 궁금해서 하던 일도 같음.
  3. 알맹이 없는 대답(여러 낱말에 똑같이 들어 본 '몰라')이나 다른 낱말에 대한 대답으로는 안 끝남.
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


def main():
    results = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(47)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        heard_h = []
        real_h = bb._hear_for_hypotheses
        bb._hear_for_hypotheses = lambda w, t, tick: (heard_h.append((w, t)), real_h(w, t, tick))

        def ask_and_answer(word, frm, text, other=None):
            bb.current_goal = {"word": word, "since": bb.lived, "from": frm, "methods": {}}
            if frm == "hypothesis":
                bb.current_goal["hypothesis"] = "h0"
            q_word = other or word
            bb.open_questions = {q_word: {"asked": q_word, "frame": None, "tick": bb.lived}}
            n = len(bb.goal_history or [])
            bb.lived += 1
            r = bb.answer_question(q_word, text, understood=True, who="ollama", save=False)
            done = (bb.goal_history or [])[n:]
            return r, (done[0] if done else None)

        r1, row1 = ask_and_answer("수", "hypothesis", "수는 하나, 둘, 셋처럼 세는 거야.")
        results.append(check(f"가설 확인 일: 부모 자리 대답으로 끝남({(row1 or {}).get('how')}, {(row1 or {}).get('found')}), "
                             f"그 대답으로 가설 확인({heard_h[-1] if heard_h else None})",
                             r1.get("applied") and row1 and row1["word"] == "수" and row1["found"] is True
                             and row1["how"] == "물어서 들음" and not bb.current_goal
                             and heard_h and heard_h[-1][0] == "수"))
        r2, row2 = ask_and_answer("별자리", "self", "별자리는 별들을 이어서 그린 그림이야.")
        results.append(check(f"스스로 궁금한 일도 같음({(row2 or {}).get('how')})",
                             row2 and row2["found"] is True and row2["how"] == "물어서 들음"))
        for i in range(bb.GENERIC_AFTER):                 # 여러 낱말에 똑같이 들은 대답 = 알맹이 없는 대답(겪어서 앎)
            bb.heard_answers.setdefault(f"낱말{i}", []).append(
                {"text": "몰라", "tick": 0, "from": "ollama", "asked": f"낱말{i}", "understood": True})
        r3, row3 = ask_and_answer("구름", "hypothesis", "몰라")
        still3 = (bb.current_goal or {}).get("word")
        bb.current_goal = None
        r4, row4 = ask_and_answer("바다", "self", "강은 물이 흐르는 곳이야.", other="강")
        still4 = (bb.current_goal or {}).get("word")
        results.append(check(f"'몰라'로는 안 끝남(하던 일 '{still3}'), 다른 낱말 대답으로도 안 끝남(하던 일 '{still4}')",
                             row3 is None and still3 == "구름" and row4 is None and still4 == "바다"))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
