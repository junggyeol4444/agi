# -*- coding: utf-8 -*-
"""주고받기 셈(다시 짜기 ⑧ — 재설계안 3-4 '자람을 재는 것'). 아기와 부모 자리(시뮬 사람)가 주고받은 차례를 센다.
재는 사람이 쓰는 셈일 뿐, 아기는 이걸 모르고 배움에도 안 쓰인다. measure_turns.py가 시뮬에서 모은 일(events)을 받아 센다.

일(events) 하나: {"tick": 세상 걸음, "who": "baby"|"person", "kind": 종류, "text": 한 말, ...}
  아기 차례: say(사람에게 한 말) · ask(물음 칸으로 한 말 — 묻는 말인지는 글로 봄)
  아기 차례 아님: private_aloud(소리 내는 혼잣말) · private_inner(속으로 한 말) — ⑥, 누구한테 하는 말이 아님
  사람 차례: 아기에게 한 말 모두(utter·label·teach·tone·answer·thanks·knew·away·back …, 글이 있는 것)
    "about": 무엇에 대한 말인가(있으면) · label이면 "word": 이름 붙인 것(아기가 보거나 새로 열거나 고른 것)
  차례 아님: request(부탁 시작 — intent, level) · request_end(부탁 끝 — intent, level, good)
  "nwords": 그 말 속 사전 낱말 수 · "bases": 그 말 속 사전 낱말(조사·끝을 뗀 것) — 재는 쪽이 사전으로 붙임.
    없으면 띄어 쓴 덩어리로 셈(덩어리 수, 덩어리가 그 말이거나 그 말+조사·끝).

주고받기(bout): 말 사이가 GAP걸음 안이면 이어진 것. 연구에선 엄마 말과 3초 안(Gratier 외 2015), 보호자가 2초 안
  (Zhang 외 2024)에 받은 것을 이어진 것으로 봤다. 시뮬에선 2걸음 — ③에서 아기가 '받아 줌'으로 치는 걸음 수
  (Baby.UPTAKE_STEPS)와 같게. 아기와 사람이 둘 다 든 묶음만 주고받기로 센다.
차례(turn): 한쪽이 말을 넘기기 전까지 한 말 — 잇달아 한 말은 한 차례로 셈(사람이 같은 귀띔을 몇 번 되풀이해도 차례가
  늘지 않게). 그래서 주고받기 한 번의 차례 수 = 말이 이쪽저쪽으로 넘어간 수 + 1.
나이·낱말 수 문턱은 두지 않는다(재설계안 1-5). 처음 생긴 걸음만 보고 순서를 본다(firsts).
"""
import re

GAP = 2
WH = ("누가", "누구", "뭐", "무엇", "어디", "왜")              # 재설계안 3-4 '묻기(누가·뭐·어디·왜)'
REPAIRS = ("응?", "뭐?", "어?")                                # 사람이 되묻는 말: 이것과 같거나 '뭐라고'로 시작
BABY_TURNS = ("say", "ask")
NOT_TURNS = ("private_aloud", "private_inner", "request", "request_end")
_SPLIT = re.compile(r"[\s\.,!?\"'“”‘’()\[\]{}<>:;·…~\-–—/]+")
_TAILS = ("으로", "이야", "이네", "을", "를", "이", "가", "은", "는", "도", "에", "로", "의", "와", "과", "만",
          "야", "요", "네", "지")                               # bases가 없을 때만: 덩어리 = 낱말 + 이것


def words_of(text):
    return [t for t in _SPLIT.split(str(text or "")) if t]


def is_turn(e):
    if e.get("tick") is None:
        return False
    if e.get("who") == "baby":
        return e.get("kind") in BABY_TURNS
    return e.get("who") == "person" and e.get("kind") not in NOT_TURNS and bool(str(e.get("text") or "").strip())


def is_question(text):
    t = str(text or "").strip()
    return t.endswith("?") or is_wh(t)


def is_wh(text):
    return any(w.startswith(WH) for w in words_of(text))


def is_repair(text):
    t = str(text or "").strip()
    return t in REPAIRS or t.startswith("뭐라고")


def nwords(e):
    n = e.get("nwords")
    return len(words_of(e.get("text"))) if n is None else n


def _in(e, start, end):
    t = e.get("tick")
    return t is not None and (start is None or t >= start) and (end is None or t < end)


def turns_of(events, start=None, end=None):
    """차례만, 걸음 차례로(같은 걸음 안에선 일어난 차례 그대로)."""
    return sorted((e for e in events if is_turn(e) and _in(e, start, end)), key=lambda e: e["tick"])


def merged(bout):
    """같은 쪽이 잇달아 한 말을 한 차례로 묶는다: [[말, 말], [말], ...]."""
    out = []
    for e in bout:
        if out and out[-1][-1]["who"] == e["who"]:
            out[-1].append(e)
        else:
            out.append([e])
    return out


def baby_turns(bout):
    return sum(1 for t in merged(bout) if t[0]["who"] == "baby")


def bouts_of(turns, gap=GAP):
    """차례를 이어진 것끼리 묶는다(사이가 gap걸음 안이면 같은 묶음). 아기·사람이 둘 다 든 묶음만 돌려준다."""
    groups, cur = [], []
    for e in turns:
        if cur and e["tick"] - cur[-1]["tick"] > gap:
            groups.append(cur)
            cur = []
        cur.append(e)
    if cur:
        groups.append(cur)
    return [g for g in groups if {e["who"] for e in g} == {"baby", "person"}]


def _uses(e, word):
    """그 말(일 e)에 그 낱말을 썼나."""
    if not word:
        return False
    if e.get("bases") is not None:
        return word in e["bases"]
    return any(t == word or (t.startswith(word) and t[len(word):] in _TAILS) for t in words_of(e.get("text")))


def name_learning(events, start=None, end=None):
    """같이 본 것의 이름(Tomasello·Farrar): [start,end)에 사람이 이름 붙여 준 것들, 그중 아기가 그 전엔 안 쓰다가
    들은 뒤 처음 써 본 것(그 걸음)."""
    babies = sorted((e for e in events if e.get("who") == "baby" and e.get("kind") in BABY_TURNS
                     and e.get("tick") is not None), key=lambda e: e["tick"])
    first_label = {}
    for e in sorted((e for e in events if e.get("who") == "person" and e.get("kind") == "label"
                     and e.get("word") and _in(e, start, end)), key=lambda e: e["tick"]):
        first_label.setdefault(e["word"], e["tick"])
    used = {}
    for w, t in first_label.items():
        before = any(b["tick"] <= t and _uses(b, w) for b in babies)
        if before:
            continue
        hit = next((b["tick"] for b in babies if b["tick"] > t and _in(b, start, end) and _uses(b, w)), None)
        if hit is not None:
            used[w] = hit
    return first_label, used


def measures(events, start=None, end=None):
    """[start, end) 걸음 사이에 잰 것."""
    turns = turns_of(events, start, end)
    bouts = bouts_of(turns)
    lens = [len(merged(b)) for b in bouts]                # 주고받기마다 차례 수(잇달아 한 말은 한 차례)
    baby = [e for e in turns if e["who"] == "baby"]
    person = [e for e in turns if e["who"] == "person"]
    # 되묻기·고쳐 말하기(Shatz·O'Reilly, Dingemanse) — 차례 순서(i)로 앞뒤를 본다
    again = fixed = asked_back = 0
    repairs = 0
    for i, r in enumerate(turns):
        if r["who"] != "person" or not is_repair(r.get("text")):
            continue
        repairs += 1
        nxt = next((b for b in turns[i + 1:] if b["who"] == "baby" and b["tick"] - r["tick"] <= GAP), None)
        if nxt is None:
            continue
        again += 1                                      # 되물으니 다시 말함
        prev = next((b for b in reversed(turns[:i]) if b["who"] == "baby"), None)
        if prev is None or str(prev.get("text") or "").strip() != str(nxt.get("text") or "").strip():
            fixed += 1                                  # 앞과 다르게 고쳐 말함
    for i, b in enumerate(turns):
        if b["who"] != "baby" or not is_question(b.get("text")):
            continue
        prev = next((p for p in reversed(turns[:i]) if p["who"] == "person"), None)
        if prev is None or b["tick"] - prev["tick"] > GAP:
            continue
        if is_repair(b.get("text")) or _uses(b, prev.get("word") or prev.get("about")):
            asked_back += 1                             # 사람 말을 받아 그것에 대해 되물음('사과?')
    questions = [e for e in baby if is_question(e.get("text"))]
    labels, used = name_learning(events, start, end)
    inside = [e for e in events if _in(e, start, end)]
    reqs = [e for e in inside if e.get("who") == "person" and e.get("kind") == "request_end"]
    mode = max(sorted(set(lens)), key=lens.count) if lens else 0
    return {
        "말": len(turns), "아기 말": len(baby), "사람 말": len(person),
        "주고받기": len(bouts),
        "한 번에 차례 수": round(sum(lens) / len(lens), 2) if lens else 0.0,
        "가장 흔한 길이": mode,
        "가장 긴 주고받기": max(lens) if lens else 0,
        "아기가 두 차례 이상인 주고받기": sum(1 for b in bouts if baby_turns(b) >= 2),
        "아기가 먼저 시작": sum(1 for b in bouts if b[0]["who"] == "baby"),
        "아기가 먼저 시작한 비율": round(sum(1 for b in bouts if b[0]["who"] == "baby") / len(bouts), 3) if bouts else 0.0,
        "사람이 되물음": repairs, "되물은 뒤 다시 말함": again, "그중 고쳐 말함": fixed,
        "아기가 되물음": asked_back,
        "아기 물음": len(questions), "누가·뭐·어디·왜 물음": sum(1 for e in questions if is_wh(e.get("text"))),
        "같이 본 것 이름 들음": len(labels), "이름 들은 뒤 처음 써 봄": len(used),
        "혼잣말(소리)": sum(1 for e in inside if e.get("who") == "baby" and e.get("kind") == "private_aloud"),
        "혼잣말(속으로)": sum(1 for e in inside if e.get("who") == "baby" and e.get("kind") == "private_inner"),
        "부탁 끝남": len(reqs), "부탁 해냄": sum(1 for e in reqs if e.get("good")),
    }


def firsts(events):
    """처음 생긴 걸음(재설계안 3-4의 순서: 소리 주고받기 → 같이 보기·가리키기 → 첫 낱말 → 두 낱말 → 묻기(누가·뭐·어디·왜)·
    두 번 이상 주고받기). 안 생겼으면 None."""
    turns = turns_of(events)
    bouts = bouts_of(turns)
    baby = [e for e in turns if e["who"] == "baby"]
    _, used = name_learning(events)
    pointed = [e["tick"] for e in events if e.get("kind") == "request_end" and e.get("level") == 1 and e.get("good")
               and e.get("tick") is not None]

    def first(xs):
        xs = [x for x in xs if x is not None]
        return int(min(xs)) if xs else None              # 몇 걸음째(걸음 안의 차례 값은 버림)

    return {
        "주고받기": first(b[-1]["tick"] for b in bouts),
        "가리킨 것 해냄": first(pointed),
        "같이 본 것 이름 써 봄": first(used.values()),
        "첫 낱말": first(e["tick"] for e in baby if nwords(e) >= 1),
        "두 낱말": first(e["tick"] for e in baby if nwords(e) >= 2),
        "묻기": first(e["tick"] for e in baby if is_question(e.get("text"))),
        "누가·뭐·어디·왜 묻기": first(e["tick"] for e in baby if is_wh(e.get("text"))),
        "두 번 이상 주고받기": first(b[-1]["tick"] for b in bouts if baby_turns(b) >= 2),
    }


def report(events, steps):
    """앞 절반·뒤 절반(같은 아기가 겪을수록 나아지나 — 12-08 사용자가 정한 재는 법과 같게) + 처음 생긴 걸음."""
    mid = steps / 2
    return {"앞 절반": measures(events, 0, mid), "뒤 절반": measures(events, mid, None), "처음 생긴 걸음": firsts(events)}
