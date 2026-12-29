"""스스로 궁금해서 잡은 일 끝내기 시험(진행기록 150).

  1. 찾던 것에 손을 뻗을 때 한 번 누르기·두 번 누르기를 겪은 게 같으면(둘 다 '안 바뀜') 이 자리에서 덜 해 본 쪽 —
     그것도 같으면 먼저 한 번 누르기. 겪은 게 다르면 바뀌던 쪽.
  2. 전에 열어 본 폴더(눌러 보니 폴더로 감): 스스로 궁금해서 잡은 일이면 손을 뻗음(그것을 열어 보는 게 그 일), 사람이
     부탁한 일이면 그대로 안 뻗음(찾는 게 폴더가 아님).
  3. 전에 열어 본 폴더 '내파일'을 스스로 잡은 일로 삼으면 눈앞에 있으니 몇 걸음(5걸음) 안에 열어 보고 끝냄 — 고치기 전엔
     손을 안 뻗어서 다른 길로 헤매다 끝냄(이 시험 세상에서 23걸음, LLM 부모와는 150걸음 넘게 못 끝냄 — 진행기록 150).
  4. 이미 알아낸 것(읽은 것·열어 본 폴더·스스로 잡아서 해낸 일 — '사전.exe'와 '사전'은 하나)은 또 마주쳐도 더 궁금해지지
     않음, 새것은 궁금해짐. 열어 본 폴더 이름을 사람 말로 들어도 궁금한 것에 다시 안 들어감.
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
        random.seed(41)
        bb = baby.Baby()
        bb.live(3)
        w = bb._active_world()
        w.person.talk_rate = 0.0
        w.person.AWAY_RATE = 0.0
        if getattr(w, "friend", None) is not None:
            w.friend.VISIT_RATE = 0.0

        # 1. 한 번·두 번 누르기
        real_fc = bb.experience_forecasts
        bb.last_signal = ("scr:home", "chg:same", "link:yes", "who:quiet", "match:no")

        def fake(change_follow=False, change_run=False, ef=0.1, er=0.1):
            out = {}
            for a in baby.ACTIONS:
                out[a] = {"alternatives": [{"signal": ["scr:home", "chg:same"], "weight": 1.0}],
                          "exploration_weight": 0.1, "prediction": None}
            if change_follow:
                out["follow"]["alternatives"] = [{"signal": ["scr:folder", "chg:new"], "weight": 1.0}]
            if change_run:
                out["run"]["alternatives"] = [{"signal": ["scr:app", "chg:new"], "weight": 1.0}]
            out["follow"]["exploration_weight"], out["run"]["exploration_weight"] = ef, er
            return out

        picks = {}
        for name, kw in (("같음·두 번을 덜 해 봄", dict(ef=0.07, er=0.23)), ("같음·한 번을 덜 해 봄", dict(ef=0.23, er=0.07)),
                         ("같음·덜 해 본 것도 같음", dict()), ("두 번이 바뀜", dict(change_run=True, ef=0.3, er=0.05)),
                         ("한 번이 바뀜", dict(change_follow=True, ef=0.05, er=0.3))):
            fc = fake(**kw)
            bb.experience_forecasts = lambda key=None, _fc=fc: _fc
            picks[name] = bb._reach_action(w)
        bb.experience_forecasts = real_fc
        results.append(check(f"손 뻗기 한 번·두 번: {picks}",
                             picks == {"같음·두 번을 덜 해 봄": "run", "같음·한 번을 덜 해 봄": "follow",
                                       "같음·덜 해 본 것도 같음": "follow", "두 번이 바뀜": "run", "한 번이 바뀜": "follow"}))

        # 2. 전에 열어 본 폴더
        for _ in range(3):
            if w.screen.kind == "home":
                break
            w.step("home", None, 0)
        names = [w.screen.resolve(t) for t in w.screen.visible()]
        folder = next((n for n in names if n and "." not in n), None)
        here = bb._node_of(w.screen)
        bb._maps()["edges"].setdefault(here, {})[folder] = "folder:" + str(folder)
        bb.current_goal = {"word": folder, "since": bb.lived, "from": "self", "methods": {}}
        bb._computer_focus(w)
        self_reach = bb._sees_what_it_seeks(w)
        bb.current_goal = {"word": folder, "since": bb.lived, "from": "simulation", "frame": "_ 찾아 ~줘", "methods": {}}
        bb._computer_focus(w)
        asked_reach = bb._sees_what_it_seeks(w)
        bb.current_goal = None
        results.append(check(f"전에 열어 본 폴더 '{folder}': 스스로 궁금한 일이면 손을 뻗음({self_reach}), "
                             f"사람이 부탁한 일이면 안 뻗음({asked_reach})",
                             folder is not None and self_reach is True and asked_reach is False))

        # 3. 스스로 잡은 일로 몇 걸음 안에 열어 보고 끝냄
        start = bb.lived
        bb.current_goal = {"word": folder, "since": bb.lived, "from": "self", "methods": {}}
        bb.pending_utterance = {}
        n_hist = len(bb.goal_history or [])
        for _ in range(30):
            bb.live(1)
            if len(bb.goal_history or []) > n_hist:
                break
        done = (bb.goal_history or [])[n_hist:]
        row = done[0] if done else {}
        results.append(check(f"스스로 잡은 일 '{folder}': {row.get('found')} ({row.get('how')}, {bb.lived - start}걸음)",
                             bool(row) and row.get("word") == folder and row.get("found") is True
                             and bb.lived - start <= 5))
        # 4. 이미 알아낸 것은 더 궁금해지지 않음
        opened = bool(((bb.grounding or {}).get(folder) or {}).get("열어봄"))
        bb.pending_utterance = {}
        bb._hear_utterance(f"{folder} 정말 재미있지", "simulation", w)
        heard_back = folder in (bb.curiosity or {})
        bb.curiosity = {}
        bb.grounding.setdefault("폴더가", {})["열어봄"] = 1
        bb.read_pages["읽은말"] = {"text": "읽은말은 읽은 말이다.", "source": "sim:읽은말"}
        bb.solved_problems = list(bb.solved_problems or []) + [{"word": "놀이터.exe", "how": "run", "from": "self"}]
        for t_ in ("폴더가", "읽은말", "놀이터", "놀이터.exe", "새것이"):
            bb._wonder(t_)
        results.append(check(f"이미 알아낸 것은 더 안 궁금함: 열어 본 '{folder}'({opened})를 들어도 다시 궁금({heard_back}), "
                             f"궁금한 것 {bb.curiosity}",
                             opened and not heard_back and bb.curiosity == {"새것이": 1}))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
