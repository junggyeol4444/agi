"""하던 이야기로 알아듣기 시험 — 부탁한 사람이 덧붙인 말('시계 검색해 봐')을 새 부탁으로 듣지 않는다.

  근거: 아이는 같이 하던 일에 비춰 어른이 무엇을 말하는지 가린다(Tomasello & Akhtar 1995).
  전에는 '시계 실행해 줘' 뒤에 사람이 '시계 검색해 봐' 하면 '검색'을 할 말로 잡아 하던 일을 버렸고, 그냥 뒀던 부탁에
  사람이 '시계 찾아봐' 하고 덧붙이면 덧말마다 새 말로 들어 앞 말을 '틀림'으로 끝내고 다시 골랐다.

  1. 찾던 중에 그 사람이 그 말을 넣어 덧붙이면(다른 말이 더 드물어도) 하던 일을 돕는 말로 들음 — 하던 일·기다리는 말 그대로.
  2. 찾던 중에 그 사람이 지금 화면에 보이는 이름을 말하면('내파일 눌러 볼래?') 그 이름을 할 말로 잡음.
  3. 그냥 뒀던 부탁에 그 사람이 같은 것을 다른 말로 또 하면 앞 말에 대한 덧말 — 찾으러 가고(앞 말을 찾기로), 무엇이
     맞았는지는 앞 말로 배움.
  4. 다른 사람(친구)의 말은 덧말로 보지 않음.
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
        random.seed(67)
        bb = baby.Baby()
        bb.live(5)
        env = bb._active_world()
        m, f = bb._language()

        def start(text, word, frame, option):
            bb.pending_utterance = {"frame": frame, "word": word, "option": option, "tick": bb.lived,
                                    "text": text, "source": "simulation"}
            bb.current_goal = ({"word": word, "since": bb.lived, "from": "simulation", "frame": frame}
                               if option == "find" else {})
            bb._step = None

        # 1. 그 말을 넣어 덧붙임
        f.heard["시계"] = 12                      # '시계'는 자주 들었고 '검색'은 처음 — 전엔 '검색'을 잡았음
        f.heard["검색"] = f.heard["검색해"] = 0
        start("시계 실행해줘", "시계", "_ 실행해줘", "find")
        old_pick = f.content_word(m.segments("시계 검색해 봐"), bb._known_words(), set())
        r = bb._hear_utterance("시계 검색해 봐", "simulation", env)
        pend = bb.pending_utterance
        results.append(check(f"찾던 중 '시계 검색해 봐' → 하던 일을 돕는 말({r.get('source')}), 하던 일 "
                             f"'{(bb.current_goal or {}).get('word')}' 그대로 (전 방식은 '{old_pick}'을 잡음)",
                             r.get("source") == "하던 일을 돕는 말로 들음" and bb.current_goal.get("word") == "시계"
                             and pend.get("text") == "시계 실행해줘" and old_pick not in (None, "시계")))

        # 2. 같이 보고 있는 이름
        start("군사 파일 열어줘", "군사", "_ 파일 열어줘", "find")
        f.heard["내파일"] = 5
        f.heard["볼"] = 0
        bb._in_view = lambda e: {"내파일", "프로그램"}
        r2 = bb._hear_utterance("내파일 눌러 볼래?", "simulation", env)
        step = getattr(bb, "_step", None) or {}
        results.append(check(f"찾던 중 '내파일 눌러 볼래?' → 화면에 보이는 '{step.get('word')}'을 할 말로, "
                             f"하던 일을 돕는 말({r2.get('source')})",
                             step.get("word") == "내파일" and r2.get("source") == "하던 일을 돕는 말로 들음"
                             and bb.current_goal.get("word") == "군사"))
        del bb._in_view

        # 3. 그냥 뒀던 부탁에 덧말
        start("시계 실행해줘", "시계", "_ 실행해줘", "ignore")
        before = list(f.values["_ 실행해줘"]["find"])
        f.last["_ 찾아봐"] = ["find", True]       # '찾아봐'엔 찾기가 맞았던 아기
        r3 = bb._hear_utterance("시계 찾아봐", "simulation", env)
        pend = bb.pending_utterance
        goal = bb.current_goal or {}
        after_hear = list(f.values["_ 실행해줘"]["find"])
        bb._hear_tone("고마워", True)
        learned = list(f.values["_ 실행해줘"]["find"])
        results.append(check(f"그냥 뒀던 부탁에 '시계 찾아봐' → 앞 말에 대한 덧말로 찾으러 감({r3.get('source')}, "
                             f"하던 일 '{goal.get('word')}' 틀 '{goal.get('frame')}'), 앞 말을 '틀림'으로 끝내지 않음 "
                             f"{before}→{after_hear}, 맞았다는 반응은 앞 말에 찾기로 배움 →{learned}",
                             pend.get("text") == "시계 실행해줘" and pend.get("option") == "find"
                             and goal.get("word") == "시계" and goal.get("frame") == "_ 실행해줘"
                             and after_hear == before and learned[0] == before[0] + 1
                             and bb._step_view().get("앞 말에 대한 덧말로 들음") == 1))

        # 4. 다른 사람의 말
        start("시계 실행해줘", "시계", "_ 실행해줘", "ignore")
        bb._hear_utterance("시계 뭐야?", "친구", env)
        pend = bb.pending_utterance
        results.append(check(f"친구가 '시계 뭐야?' → 덧말로 안 봄(새 말: '{pend.get('text')}')",
                             pend.get("text") == "시계 뭐야?" and pend.get("source") == "친구"))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
