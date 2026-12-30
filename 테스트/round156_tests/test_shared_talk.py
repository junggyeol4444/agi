"""스스로 거는 말도 받아 준 것은 다시 꺼내지 않음 시험(진행기록 156).

  1. 아직 나눈 게 없으면 마음에 둔 것을 말함. 그 사람이 알맹이 있게 대답하면 다음엔 화면에서 아직 안 나눈 것으로 눈길을
     옮겨 그것을 말하고, 화면의 것을 다 나눴으면 소리만 냄. 그 사람과 나눈 지 오래되면(UTTERANCE_PATIENCE) 다시 말함.
  2. 부모 자리 대답: 알맹이 없는 대답('…')은 나눈 것이 안 되고(다시 물을 수 있음), 알맹이 있는 대답은 나눈 것이 됨.
  3. 물음 칸에서 나눈 것은 그 사람이 말을 걸어 올 때도 이미 둘이 아는 것 — 그것만 따라 하지는 않음.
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
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(56)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        m, f = bb._language()
        names = ["사전.exe", "메모장.exe", "시계.exe"]
        env.screen = cw.Screen("home", None, names, set(names), source="home")
        for n in names + [x.rsplit(".", 1)[0] for x in names] + ["결혼"]:
            f.heard_units[n] = 10
        who = env.person.kind
        bb._talk_shared = None
        env.focus = "사전.exe"
        t1, _ = bb._speak_self("사전.exe", env=env)
        bb._note_shared(t1, "사전.exe", who)
        env.focus = "사전.exe"
        t2, _ = bb._speak_self("사전.exe", env=env)
        moved = env.focus
        bb._note_shared(t2, moved, who)
        rest = [n for n in names if n not in (t1, t2, moved)]
        bb._note_shared(rest[0], rest[0], who)
        env.focus = "사전.exe"
        t3, o3 = bb._speak_self("사전.exe", env=env)
        bb.lived += bb.UTTERANCE_PATIENCE + 1
        env.focus = "사전.exe"
        t4, _ = bb._speak_self("사전.exe", env=env)
        results.append(check(f"스스로 말 걸기: 처음 '{t1}' → 받아 준 뒤엔 다른 것 '{t2}'(눈길 {moved}) → 다 나눴으면 '{t3}' → "
                             f"오래 지나면 다시 '{t4}'",
                             t1 == "사전.exe" and t2 == moved and moved in names and moved != "사전.exe"
                             and t3 == "…" and o3 is None and t4 == "사전.exe"))

        bb._talk_shared = None
        bb.open_questions = {"시계.exe": {"asked": "시계.exe", "frame": None, "tick": bb.lived}}
        bb.answer_question("시계.exe", "…", True, who="ollama", save=False)
        empty = "시계.exe" in bb._shared_now("ollama")
        bb.open_questions = {"시계.exe": {"asked": "시계.exe", "frame": None, "tick": bb.lived}}
        bb.answer_question("시계.exe", "시간을 알려 주는 거야", True, who="ollama", save=False)
        full = "시계.exe" in bb._shared_now("ollama")
        results.append(check(f"알맹이 없는 대답은 나눈 것 아님({not empty}), 알맹이 있는 대답은 나눈 것({full})",
                             not empty and full))

        bb._talk_shared = None
        bb.pending_utterance = {}
        env.screen = cw.Screen("page", "결혼", ["결혼", "이야기"], set(), source="dict", text="결혼 이야기")   # 같이 보는 것
        real_choose = f.choose
        f.choose = lambda frame_, allowed=ll.OPTIONS, heard=False: (ll.SAY_ECHO if ll.SAY_ECHO in allowed else ll.JUST)
        fresh = bb._hear_utterance("결혼 이야기네", "simulation", env)
        bb.pending_utterance = {}
        bb._note_shared("결혼", "결혼", "simulation")
        shared = bb._hear_utterance("결혼 이야기네", "simulation", env)
        f.choose = real_choose
        results.append(check(f"물음 칸에서 나눈 것은 말을 걸어 와도 이미 아는 것: 나누기 전 '{fresh.get('say')}', 나눈 뒤 "
                             f"'{shared.get('say')}'({shared.get('source')})",
                             fresh.get("say") == "결혼" and shared.get("source") == ll.JUST))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
