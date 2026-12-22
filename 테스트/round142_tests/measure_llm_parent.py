"""LLM 부모로 재기(시험이 아니라 재는 도구): 사전 세상 집에서 N걸음 살며, 부모 자리에 코드로 짠 가짜 부모(SimPerson) 대신
작은 LLM을 앉힌다(2026-12-22 사용자: "LLM은 다운받아" — 가짜 부모는 내가 짠 대본이라 그걸로 잰 건 확신할 수 없음).
부모 자리는 실제로 쓸 때와 같은 길(baby.PARENT_SEAT = True → parent.ParentSeat + parent.OllamaParent)이고, 올라마에 닿는
통로(OllamaClient의 transport)만 이 PC 안의 llama.cpp로 바꾼다 — parent.py·computer_world.py 코드는 그대로.
  필요: pip install llama-cpp-python, 받은 모델 파일(GGUF) — MEASURE_LLM_MODEL=파일 경로(기본 /home/claude/llm/EXAONE-3.5-2.4B-Instruct-Q4_K_M.gguf).
  샘플링은 올라마 기본값(temperature 0.8, top_k 40, top_p 0.9, repeat_penalty 1.1), 씨앗은 재는 씨앗.
  모은 일은 measure_turns.py와 같은 모양(부모가 한 말 'utter', 아기 물음에 한 대답 'answer'). 가짜 부모가 하던 부탁·이름 붙이기·
  '맞아·아니야'(request·label·tone)는 LLM 부모에겐 없다.
세는 법은 talk_measure.py. 아래는 measure_turns.py에서 가져온 설명.

쓰기: python round142_tests/measure_turns.py [씨앗] [걸음] [잴 코드 폴더]
  저장소 폴더를 그대로 살리지 않고 임시 폴더에 복사해서 돌린다(기억 파일이 임시 폴더에 생김). 인터넷 안 씀.
  MEASURE_DICT=1 → 사전 세상(받아 둔 국립국어원 기초사전 3000개, dict_cache)에서 잼(없으면 내장 글 24개).
  MEASURE_EVENTS=파일 → 모은 일(차례 하나하나)을 그 파일에도 남김(따라가 보기).
  MEASURE_GOALS=파일 → 끝난 하던 일 하나하나(낱말·시작·끝·해냄·끝난 까닭·어디서 온 일)를 그 파일에 남김.
  MEASURE_QFRAMES=파일 → 끝날 때 쓸 수 있는 물음 틀과 써 본 결과([대답 옴, 못 알아들음]), 물음꼴로 들은 횟수.
결과(한 줄 JSON): 앞 절반·뒤 절반 — 말·주고받기·한 번에 차례 수·아기가 먼저 시작한 비율·되묻기·고쳐 말하기·물음·
  같이 본 것 이름·혼잣말·부탁 해냄·하던 일 해냄, 처음 생긴 걸음(순서).
옛 코드 폴더도 잴 수 있게, 없는 기능(혼잣말·시키는 말 단계 등)은 없는 대로 센다.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else HERE.parents[0]      # 셋째 값: 잴 코드 폴더
FILES = ("baby.py", "computer_world.py", "parent.py", "long_memory.py", "language_learning.py", "memory_vault.py",
         "concepts.py", "hypotheses.py", "person_watch.py", "recall_practice.py", "learning_progress.py",
         "screen_world.py", "web_source.py", "download_guard.py", "config.py")

INNER = r'''
import json, random, sys, pathlib
import baby, computer_world as cw
try:
    import memory_vault                                   # 재는 동안 시계로 하는 기억 잠금은 끔(걸음마다 같게)
    memory_vault.SEAL_INTERVAL = 10 ** 9
except ImportError:
    pass
seed, steps, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
baby.MEMORY_FILE = str(pathlib.Path("memory.json").resolve())
import os, time
import parent
from llama_cpp import Llama
baby.PARENT_SEAT = True                                   # 부모 자리: 실제로 쓸 때와 같은 길(사용자 자리는 비어 있음 → 올라마)
MODEL = os.environ.get("MEASURE_LLM_MODEL") or "/home/claude/llm/EXAONE-3.5-2.4B-Instruct-Q4_K_M.gguf"
MODEL_NAME = pathlib.Path(MODEL).stem
LLM = Llama(model_path=MODEL, n_ctx=4096, n_threads=int(os.environ.get("MEASURE_LLM_THREADS", "2")), seed=seed, verbose=False)
CALLS = {"n": 0, "seconds": 0.0, "prompt_tokens": 0, "completion_tokens": 0}
RAW = []                                                  # LLM이 한 말 그대로(부모 코드가 다듬기 전)
def _llm_transport(method, path, body, timeout):
    if path == "/api/tags":
        return {"models": [{"name": MODEL_NAME}]}
    if path == "/api/chat":
        opts = (body or {}).get("options") or {}
        t = time.time()
        r = LLM.create_chat_completion(messages=list(body["messages"]), max_tokens=int(opts.get("num_predict", 128)),
                                       temperature=0.8, top_k=40, top_p=0.9, repeat_penalty=1.1)
        CALLS["n"] += 1
        CALLS["seconds"] += time.time() - t
        u = r.get("usage") or {}
        CALLS["prompt_tokens"] += int(u.get("prompt_tokens") or 0)
        CALLS["completion_tokens"] += int(u.get("completion_tokens") or 0)
        content = r["choices"][0]["message"]["content"]
        RAW.append(content)
        return {"message": {"role": "assistant", "content": content}}
    return {}
_oc_init = parent.OllamaClient.__init__
def _oc(self, url=None, transport=None, timeout=None):
    _oc_init(self, url=url, transport=_llm_transport, timeout=timeout)
parent.OllamaClient.__init__ = _oc
random.seed(seed)
# 아기 쪽엔 이제 운이 없어서(진행기록 136·138) 씨앗을 바꿔도 아기가 똑같이 산다(세상 주사위는 아기가 세상을 만들 때의
# 나이 0으로 늘 같았음). 판마다 다른 날을 보려고 세상 주사위(가짜 부모가 언제 무슨 말을 꺼낼지 등)의 씨앗을 이 씨앗으로 준다 —
# 가짜 부모 코드는 그대로(진행기록 140). 130~139의 잰 것은 세상 주사위는 같고 아기 쪽 주사위만 씨앗마다 달랐다.
_cw_init = cw.ComputerWorld.__init__
def _world_seeded(self, source, person=None, seed=None, files=None, _s=seed):
    _cw_init(self, source, person=person, seed=_s, files=files)
cw.ComputerWorld.__init__ = _world_seeded
import re as _re
EV = []
NOW = [None]                                              # 지금 걷고 있는 세상(사람 말에 걸음 수를 붙이려고)
VOCAB = [None]
NAMES = set()                                             # 화면에 보인 이름(아이콘·창 제목 — 띄어 쓴 것도 하나)
KNOWN = [set()]
ENDS = ("이야", "이네", "야", "요", "네", "지")            # 시뮬 사람이 붙이는 말끝(computer_world) — 낱말 찾을 때만
_TOK = _re.compile(r"[\s,!?\"'“”‘’()\[\]{}<>:;·…~\-–—/]+")


def _see(screen):
    """화면에 보인 이름을 적어 둔다(말 속에서 한 덩어리로 알아보려고)."""
    k = getattr(screen, "kind", None)
    new = set()
    if k in ("home", "folder"):
        new |= {str(t) for t in (getattr(screen, "words", None) or [])}
    t = getattr(screen, "title", None)
    if t and k in ("file", "output", "folder", "dict"):
        new.add(str(t))
    new |= {n.rsplit(".", 1)[0] for n in new if "." in n}
    if not new <= NAMES:
        NAMES.update(new)
        KNOWN[0] = (VOCAB[0] or set()) | NAMES


def _base(t):
    known = KNOWN[0]
    stem = t.rsplit(".", 1)[0] if "." in t else t
    if stem != t and stem in known:
        return stem
    if t in known:
        return t
    b = cw.strip_josa(t, known)
    if b:
        return b
    for e in ENDS:
        if t.endswith(e) and t[:-len(e)] in known:
            return t[:-len(e)]
    return None


def _items(text):
    """말을 덩어리로: 사전 낱말·보인 이름(띄어 쓴 것도 하나, 조사·끝 뗌)은 ('word', 낱말), 그 밖은 ('other', 덩어리)."""
    toks = [t.strip(".") for t in _TOK.split(str(text or "")) if t.strip(".")]
    out, i = [], 0
    while i < len(toks):
        hit = None
        for j in range(min(len(toks), i + 4), i, -1):
            b = _base(" ".join(toks[i:j]))
            if b:
                hit = (j, b)
                break
        if hit:
            out.append(("word", hit[1]))
            i = hit[0]
        else:
            out.append(("other", toks[i]))
            i += 1
    return out


def _add(e):
    if e.get("text"):
        its = _items(e.get("text"))
        ws = [b for k, b in its if k == "word"]
        e["bases"] = sorted(set(ws))
        if e.get("who") == "baby":
            e["nwords"], e["nitems"] = len(ws), len(its)
    EV.append(e)


BABY = [None]
WHY = [None]                                              # 아기가 그 말을 고른 까닭(말:읽은 것·말:들은 것 …)
_bsay = baby.Baby._say
def _say_why(self, env, text, to=None, who=None, why=None):
    WHY[0] = why
    try:
        return _bsay(self, env, text, to=to, who=who, why=why)
    finally:
        WHY[0] = None
baby.Baby._say = _say_why

_say = cw.ComputerWorld.agent_say
def agent_say(self, text, to=None):
    friend = getattr(self, "friend", None)
    if not (to == "친구" and friend is not None and friend.here > 0):       # 친구에게 한 말은 안 셈(부모 자리만)
        _add({"tick": self.tick, "who": "baby", "kind": "say", "text": str(text), "why": WHY[0]})
    return _say(self, text, to)
cw.ComputerWorld.agent_say = agent_say

_step = cw.ComputerWorld.step
def step(self, action, prev_sit=None, years=None, query=None):
    NOW[0] = self
    if VOCAB[0] is None:
        VOCAB[0] = set(getattr(self.source, "vocab", None) or ())
        KNOWN[0] = VOCAB[0] | NAMES
    _see(self.screen)
    t0 = self.tick
    r = _step(self, action, prev_sit, years, query)
    _see(self.screen)
    ans = getattr(self, "last_answer", None)
    if ans is not None and ans.get("who") != "친구":
        # 아기가 물음 칸으로 말하고 사람이 그 걸음 안에 대답함(사람의 다른 말보다 앞: 걸음 사이 값으로)
        _add({"tick": t0 + 0.1, "who": "baby", "kind": "ask", "text": str(ans.get("asked") or ""),
              "why": getattr(BABY[0], "_said_self", None)})
        if not ans.get("nobody") and ans.get("text"):
            _add({"tick": t0 + 0.2, "who": "person", "kind": "answer", "text": str(ans["text"]), "about": ans.get("word")})
    return r
cw.ComputerWorld.step = step

_seat_talk = parent.ParentSeat.maybe_talk
def seat_talk(self, screen):
    r = _seat_talk(self, screen)
    t = NOW[0].tick if NOW[0] is not None else None
    if r and r.get("text"):
        _add({"tick": t, "who": "person", "kind": r.get("type"), "text": str(r["text"]), "holder": self.holder})
    return r
parent.ParentSeat.maybe_talk = seat_talk

_answer = baby.Baby.answer_question
def answer_question(self, word, text="", understood=True, who="human", save=True):
    t = NOW[0].tick if NOW[0] is not None else None
    _add({"tick": (t or 0) + 0.2, "who": "person", "kind": "answer", "text": str(text or ""), "about": word,
          "understood": bool(understood), "by": who})
    return _answer(self, word, text, understood, who=who, save=save)
baby.Baby.answer_question = answer_question

if hasattr(baby.Baby, "_private_guide"):                  # ⑥ 혼잣말이 있는 코드만
    _pg = baby.Baby._private_guide
    def private_guide(self, w, sg):
        st = self._private_state()
        a, i = st.get("aloud", 0), st.get("inner", 0)
        r = _pg(self, w, sg)
        st = self._private_state()
        text = (getattr(self, "_private_last", None) or {}).get("text")
        if st.get("aloud", 0) > a:
            _add({"tick": w.tick, "who": "baby", "kind": "private_aloud", "text": text})
        elif st.get("inner", 0) > i:
            _add({"tick": w.tick, "who": "baby", "kind": "private_inner", "text": text})
        return r
    baby.Baby._private_guide = private_guide

import time as _time
b = baby.Baby()
BABY[0] = b
_t0 = _time.time()
b.live(steps)
w = b._active_world()
person = w.person
seat = w.person
oll = getattr(seat, "ollama", None)
json.dump({"seed": seed, "steps": steps, "world_ticks": w.tick, "seconds": round(_time.time() - _t0),
           "llm": dict(CALLS, model=MODEL_NAME, ok=getattr(oll, "ok", None), error=getattr(oll, "error", None)),
           "llm_raw": RAW[-300:], "parent_log": list(getattr(oll, "log", None) or []),
           "events": EV, "ask_level": getattr(person, "ask_level", None),
           "level_log": list(getattr(person, "level_log", None) or []),
           "goals": [[g.get("done"), bool(g.get("found")), g.get("from")] for g in (b.goal_history or [])],
           "goal_rows": [{k: g.get(k) for k in ("word", "since", "done", "steps", "found", "how", "from")}
                         for g in (b.goal_history or [])],
           "qframes": (lambda f_: {fr: {"ask": list(f_.ask_values.get(fr, [1.0, 1.0])),
                                        "heard_q": (getattr(f_, "asked_heard", {}) or {}).get(fr)}
                                   for fr in list(f_.question_frames())})(b._language()[1])},   # (낱말만 올려 묻기는 135에서 뺌)
          open(out, "w", encoding="utf-8"), ensure_ascii=False)
print("ok")
'''


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    sys.path.insert(0, str(HERE))
    import talk_measure as tm
    with tempfile.TemporaryDirectory(prefix="baby-measure-turns-") as td:
        d = pathlib.Path(td)
        for name in FILES:
            if (ROOT / name).exists():
                shutil.copy(ROOT / name, d / name)
        if os.environ.get("MEASURE_DICT"):
            # 사전 세상: 사전 읽는 코드와 받아 둔 사전(dict_cache)을 같이 둠(복사하면 dict_cache도 링크로 — 사용자 규칙)
            if not (ROOT / "dict_cache").is_dir():
                raise SystemExit("MEASURE_DICT: 받아 둔 사전(dict_cache)이 없음")
            shutil.copy(ROOT / "dict_loader.py", d / "dict_loader.py")
            os.symlink(ROOT / "dict_cache", d / "dict_cache")
        (d / "inner.py").write_text(INNER, encoding="utf-8")
        env = dict(os.environ, PYTHONHASHSEED="0")          # 글자 묶음 순서도 매번 같게(다시 재면 같은 값)
        r = subprocess.run([sys.executable, "-B", "inner.py", str(seed), str(steps), "events.json"], cwd=d, text=True,
                           encoding="utf-8", errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=int(os.environ.get("MEASURE_TIMEOUT", "21600")), env=env)
        if r.returncode != 0 or not (d / "events.json").exists():
            print(r.stdout[-3000:])
            return 1
        got = json.loads((d / "events.json").read_text(encoding="utf-8"))
    if os.environ.get("MEASURE_LLM_OUT"):                    # LLM 셈·부모가 한 말 그대로·부모 쪽 기록
        pathlib.Path(os.environ["MEASURE_LLM_OUT"]).write_text(json.dumps(
            {k: got.get(k) for k in ("llm", "llm_raw", "parent_log")}, ensure_ascii=False), encoding="utf-8")
    if os.environ.get("MEASURE_EVENTS"):
        pathlib.Path(os.environ["MEASURE_EVENTS"]).write_text(json.dumps(got["events"], ensure_ascii=False), encoding="utf-8")
    if os.environ.get("MEASURE_QFRAMES"):                    # 끝날 때 물음 틀(쓸 수 있는 것)과 써 본 결과
        pathlib.Path(os.environ["MEASURE_QFRAMES"]).write_text(json.dumps(got.get("qframes") or {}, ensure_ascii=False),
                                                               encoding="utf-8")
    if os.environ.get("MEASURE_GOALS"):                      # 끝난 하던 일 하나하나(어디서 왔나·어떻게 끝났나 — 따라가 보기)
        pathlib.Path(os.environ["MEASURE_GOALS"]).write_text(json.dumps(got.get("goal_rows") or [], ensure_ascii=False),
                                                             encoding="utf-8")
    levels = {}
    for row in got.get("level_log") or []:                 # 시키는 말 단계마다 [해냄, 끝남](④)
        lv = levels.setdefault(str(row[0]), [0, 0])
        lv[0] += bool(row[1])
        lv[1] += 1
    mid = got["world_ticks"] / 2
    goals = {"앞 절반": [0, 0], "뒤 절반": [0, 0]}         # 끝난 하던 일(목표) [해냄, 끝남] — 말 바꾼 게 일을 덜 하게 했나 보려고
    for done, found, _src in got.get("goals") or []:
        row = goals["앞 절반" if (done or 0) < mid else "뒤 절반"]
        row[0] += bool(found)
        row[1] += 1
    out = {"seed": got["seed"], "steps": got["steps"], "world_ticks": got["world_ticks"], "seconds": got["seconds"],
           "llm": got.get("llm"),
           **tm.report(got["events"], got["world_ticks"]),
           "시키는 말 단계마다 [해냄, 끝남]": levels, "끝날 때 시키는 말 단계": got.get("ask_level"),
           "하던 일 [해냄, 끝남]": goals}
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
