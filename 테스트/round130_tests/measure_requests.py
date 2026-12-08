"""부탁 해내기 재기(시험이 아니라 재는 도구): 시뮬 세상에서 N걸음 살며 사람이 한 부탁마다 해냈는지 센다.

쓰기: python round130_tests/measure_requests.py [씨앗] [걸음] [잴 코드 폴더]
  (저장소 폴더에서 직접 돌리지 말고, 아래처럼 임시 폴더에 복사해서 돌린다 — 기억 파일이 임시 폴더에 생김)
결과: 말투(부탁 종류)마다 해냄/받음, 실행 부탁은 어떻게 끝났는지(대답하기로 끝 / 기다리다 끝 / 해냄).
"""
import json, os
import pathlib
import random
import shutil
import subprocess
import sys
import tempfile
from collections import Counter

ROOT = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else pathlib.Path(__file__).resolve().parents[1]   # 셋째 값: 잴 코드 폴더
FILES = ("baby.py", "computer_world.py", "long_memory.py", "language_learning.py", "memory_vault.py",
         "method_learning.py", "concepts.py", "hypotheses.py", "person_watch.py", "recall_practice.py",
         "learning_progress.py", "screen_world.py", "web_source.py")

INNER = r'''
import json, random, sys, pathlib
from collections import Counter
import baby, computer_world as cw
import language_learning as ll_
try:
    import memory_vault                                   # 재는 동안 시계로 하는 기억 잠금은 끔(걸음마다 같게)
    memory_vault.SEAL_INTERVAL = 10 ** 9
except ImportError:
    pass
seed, steps = int(sys.argv[1]), int(sys.argv[2])
import os as _os
# 견주기용(같은 세상에서 한 가지만 끄거나 바꿔서 잴 때): MEASURE_OFF=아기의 일 이름(쉼표로) → 그 일은 안 함,
# MEASURE_DICT=1 → 사전 세상(받아 둔 국립국어원 기초사전 3000개, dict_cache)에서 잼(없으면 내장 글 24개).
# MEASURE_SET=클래스.값=숫자(;로) → 세상(또는 Baby·FrameLearner 등 말 배우기) 값을 바꿈. 예) MEASURE_OFF=_watch_seeking  MEASURE_SET=SimPerson.SEEK_RATE=0
for _name in filter(None, (_os.environ.get("MEASURE_OFF") or "").split(",")):
    setattr(baby.Baby, _name.strip(), lambda self, *a, **k: None)
for _kv in filter(None, (_os.environ.get("MEASURE_SET") or "").split(";")):
    _k, _v = _kv.split("=", 1)
    _cls, _attr = _k.strip().split(".")
    setattr(getattr(baby if _cls == "Baby" else (ll_ if hasattr(ll_, _cls) else cw), _cls), _attr, float(_v))
baby.MEMORY_FILE = str(pathlib.Path("memory.json").resolve())
baby.set_setting("world", "computer")
random.seed(seed)
got, done, how, qhow = Counter(), Counter(), Counter(), Counter()
_GROW, _START = [], [None]                                 # 자람 보기: [부탁 받은 걸음, 부탁 종류, 해냄]
orig = cw.SimPerson.maybe_talk
def maybe_talk(self, screen):
    before = dict(self.pending) if self.pending else None
    r = orig(self, screen)
    if before is None and self.pending is not None:
        got[self.pending["intent"]] += 1
        _START[0] = globals().get("_now", lambda: None)()
        globals().get("_TR", []).append({"k": "ask", "t": globals().get("_now", lambda: None)(), "intent": self.pending["intent"], "word": self.pending.get("word")})
    elif before is not None and self.pending is None:
        it = before["intent"]
        good = bool(r) and r.get("type") == "tone" and r.get("good")
        _GROW.append([_START[0], it, bool(good)])
        if good:
            done[it] += 1
        globals().get("_TR", []).append({"k": "end", "t": globals().get("_now", lambda: None)(), "intent": it, "word": before.get("word"), "good": bool(good), "age": before.get("age"), "r": (r or {}).get("type")})
        if it == "run_request":
            how["해냄" if good else ("말로 대답해서 끝" if before["age"] <= 2 else "기다리다 끝")] += 1
        if it == "question":
            kind = (r or {}).get("type")
            qhow["맞게 대답" if good else ("몰라 → 알려 줌" if kind == "teach" else
                  ("틀리게 대답" if before["age"] < self.QUESTION_PATIENCE - 1 and kind == "tone" else "대답 안 함"))] += 1
    return r
cw.SimPerson.maybe_talk = maybe_talk

# MEASURE_TRACE=파일 → 따라가 보기: 들은 말·고른 것·결과·목표 끝을 그 파일에(재는 값은 그대로)
import language_learning as _ll
_TR = []
_tp = _os.environ.get("MEASURE_TRACE")
def _now():
    bb = globals().get("b")
    return getattr(bb, "lived", None)
if _tp:                                                   # 켰을 때만 엿봄(안 켜면 전과 똑같이 돎)
    _orig_up = _ll.FrameLearner.update
    def _up(self, frame, option, success, tick=None):
        _TR.append({"k": "upd", "t": tick, "frame": frame, "opt": option, "ok": success})
        return _orig_up(self, frame, option, success, tick)
    _ll.FrameLearner.update = _up
    _orig_hu = baby.Baby._hear_utterance
    def _hu(self, text, source, env=None):
        r = _orig_hu(self, text, source, env)
        pend = getattr(self, "pending_utterance", None) or {}
        m, f = self._language()
        fr = pend.get("frame")
        _TR.append({"k": "hear", "t": self.lived, "text": text, "src": source, "frame": fr, "opt": pend.get("option"), "word": pend.get("word"),
                    "belief": ({o: round(v, 2) for o, v in f.belief(fr).items()} if fr else None),
                    "say": (r or {}).get("say") if isinstance(r, dict) else None})
        return r
    baby.Baby._hear_utterance = _hu
    _orig_fg = baby.Baby._finish_goal
    def _fg(self, found, how):
        g = dict(self.current_goal or {})
        _TR.append({"k": "goal_end", "t": self.lived, "word": g.get("word"), "from": g.get("from"), "frame": g.get("frame"),
                    "since": g.get("since"), "found": bool(found), "how": how})
        return _orig_fg(self, found, how)
    baby.Baby._finish_goal = _fg
    _orig_cs = cw.ComputerWorld.step
    def _cs(self, action, prev_sit=None, years=None, query=None):
        r = _orig_cs(self, action, prev_sit, years, query)
        scr = self.screen
        _TR.append({"k": "act", "t": _now(), "a": action, "q": query, "kind": getattr(scr, "kind", None),
                    "title": getattr(scr, "title", None)})
        return r
    cw.ComputerWorld.step = _cs
    if hasattr(baby.Baby, "_ask_help"):                    # 도와 달라고 한 때: 어느 화면에서, 그때 사람이 기다리던 부탁
        _orig_ah = baby.Baby._ask_help
        def _ah(self, env, sg):
            pp = getattr(env.person, "pending", None) or {}
            _TR.append({"k": "askhelp", "t": self.lived, "word": sg.get("word"), "from": sg.get("from"),
                        "screen": self._node_of(env.screen), "pending": pp.get("intent"), "pword": pp.get("word"),
                        "away": getattr(env.person, "away", 0) > 0})
            return _orig_ah(self, env, sg)
        baby.Baby._ask_help = _ah

    # MEASURE_PROBE=시작-끝 (MEASURE_TRACE와 같이) → 그 걸음들에서 부탁받은 걸 찾을 때 어느 길로 행동을 골랐나(계획·덩어리·
    # 눈앞에 보임·머릿속 지도·덜 해 본 방법)를 흔적에 'why'로 남김. 계획이 안 떠오르면 '찾기'로 시작하는 상상한 길도 남김.
    _PR = _os.environ.get("MEASURE_PROBE")
    if _PR:
        _lo, _hi = map(int, _PR.split("-"))
        def _wrap(name):
            fn = getattr(baby.Baby, name, None)
            if fn is None:
                return
            def w(self, *a, **k):
                r = fn(self, *a, **k)
                if _lo <= (self.lived or 0) <= _hi:
                    extra = {}
                    if name == "_goal_plan":
                        extra = {"kinds": list(self._goal_kinds()),
                                 "steps": [(s.get("action"), sorted(s.get("after") or [])[:6]) for s in (r or [])]}
                        if not r:
                            d_, w_ = self._plan_reach()
                            paths = self.imagine_action_sequences(depth=d_, width=w_, first_action="search")
                            extra["now"] = sorted(self.last_signal or [])
                            extra["search_paths"] = [[(s["action"], sorted(x for x in s["after"] if x.startswith(("scr:", "match:"))))
                                                      for s in p["steps"]] + [round(p["weight"], 3)] for p in paths[:6]]
                    _TR.append({"k": "why", "t": self.lived, "fn": name,
                                "ret": (r if isinstance(r, (str, bool, type(None))) else ("plan" if name == "_goal_plan" else str(r)[:80])),
                                **extra})
                return r
            setattr(baby.Baby, name, w)
        for _n in ("_goal_plan", "_map_route", "_sees_what_it_seeks", "_chunk_next", "_try_new_method", "_reach_action", "_wants_output"):
            _wrap(_n)
import time as _time
b = baby.Baby()
_t0 = _time.time()
b.live(steps)
_secs = round(_time.time() - _t0)
person = b._active_world().person
hl = list(getattr(person, "hint_log", None) or [])       # [부탁 종류, 귀띔 수, 해냄] (시뮬 사람이 도와준 것)
half = len(hl) // 2
def _part(rows):
    return {"부탁": len(rows), "귀띔 평균": round(sum(r[1] for r in rows) / len(rows), 2) if rows else None,
            "해냄": sum(1 for r in rows if r[2])}
goals = {}
for g in b.goal_history:                                  # 목표가 어디서 왔나(사람·스스로·떠올리기 등)마다 [찾음, 전체]
    row = goals.setdefault(str(g.get("from")), [0, 0])
    row[0] += bool(g.get("found"))
    row[1] += 1
items = b._recall().items.values()
# 자람(2026-12-08 사용자가 정한 재는 법): 같은 아기가 겪을수록 나아지나 — '언급' 뺀 부탁을 받은 걸음으로 나눠
# 앞 절반·뒤 절반, 구간마다 [해냄, 받음]. 끝날 때 아직 기다리던 부탁은 안 셈.
_W = int(_os.environ.get("MEASURE_WINDOW") or 250)
_rows = [r for r in _GROW if r[1] != "mention" and r[0] is not None]
def _rate(rs):
    return [sum(1 for r in rs if r[2]), len(rs)]
_kinds = sorted({r[1] for r in _rows})
grow = {"구간 걸음": _W,
        "구간마다 [해냄, 받음]": [_rate([r for r in _rows if i * _W <= r[0] < (i + 1) * _W]) for i in range((steps + _W - 1) // _W)],
        "앞 절반": _rate([r for r in _rows if r[0] < steps / 2]),
        "뒤 절반": _rate([r for r in _rows if r[0] >= steps / 2]),
        "말투마다 [앞 절반, 뒤 절반]": {k: [_rate([r for r in _rows if r[1] == k and r[0] < steps / 2]),
                                       _rate([r for r in _rows if r[1] == k and r[0] >= steps / 2])] for k in _kinds}}
if _tp:
    m_, f_ = b._language()
    open(_tp, "w", encoding="utf-8").write(json.dumps({"trace": _TR, "values": {str(k): v for k, v in f_.values.items()},
        "targets": {str(k): dict(v) for k, v in f_.targets.items()}, "not_targets": {str(k): dict(v) for k, v in f_.not_targets.items()},
        "forms": {str(k): dict(v) for k, v in f_.forms.items()}}, ensure_ascii=False, default=str))
print(json.dumps({"seed": seed, "steps": steps, "grow": grow, "got": got, "done": done, "run_how": how, "question_how": qhow,
                  "read_pages": len(b.read_pages), "goals": goals,
                  "recall_ok_fail": [sum(i.get("ok", 0) for i in items), sum(i.get("fail", 0) for i in items)],
                  "stage": baby.stage_for_learning(b),
                  "plan": (b._plan_view() if hasattr(b, "_plan_view") else None),
                  "chunks": (b._chunk_view() if hasattr(b, "_chunk_view") else None),
                  "seconds": _secs,
                  "seek": [r[2] for r in getattr(person, "seek_log", [])],
                  "help": (b._help_view() if hasattr(b, "_help_view") else None),
                  "askhelp": (b._ask_view() if hasattr(b, "_ask_view") else None),
                  "mind": (b._mind_view() if hasattr(b, "_mind_view") else None),
                  "know": (b._know_view() if hasattr(b, "_know_view") else None),
                  "speech": (b._speech_view() if hasattr(b, "_speech_view") else None),
                  "steps": ({k: v for k, v in b._step_view().items() if k not in ("말투마다", "최근")}
                            if hasattr(b, "_step_view") else None),
                  "sleep": (getattr(b, "sleep_state", None) or {}).get("count"),
                  "world_pages": len(list(b._active_world().source.titles())),
                  "people": (b._people_view() if hasattr(b, "_people_view") else None),
                  "friend_learned": (len(b._active_world().friend.learned)
                                     if getattr(b._active_world(), "friend", None) is not None else None),
                  "off_set": [_os.environ.get("MEASURE_OFF"), _os.environ.get("MEASURE_SET")],
                  "milestones": dict((getattr(b, "milestone_state", None) or {}).get("reached", {})),
                  "hints": {"앞 절반": _part(hl[:half]), "뒤 절반": _part(hl[half:]),
                            "도울 마음": dict(getattr(person, "help", None) or {}),
                            "아기가 물어본 부탁": [sum(1 for r in hl if len(r) > 3 and r[3]),
                                                 sum(1 for r in hl if len(r) > 3 and r[3] and r[2])]}}, ensure_ascii=False))
'''


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 13
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else 1500
    with tempfile.TemporaryDirectory(prefix="baby-measure-") as td:
        d = pathlib.Path(td)
        for name in FILES:
            if (ROOT / name).exists():                  # 뺀 파일(예: 12-08에 뺀 method_learning.py)은 건너뜀
                shutil.copy(ROOT / name, d / name)
        if os.environ.get("MEASURE_DICT"):
            # 사전 세상(국립국어원 기초사전 3000개)에서 잼: 사전 읽는 코드와 받아 둔 사전(dict_cache)을 같이 둠.
            # 없으면 내장 글 24개짜리 세상(전과 같음)
            if not (ROOT / "dict_cache").is_dir():
                raise SystemExit("MEASURE_DICT: 받아 둔 사전(dict_cache)이 없음")
            shutil.copy(ROOT / "dict_loader.py", d / "dict_loader.py")
            os.symlink(ROOT / "dict_cache", d / "dict_cache")
        (d / "inner.py").write_text(INNER, encoding="utf-8")
        env = dict(os.environ, PYTHONHASHSEED="0")          # 글자 묶음 순서도 매번 같게(다시 재면 같은 값)
        r = subprocess.run([sys.executable, "-B", "inner.py", str(seed), str(steps)], cwd=d, text=True,
                           encoding="utf-8", errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=7200, env=env)
        line = [l for l in r.stdout.splitlines() if l.startswith("{")]
        print(line[-1] if line else r.stdout[-2000:])


if __name__ == "__main__":
    main()
