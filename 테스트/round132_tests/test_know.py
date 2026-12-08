"""내가 모르는 걸 알기(아는 느낌) 시험.

  근거: 4~5살 아이는 틀린 기억·약한 기억에 덜 확신하고, 가장 확신 없는 답을 스스로 뺀다(Hembacher & Ghetti 2014,
  두 번 본 것에 더 확신). 어린아이는 자신만만한 편이고 겪으며 가려진다.

  1. 대답할 거리가 어디서 왔나: 읽은 것은 오래돼도 '읽음'(기억이 흐려지지 않음 — 2026-12-08부터), 들은 것 '들음',
     지어낸 문장 '지어냄'.
  2. 처음엔 다 안다고 여김(자신만만) → 그냥 대답.
  3. 그런 거리로 한 대답이 틀렸다는 반응을 겪을수록 아는 느낌이 줄어 → 묻듯이 대답(…?) → '몰라'.
     읽은 적도 들은 적도 없는 말은 처음부터 '몰라'(지어내거나 되풀이하지 않음 — 사용자가 정함).
     맞았다는 반응을 겪으면 다시 대답.
  4. '몰라' 했더니 사람이 알려 줌: 머릿속 대답과 거의 같았으면 알았던 것(그런 거리를 더 믿음), 달랐으면 몰랐던 게 맞음.
  5. 사람 반응(좋아함/아님)이 그 대답의 거리에 이어짐(엔진 연결). 알맹이 있는 대답이 틀렸을 때 이런 물음에 대답하는 게
     맞다는 걸 아직 잘 모르면 '대답하기로 한 것' 탓(아는 느낌엔 안 셈) — 더 모르는 쪽을 탓함. 알맹이 없이(그 말을 되풀이하거나 지어내서) 한 대답이
     틀리면 몰라서 틀린 것 — '이런 물음엔 대답한다'를 틀린 걸로 배우지 않음(읽은 걸로 틀리면 셈).
  6. 엔진: 살면서 사람이 물으면 아는 느낌을 거쳐 대답함. 저장 후에도 그대로, 성장 보기에 '아는 느낌'.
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
        random.seed(43)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        words = sorted(t for t in env.source.titles() if len(t) >= 2)
        w1, w2, w3 = words[:3]

        # 1. 거리
        bb.read_pages[w1] = {"text": f"{w1}는 바다에 사는 큰 동물이다.", "times": 1}
        bb._recall().learned(w1, bb.lived)
        bb.read_pages[w2] = {"text": f"{w2}는 땅에서 자란다.", "times": 1}
        bb._recall().learned(w2, bb.lived)
        bb._recall().items[w2]["last"] = bb.lived - 1000
        bins = (bb._know_bin(w1, "📖 직접 읽음"), bb._know_bin(w2, "📖 직접 읽음"),
                bb._know_bin(w3, "👂 들은 것(확인 안 됨)"), bb._know_bin(w3, "🗣 배운 말로 지어냄(확인 안 됨)"),
                bb._know_bin(w3, "👂 남이 모를 때 하던 말을 흉내"))
        results.append(check(f"거리: 읽음·오래된 것도 읽음·들음·지어냄(몰라 흉내는 없음) {bins}",
                             bins == ("읽음", "읽음", "들음", "지어냄", None)))

        # 2. 처음엔 자신만만
        bb.know_state = {}
        r0 = bb._know_check(w3, "지어낸 말", "🗣 배운 말로 지어냄(확인 안 됨)")
        results.append(check("처음엔 다 안다고 여김 → 그냥 대답", r0[0] == "지어낸 말" and r0[2]["bin"] == "지어냄"))

        # 3. 틀렸다는 반응을 겪을수록 → 묻듯이 → 몰라('몰라'를 알 때), 맞았다는 반응이면 다시 대답
        bb.heard_answers.setdefault(w3, []).append({"text": "몰라", "tick": 1})
        said = []
        for _ in range(5):
            r = bb._know_check(w3, "지어낸 말", "🗣 배운 말로 지어냄(확인 안 됨)")
            said.append(r[0])
            bb._know_feedback({"know": r[2]}, False)
        row = list(bb._knows()["bins"]["지어냄"])
        for _ in range(5):
            bb._know_feedback({"know": {"bin": "지어냄", "said": "x"}}, True)
        back = bb._know_check(w3, "지어낸 말", "🗣 배운 말로 지어냄(확인 안 됨)")[0]
        results.append(check(f"틀렸다는 반응을 겪을수록 묻듯이 → '몰라', 맞았다는 반응을 겪으면 다시 대답 {said} {row} → {back}",
                             said[0] == "지어낸 말" and "지어낸 말?" in said and said[-1] == "몰라"
                             and back == "지어낸 말"))

        # 3-2. 읽은 적도 들은 적도 없는 말은 처음부터 '몰라'(그 말을 들어 본 적 없어도) — 지어내거나 되풀이하지 않음
        fresh = next(t for t in reversed(words) if t not in bb.read_pages and t not in bb.heard_answers)
        saved_heard = bb.heard_answers
        bb.heard_answers = {k: [a for a in v if a.get("text") != "몰라"] for k, v in saved_heard.items()}
        dunno_text, dunno_where = bb._answer_text(fresh)
        bb.heard_answers = saved_heard
        bb.read_pages[fresh] = {"text": f"{fresh}는 이런 것이다.", "times": 1}
        knows_text = bb._answer_text(fresh)[0]
        del bb.read_pages[fresh]
        results.append(check(f"모르는 말은 '몰라'라는 말을 들어 본 적 없어도 '몰라'({dunno_where}), 읽고 나면 읽은 걸로 대답",
                             dunno_text == "몰라" and bb._know_bin(fresh, dunno_where) is None
                             and knows_text == f"{fresh}는 이런 것이다."))

        # 4. '몰라' 뒤에 사람이 알려 줌 → 머릿속 대답과 맞춰 봄
        st = bb._knows()
        st["bins"]["들음"] = [1, 3]
        cand = f"{w1}는 바다에 사는 큰 동물이다"
        r = bb._know_check(w1, cand, "👂 들은 것(확인 안 됨)")
        before = list(st["bins"]["들음"])
        bb._know_taught({"know": r[2]}, f"{w1}는 바다에 사는 큰 동물이다.")
        after_same = list(st["bins"]["들음"])
        st["bins"]["들음"] = [1, 3]
        r2 = bb._know_check(w1, "전혀 다른 말 아무거나", "👂 들은 것(확인 안 됨)")
        bb._know_taught({"know": r2[2]}, f"{w1}는 바다에 사는 큰 동물이다.")
        after_diff = list(st["bins"]["들음"])
        results.append(check(f"'몰라' 뒤 알려 준 것과 맞춰 봄: 같았으면 알았던 것, 달랐으면 몰랐던 게 맞음 {before}→{after_same} / [1, 3]→{after_diff}",
                             r[0] == "몰라" and r2[0] == "몰라" and after_same == [2, 3] and after_diff == [1, 4]))

        # 5. 사람 반응이 그 대답의 거리에 이어짐 — 이런 물음엔 대답하는 게 맞다고 잘 알 때만 틀림이 아는 느낌으로 감
        bb.know_state = {}
        st = bb._knows()
        mm, ff = bb._language()
        for _ in range(4):
            ff.update("_ 뭐야", "answer", True, bb.lived)        # '뭐야'엔 대답하는 게 맞다고 여러 번 겪음
        bb.pending_utterance = {"frame": "_ 뭐야", "word": w1, "option": "answer", "tick": bb.lived,
                                "text": f"{w1} 뭐야", "source": "simulation",
                                "know": {"bin": "읽음", "cand": "x", "said": "x"}}
        bb._hear_tone("아니야", False)
        sure_frame = list(st["bins"]["읽음"])
        bb.pending_utterance = {"frame": "_ 처음 보는 말투", "word": w1, "option": "answer", "tick": bb.lived,
                                "text": f"{w1} 처음 보는 말투", "source": "simulation",
                                "know": {"bin": "읽음", "cand": "x", "said": "x"}}
        bb._hear_tone("아니야", False)
        unsure_frame = list(st["bins"]["읽음"])
        results.append(check(f"대답하는 게 맞는 물음에서 틀리면 그 거리(읽음)에 틀림, 처음 보는 말투면 대답하기 쪽 탓 {sure_frame} {unsure_frame}",
                             sure_frame == [3, 2] and unsure_frame == [3, 2] and not bb.pending_utterance))
        # 5-2. 알맹이 없이(되풀이) 한 대답이 틀리면 말투 배움('이런 물음엔 대답')은 그대로, 읽은 걸로 틀리면 셈
        m, f = bb._language()
        frame = "_ 무엇일까"
        def ev():
            g, b = f.evidence(frame, "answer")
            return g, b
        before = ev()
        bb.pending_utterance = {"frame": frame, "word": w1, "option": "answer", "tick": bb.lived,
                                "text": f"{w1} 무엇일까", "source": "simulation",
                                "know": {"bin": "되풀이", "cand": w1, "said": w1}}
        bb._hear_tone("아니야", False)
        after_empty = ev()
        bb.pending_utterance = {"frame": frame, "word": w1, "option": "answer", "tick": bb.lived,
                                "text": f"{w1} 무엇일까", "source": "simulation",
                                "know": {"bin": "읽음", "cand": "x", "said": "x"}}
        bb._hear_tone("아니야", False)
        after_read = ev()
        results.append(check(f"몰라서 틀린 대답(되풀이)은 '대답하기'를 틀린 걸로 안 배움, 읽은 걸로 틀리면 셈 {before}→{after_empty}→{after_read}",
                             after_empty == before and after_read[1] > after_empty[1]
                             and st["bins"]["되풀이"][1] == 2))

        # 6. 엔진: 사람이 물으면 아는 느낌을 거쳐 대답
        bb.know_state = {}
        person = env.person
        person.talk_rate = 0.6
        for attr in ("SEEK_RATE", "AWAY_RATE"):
            if hasattr(person, attr):
                setattr(person, attr, 0.0)
        n = 0
        for _ in range(400):
            bb.live_one()
            st = bb._knows()
            n = st["answered"] + st["unsure"] + st["dunno"]
            if n >= 2:
                break
        results.append(check(f"엔진: 사람이 물으면 아는 느낌을 거쳐 대답함({n}번)", n >= 2))

        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        results.append(check("저장 후에도 그대로, 성장 보기에 '아는 느낌'",
                             c2.know_state == bb.know_state and "아는 느낌" in str(c2.growth_view())))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
