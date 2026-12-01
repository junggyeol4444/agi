"""도와주다 줄이기 시험 — 사람이 헤매는 아기에게 귀띔하고, 잘하게 될수록 덜 돕는다.

  근거: 어른은 아이가 못 하면 더 구체적으로 돕고, 해내면 덜 돕는다(Wood·Bruner·Ross 1976, Wood & Middleton 1975).
  같은 말을 또 들으면 아이는 방금 한 대답·행동이 아니었다고 보고 바꾼다(되풀이 질문 — Siegal 1991 등).

  (세상 쪽: 시뮬 사람)
  1. 부탁하고 한참 못 하면 지금 화면에서 다음 할 것 하나를 귀띔(집 → '내파일 눌러 봐', 결과에 보이면 'X 눌러 봐',
     안 보이면 'X 찾아봐', 프로그램을 열어 두었으면 'X 실행해 봐').
  2. 귀띔한 걸 안 하면 같은 말을 다시, 하면 다시 말 안 함.
  3. 귀띔 없이 해내면 다음엔 덜 돕고(도울 마음이 줄어 0이면 귀띔 안 함), 못 하면 더 돕는다. 저장해도 그대로.
  (아기 쪽)
  4. 부탁받은 일을 하는 중에 그 일이나 보고 있는 것에 대한 말은 돕는 말로 듣는다(하던 일·기다리던 반응은 그대로).
     (일을 시킨 그 사람이 한 말일 때만 — 다른 사람의 말은 그 사람의 새 말)
     다음 걸음에 그 말에 나온 것에 행동을 해 본다.
  5. 같은 말을 또 들으면 방금 한 게 아니었다고 배우고 다른 걸 해 본다. 여러 번 겪으면 '눌러 봐'는 누르기,
     '찾아봐'는 찾기, '실행해 봐'는 실행으로 배운다. 처음 듣는 '눌러 볼래?'도 '눌러'가 같아서 누르기 쪽으로.
  6. 엔진: 진짜로 살면서 헤매는 파일 부탁에 사람이 귀띔하고, 아기가 따라 해서 해낸다. 저장 후에도 배운 것 그대로.
"""
import pathlib
import random
import tempfile
from collections import Counter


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
        random.seed(5)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        person = env.person
        person.talk_rate = 0.0
        person.pending = None
        bb.RECALL_PROB = 0.0
        files = env.files
        fpath = sorted(files.files)[0]
        fword = fpath.split("/")[-1].rsplit(".", 1)[0]
        H = person.HINT_AFTER

        # 1. 귀띔 내용
        env.screen = env._home()
        person.pending = {"intent": "file_request", "word": fword, "age": H}
        ev = person.maybe_talk(env.screen)
        t1 = (ev or {}).get("text", "")
        again = person.maybe_talk(env.screen)                 # 안 하고 그대로 있음 → 다시
        env.screen = env._open_folder("")                     # 내파일을 눌렀다
        quiet = person.maybe_talk(env.screen)
        for _ in range(person.HINT_GAP + 1):
            nxt = person.maybe_talk(env.screen)
            if nxt:
                break
        folder = fpath.split("/")[0]
        results.append(check("집에서 파일 부탁을 헤매면 '내파일 눌러 봐', 그다음 폴더 '… 눌러 봐'",
                             t1.startswith(cw.FILES_LINK + " 눌러") and (nxt or {}).get("text", "").startswith(folder + " 눌러")))
        results.append(check("귀띔한 걸 안 하면 같은 말을 다시, 하면 다시 말 안 함",
                             (again or {}).get("text") == t1 and quiet is None))

        page = sorted(env.source.titles())[0]
        env.screen = cw.Screen("results", page, [page], [page], source="search")
        person.pending = {"intent": "request", "word": page, "age": H}
        seen = (person.maybe_talk(env.screen) or {}).get("text", "")
        env.screen = env._home()
        env.screen.words = [w for w in env.screen.words if w != page]
        env.screen.links = {w for w in env.screen.links if w != page}
        person.pending = {"intent": "request", "word": page, "age": H}
        unseen = (person.maybe_talk(env.screen) or {}).get("text", "")
        prog = sorted(files.programs)[0]
        pword = prog.split("/")[-1].rsplit(".", 1)[0]
        env.screen = env._open_file(prog)
        person.pending = {"intent": "run_request", "word": pword, "age": H}
        run = (person.maybe_talk(env.screen) or {}).get("text", "")
        results.append(check("보이면 'X 눌러 봐', 안 보이면 'X 찾아봐', 프로그램을 열었으면 'X 실행해 봐'",
                             seen.startswith(page + " 눌러") and unseen.startswith(page + " ")
                             and ("찾아봐" in unseen or "검색해" in unseen)
                             and run.startswith(pword + " ") and ("실행해" in run or "켜 봐" in run)))

        # 3. 도울 마음
        person.help = {}
        for _ in range(3):
            person._end_help({"intent": "request", "hints": 0}, True)
        low = person.help["request"]
        person._end_help({"intent": "request", "hints": 2}, False)
        results.append(check("귀띔 없이 해내면 덜 돕고, 못 하면 더 돕는다", low < 0.25 < person.help["request"]))
        person.help["request"] = 0.0
        env.screen = env._home()
        person.pending = {"intent": "request", "word": page, "age": H}
        none_ = [person.maybe_talk(env.screen) for _ in range(10)]
        snap = env.snapshot()
        person.help["request"] = 0.5
        env.restore(snap)
        results.append(check("도울 마음이 0이면 귀띔 안 함, 저장해도 그대로",
                             not any(none_) and person.help.get("request") == 0.0))
        person.pending = None
        person.help = {}

        # 4. 아기: 하던 일을 돕는 말로 듣기
        def set_task(word, frame_text):
            m, f = bb._language()
            segs = m.segments(frame_text)
            frame = f.frame_of(segs, word)
            bb.current_goal = {"word": word, "since": bb.lived, "from": "simulation", "frame": frame}
            bb.pending_utterance = {"frame": frame, "word": word, "option": "find", "tick": bb.lived,
                                    "text": frame_text, "source": "simulation"}
            bb._step = None

        env.screen = env._home()
        set_task(fword, f"{fword} 파일 열어줘")
        goal_before, pend_before = dict(bb.current_goal), dict(bb.pending_utterance)
        r = bb._hear_utterance(f"{cw.FILES_LINK} 눌러 봐", "simulation", env)
        stp = dict(bb._step or {})
        same_task = (bb.current_goal.get("word") == goal_before["word"] and bb.current_goal.get("frame") == goal_before["frame"]
                     and bb.pending_utterance == pend_before)
        bb.live_one()
        results.append(check("부탁받은 일 중에 보이는 것에 대한 말은 돕는 말로(하던 일 그대로), 다음 걸음에 해 봄",
                             r.get("source") == "하던 일을 돕는 말로 들음" and same_task and stp.get("word") == cw.FILES_LINK
                             and (bb._step or {}).get("did") == stp.get("action")))
        other = sorted(t for t in env.source.titles() if t not in bb._in_view(env) and t != fword)[0]
        set_task(fword, f"{fword} 파일 열어줘")
        r2 = bb._hear_utterance(f"{other} 뭐야?", "simulation", env)
        results.append(check("하던 일과 상관없고 안 보이는 것에 대한 말은 돕는 말로 듣지 않음",
                             r2.get("source") != "하던 일을 돕는 말로 들음"))
        env.screen = env._home()
        set_task(fword, f"{fword} 파일 열어줘")
        r3 = bb._hear_utterance(f"{cw.FILES_LINK} 눌러 봐", "human", env)
        results.append(check("다른 사람(일을 시키지 않은 사람)의 말은 보이는 것에 대한 말이어도 그 사람의 새 말로 들음",
                             r3.get("source") != "하던 일을 돕는 말로 들음"
                             and bb.pending_utterance.get("source") == "human"))

        # 5. 같은 말을 또 들으면 아니었다 → 여러 번 겪으면 말투마다 맞는 행동
        def drill(text, word, right, rounds=40):
            for _ in range(rounds):
                set_task(word, f"{word} 파일 열어줘")
                bb._hear_utterance(text, "simulation", env)
                for _ in range(4):
                    s = bb._step
                    s["did"], s["did_tick"] = s["action"], bb.lived
                    if s["action"] == right:
                        bb._step_judge(True, "시험")
                        break
                    bb._hear_utterance(text, "simulation", env)      # 같은 말을 또 들음
            m, f = bb._language()
            frame = f.frame_of(m.segments(text), word)
            vals = bb.step_state["values"].get(frame, {})
            return max(vals, key=lambda a: vals[a][0] / sum(vals[a])) if vals else None

        env.screen = cw.Screen("results", fword, [fword], [fword], source="search")
        b1 = drill(f"{fword} 눌러 봐", fword, "follow")
        b2 = drill(f"{fword} 찾아봐", fword, "search")
        b3 = drill(f"{fword} 실행해 봐", fword, "run")
        results.append(check("여러 번 겪으면 '눌러 봐'는 누르기, '찾아봐'는 찾기, '실행해 봐'는 실행",
                             (b1, b2, b3) == ("follow", "search", "run")))
        picks = Counter()
        for _ in range(40):
            set_task(fword, f"{fword} 파일 열어줘")
            bb._hear_utterance(f"{fword} 눌러 볼래?", "simulation", env)
            picks[bb._step["action"]] += 1
        results.append(check("처음 듣는 '눌러 볼래?'도 '눌러'가 같아서 누르기를 가장 많이 고름",
                             picks.most_common(1)[0][0] == "follow"))

        # 6. 엔진: 진짜로 살면서
        bb.current_goal, bb.pending_utterance, bb._step = {}, {}, None
        env.screen = env._home()
        heard0 = bb.step_state.get("heard", 0)
        person.help = {}
        person.hint_log = []
        person._heard = None                  # 앞 시험에서 아기가 한 말이 남아 있지 않게
        set_task(fword, f"{fword} 파일 열어줘")
        person.pending = {"intent": "file_request", "word": fword, "age": 0}
        baby.SELF_GOAL_PROB = 0.0
        bb.HYPO_TEST_PROB = 0.0
        bb.IMITATE_PROB = 0.0
        person.HINT_AFTER = 1                 # 이 시험에서는 바로 돕는다(혼자 해내 버리면 귀띔이 안 나옴)
        for _ in range(person.PATIENCE + 2):
            bb.live_one()
            if person.pending is None:
                break
        done = person.hint_log[-1] if person.hint_log else None
        results.append(check("엔진: 헤매는 파일 부탁에 사람이 귀띔하고, 아기가 따라 해서 해냄",
                             bb.step_state.get("heard", 0) > heard0 and done is not None and done[1] >= 1 and done[2]))

        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        gv = c2.growth_view()
        results.append(check("엔진: 저장 후에도 배운 것 그대로, 성장 보기에 '도움말로 배운 것'",
                             c2.step_state == bb.step_state and "도움말로 배운 것" in str(gv)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
