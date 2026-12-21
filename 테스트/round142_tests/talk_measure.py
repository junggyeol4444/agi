# -*- coding: utf-8 -*-
"""주고받기 셈(다시 짜기 ⑧ — 재설계안 3-4 '자람을 재는 것'). 아기와 부모 자리(시뮬 사람)가 주고받은 차례를 센다.
재는 사람이 쓰는 셈일 뿐, 아기는 이걸 모르고 배움에도 안 쓰인다. measure_turns.py가 시뮬에서 모은 일(events)을 받아 센다.

일(events) 하나: {"tick": 세상 걸음, "who": "baby"|"person", "kind": 종류, "text": 한 말, ...}
  아기 차례: say(사람에게 한 말) · ask(물음 칸으로 한 말 — 묻는 말인지는 글로 봄)
  아기 차례 아님: private_aloud(소리 내는 혼잣말) · private_inner(속으로 한 말) — ⑥, 누구한테 하는 말이 아님
  사람 차례: 아기에게 한 말 모두(utter·label·teach·tone·answer·thanks·knew·away·back …, 글이 있는 것)
    "about": 무엇에 대한 말인가(있으면) · label이면 "word": 이름 붙인 것(아기가 보거나 새로 열거나 고른 것)
  차례 아님: request(부탁 시작 — intent, level) · request_end(부탁 끝 — intent, level, good)
  "nwords": 그 말 속 낱말 수(사전 낱말과 화면에 보인 이름 — 띄어 쓴 것도 한 덩어리, 조사·끝을 뗀 것) ·
  "bases": 그 낱말들 · "nitems": 그 말이 몇 덩어리인가(낱말 + 그 밖의 말 '줘'·'찾아봐' …) — 재는 쪽이 붙임.
    없으면 띄어 쓴 덩어리로 셈(덩어리 수, 덩어리가 그 말이거나 그 말+조사·끝).

주고받기(bout): 말 사이가 GAP걸음 안이면 이어진 것. 연구에선 엄마 말과 3초 안(Gratier 외 2015), 보호자가 2초 안
  (Zhang 외 2024)에 받은 것을 이어진 것으로 봤다. 시뮬에선 2걸음 — ③에서 아기가 '받아 줌'으로 치는 걸음 수
  (Baby.UPTAKE_STEPS)와 같게. 아기와 사람이 둘 다 든 묶음만 주고받기로 센다.
차례(turn): 한쪽이 말을 넘기기 전까지 한 말 — 잇달아 한 말은 한 차례로 셈(사람이 같은 귀띔을 몇 번 되풀이해도 차례가
  늘지 않게). 그래서 주고받기 한 번의 차례 수 = 말이 이쪽저쪽으로 넘어간 수 + 1.
나이·낱말 수 문턱은 두지 않는다(재설계안 1-5). 처음 생긴 걸음만 보고 순서를 본다(firsts).
처음 생긴 걸음은 재설계안 1-5에 적은 이정표 뜻대로 센다(2026-12-15 — 처음 셈은 이정표가 아닌 것도 셌다):
  · 두 낱말: 두 덩어리 이상을 이어 말함('사과 줘'), 그중 하나는 낱말. 전에 들은 사람 말을 그대로 따라 한 것과 읽은 글을
    소리 내 말한 것("why": 말:읽은 것)은 아님(스스로 이어 붙인 말만). 띄어 쓴 이름 하나('제목 없음', '가사 행위')는
    한 덩어리. (24개월 '두 낱말 짧은 말')
    따라 한 말도 아님(2026-12-17, 진행기록 128 — 아래 is_imitation): 사람 말을 줄여 되풀이한 것(사이에 다른 말 다섯
    개까지 — Bloom·Hood·Lightbown 1974의 따라 하기 기준)과 되묻는 말을 붙여 일부를 되풀이한 것('뭐라고 켜 봐 시계는
    프로그램이야' — 일부 되풀이 + 물음말은 되묻는 꼴, Schegloff 외 1977. Stine·Bohannon 1983은 '뭐?' 대답을 따라 하기와
    함께 스스로 말하기 전 단계로 봄).
  · 누가·뭐·어디·왜 묻기: 무엇을 묻는 말('사전이 뭐야?') — 그런 낱말 + 다른 덩어리, 묻는 끝('?'이나 '뭐야'처럼 그
    낱말로 끝남). 되묻는 '뭐?'·'뭐라고'와 '뭐 검색해 봐'(묻는 말 아님), 들은 말을 그대로 따라 한 것은 안 셈. (3살 CDC)
  · 두 번 이상 주고받기: 이쪽저쪽 두 번 넘게 이어진 대화(차례 4개 이상) 안에서 아기가 낱말 든 말을 두 번 이상 했고, 그중
    하나는 사람이 바로 앞에 한 말의 이야기에 새 말을 보탬(같은 말을 또 하거나 '응?'만 오간 건 아님). 아기가 보탠 말 중
    하나는 묻는 말이 아님 — 물음만 잇달아 한 것은 3살 전에 나오는 '여러 번 묻기'(Ronfard 외 2018 리뷰가 인용한
    Chouinard 2007: 1·2살 아이 물음에서 첫 해엔 거의 한 번씩, 둘째 해로 가며 여러 물음이 잇달아 나옴)라서 3살 대화와
    따로 봄. (3살 CDC '적어도 두 번 주고받는 대화')
    아기가 보탠 말에서 따라 한 말(아래 두 낱말과 같은 Bloom 기준 — 사람 말을 줄여 되풀이한 '면허?' ← '면허 검색해 봐' 등)도
    뺌(2026-12-21, 진행기록 129): 새 말을 보태야 하므로 — Bloom·Rocissano·Hood 1976은 같은 이야기에 새 정보를 보탠 아이 말과
    새 정보 없이 되풀이한 말(따라 함)을 나눠 봄.
"""
import re

GAP = 2
WH = ("누가", "누구", "뭐", "무엇", "어디", "왜")              # 재설계안 3-4 '묻기(누가·뭐·어디·왜)'
REPAIRS = ("응?", "뭐?", "어?")                                # 사람이 되묻는 말: 이것과 같거나 '뭐라고'로 시작
BABY_TURNS = ("say", "ask")
NOT_TURNS = ("private_aloud", "private_inner", "request", "request_end")
_SPLIT = re.compile(r"[\s,!?\"'“”‘’()\[\]{}<>:;·…~\-–—/]+")     # '.'은 이름 안('사전.exe')이면 안 나눔
_TAILS = ("으로", "이야", "이네", "을", "를", "이", "가", "은", "는", "도", "에", "로", "의", "와", "과", "만",
          "야", "요", "네", "지")                               # bases가 없을 때만: 덩어리 = 낱말 + 이것


def words_of(text):
    return [t.strip(".") for t in _SPLIT.split(str(text or "")) if t.strip(".")]


def is_turn(e):
    if e.get("tick") is None:
        return False
    if e.get("who") == "baby":
        return e.get("kind") in BABY_TURNS
    return e.get("who") == "person" and e.get("kind") not in NOT_TURNS and bool(str(e.get("text") or "").strip())


def is_question(text):
    """묻는 말: '?'로 끝나거나 누가·뭐·어디·왜로 끝남('사과 뭐야'). '뭐 검색해 봐'처럼 그 낱말이 들어만 간 건 아님."""
    t = str(text or "").strip()
    toks = words_of(t)
    return t.endswith("?") or bool(toks and toks[-1].startswith(WH))


READ_ALOUD = "말:읽은 것"                                       # 아기가 읽은 글을 소리 내 말함(그 말을 고른 까닭)
# 무엇을 가리키는 말이 아닌 낱말(묻는 말·대답 말·가리키는 말·나·너): 이어 말하기·대화에서 '내용 낱말'로 안 셈
FUNCTION_WORDS = frozenset(("뭐", "뭐라고", "무엇", "누구", "누가", "어디", "언제", "왜", "어떻게", "응", "몰라", "그래",
                            "아니", "네", "예", "이거", "이건", "저거", "그거", "여기", "거기", "저기", "내", "나", "너",
                            "이", "그", "저"))


# 따라 한 말(위 '두 낱말'). Bloom·Hood·Lightbown 1974: 다른 사람이 앞서 한 말의 전부나 일부를 되풀이하고, 줄이는 것(빼먹기)
# 말고는 더하거나 바꾸지 않았고, 그 말 뒤로 다른 말(아이·다른 사람)이 다섯 개 넘게 끼지 않은 것 — 그 밖은 스스로 한 말.
# 되묻는 말('뭐라고', 물음꼴 '뭐?'·'응?'·'어?')을 앞이나 끝에 붙여 일부를 되풀이한 것도 따라 한 말로 봄(위 까닭 — 판단).
IMITATION_GAP = 5
REPAIR_WORD = "뭐라고"
REPAIR_SHORT = ("뭐", "응", "어")                          # 묻는 끝('?')일 때만 되묻는 말


def _reduced(a, b):
    """덩어리 a가 b를 줄인 것: 같거나, b = a + 조사·끝(빼먹은 것)."""
    return a == b or (b.startswith(a) and b[len(a):] in _TAILS)


def is_imitation(e, models=()):
    """따라 한 말(위): 그 말의 덩어리들이 models(그 사이에 다른 말이 다섯 개까지 낀 사람 말들) 하나를 차례 그대로 줄여
    되풀이한 것 — 앞이나 끝에 되묻는 말이 붙어도."""
    text = str(e.get("text") or "").strip()
    toks = words_of(text)
    asking = text.endswith("?")
    rep = [i for i, w in enumerate(toks) if w == REPAIR_WORD or (asking and w in REPAIR_SHORT)]
    if any(0 < i < len(toks) - 1 for i in rep):
        return False                                          # 되묻는 말이 가운데 끼었으면 새로 이은 말
    core = [w for i, w in enumerate(toks) if i not in rep]
    if not core:
        return False
    for m in models:
        rest = iter(words_of(m))
        if all(any(_reduced(c, w) for w in rest) for c in core):
            return True
    return False


def content_words(e):
    """그 말 속 내용 낱말(무엇을 가리키는 낱말) — FUNCTION_WORDS는 뺌."""
    ws = e.get("bases") if e.get("bases") is not None else words_of(e.get("text"))
    return [w for w in ws if w not in FUNCTION_WORDS]


def is_wh(text):
    return any(w.startswith(WH) and not w.startswith("뭐라고") for w in words_of(text))


def is_repair(text):
    t = str(text or "").strip()
    return t in REPAIRS or t.startswith("뭐라고")


def nwords(e):
    n = e.get("nwords")
    return len(words_of(e.get("text"))) if n is None else n


def nitems(e):
    n = e.get("nitems")
    return len(words_of(e.get("text"))) if n is None else n


def _norm(text):
    """같은 말인지 볼 때 쓰는 꼴: 덩어리를 띄어 잇고, 이름 속 '.'도 띄움 — 아기가 '시계.exe 켜 봐'를 '시계 exe 켜 봐'로
    말해도 같은 말(진행기록 128: 씨앗 21에서 사람 귀띔을 22걸음 뒤에 그대로 되풀이한 말이 '.' 때문에 다른 말로 셈)."""
    return " ".join(p for w in words_of(text) for p in w.split(".") if p)


def _heard_set(heard):
    return heard if isinstance(heard, (set, frozenset)) else {_norm(h) for h in heard}


def is_wh_question(e, heard=()):
    """무엇을 묻는 누가·뭐·어디·왜 물음(위 설명) — 되묻는 말·맨 '뭐?'·묻는 끝이 없는 말·들은 말 그대로는 아님.
    heard — 그 전에 들은 사람 말들."""
    text = str(e.get("text") or "").strip()
    toks = words_of(text)
    if not toks or is_repair(text) or not is_wh(text) or nitems(e) < 2 or _norm(text) in _heard_set(heard):
        return False
    return text.endswith("?") or (toks[-1].startswith(WH) and not toks[-1].startswith("뭐라고"))


def is_combination(e, heard=(), models=()):
    """두 낱말 이어 말하기(위 설명): heard — 그 전에 들은 사람 말들(그대로 따라 한 건 아님). 읽은 글 말하기도 아님.
    덩어리 중 하나는 내용 낱말('그래 뭐라고'처럼 묻는 말·대답 말만 이은 건 아님). models — 바로 앞(사이 다섯 말까지)
    사람 말들: 그걸 줄여 되풀이한 것(되묻는 말을 붙여도)은 따라 한 말이라 아님(is_imitation)."""
    if nitems(e) < 2 or not content_words(e) or e.get("why") == READ_ALOUD:
        return False
    if is_imitation(e, models):
        return False
    return _norm(e.get("text")) not in _heard_set(heard)


def is_conversation(bout, heard=(), imitated=frozenset()):
    """두 번 이상 주고받는 대화(위 설명). heard — 이 주고받기 전에 들은 사람 말들: 아기가 보탠 말이 사람 말을 그대로
    따라 한 것('시계 켜 봐' ← '시계 켜 봐')이나 앞서 제가 한 말을 또 한 것이면 보탠 게 아님. imitated — 따라 한 말로 본
    아기 말들의 id(imitated_ids): 그것도 보탠 게 아님. 아기가 보탠 차례가 둘 이상이고, 그중 하나는 사람이 바로 앞에 한
    말의 이야기를 잇고, 하나는 묻는 말이 아니어야."""
    groups = merged(bout)
    if len(groups) < 4:
        return False
    seen = set(_heard_set(heard))
    said = []
    own = 0                    # 아기가 보탠 말: 내용 낱말이 있고, 이 주고받기에서 처음 한 말이고, 사람 말을 따라 한 게 아님
    on_topic = False           # 그중 하나는 사람이 바로 앞에 한 말의 이야기를 이음
    told = False               # 그중 하나는 묻는 말이 아님(물음만 이어진 건 '여러 번 묻기')
    for i, g in enumerate(groups):
        if g[0]["who"] != "baby":
            seen |= {_norm(p.get("text")) for p in g}
            continue
        topic = set()
        if i > 0:
            for p in groups[i - 1]:
                topic |= set(p.get("bases") or words_of(p.get("text")))
                topic |= {x for x in (p.get("about"), p.get("word")) if x}
            topic -= FUNCTION_WORDS
        added = False
        for e in g:
            me = _norm(e.get("text"))
            if me not in said and me not in seen and id(e) not in imitated and content_words(e):
                added = True
                on_topic = on_topic or any(_uses(e, w) for w in topic)
                told = told or not is_question(e.get("text"))
            said.append(me)
        own += added
    return own >= 2 and on_topic and told


def imitated_ids(turns):
    """따라 한 말(is_imitation — 사이 다섯 말까지의 사람 말을 줄여 되풀이)로 본 아기 말들의 id."""
    out, last = set(), []
    for e in turns:
        if e["who"] == "baby" and is_imitation(e, [p.get("text") for p in last if p["who"] == "person"]):
            out.add(id(e))
        last = (last + [e])[-(IMITATION_GAP + 1):]
    return out


def _conversations(events, turns, start=None, end=None):
    """[start,end)의 주고받기 중 대화인 것(그 전에 들은 사람 말을 같이 봄, 따라 한 말은 보탠 말이 아님)."""
    all_turns = turns_of(events)
    persons = [e for e in all_turns if e["who"] == "person"]
    imitated = imitated_ids(all_turns)
    out = []
    for b in bouts_of(turns):
        t0 = b[0]["tick"]
        heard = {_norm(p.get("text")) for p in persons if p["tick"] < t0}
        if is_conversation(b, heard, imitated):
            out.append(b)
    return out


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
        "아기 물음": len(questions), "누가·뭐·어디·왜 물음": sum(1 for e in questions if is_wh_question(e)),
        "대화(두 번 이상 주고받기)": len(_conversations(events, turns)),
        "같이 본 것 이름 들음": len(labels), "이름 들은 뒤 처음 써 봄": len(used),
        "혼잣말(소리)": sum(1 for e in inside if e.get("who") == "baby" and e.get("kind") == "private_aloud"),
        "혼잣말(속으로)": sum(1 for e in inside if e.get("who") == "baby" and e.get("kind") == "private_inner"),
        "부탁 끝남": len(reqs), "부탁 해냄": sum(1 for e in reqs if e.get("good")),
    }


# 사람 순서(재설계안 3-4): 단계마다 묶음 — 마지막 단계의 '묻기(누가·뭐·어디·왜)·두 번 이상 주고받기'는 같은 단계(3살).
# 한두 낱말 물음('사과?')은 재설계안 1-5대로 두 낱말과 같은 단계(24개월 '두 낱말 짧은 말, 한두 낱말 물음').
STAGES = (("주고받기",), ("가리킨 것 해냄",), ("첫 낱말",), ("두 낱말", "묻기"), ("누가·뭐·어디·왜 묻기", "두 번 이상 주고받기"))
ORDER = tuple(k for st in STAGES for k in st)


def _first(xs):
    xs = [x for x in xs if x is not None]
    return int(min(xs)) if xs else None                  # 몇 걸음째(걸음 안의 차례 값은 버림)


def firsts(events):
    """처음 생긴 걸음(재설계안 3-4의 순서: 소리 주고받기 → 같이 보기·가리키기 → 첫 낱말 → 두 낱말 → 묻기(누가·뭐·어디·왜)·
    두 번 이상 주고받기 — 이정표 뜻대로, 위 설명). 안 생겼으면 None. '묻기'(한두 낱말 물음 포함)는 두 낱말과 같은 단계,
    '같이 본 것 이름 써 봄'은 순서 목록 밖에서 덧붙여 봄."""
    turns = turns_of(events)
    bouts = bouts_of(turns)
    baby = [e for e in turns if e["who"] == "baby"]
    _, used = name_learning(events)
    pointed = [e["tick"] for e in events if e.get("kind") == "request_end" and e.get("level") == 1 and e.get("good")
               and e.get("tick") is not None]
    combos, whs, heard = [], [], set()
    last = []                                             # 바로 앞 말들(두 쪽 다) — 따라 한 말 보기(사이 다섯 말까지)
    for e in turns:                                       # 그 전에 들은 사람 말(그대로 따라 한 건 스스로 이은 말이 아님)
        if e["who"] == "person":
            heard.add(_norm(e.get("text")))
        else:
            models = [p.get("text") for p in last if p["who"] == "person"]
            if is_combination(e, heard, models):
                combos.append(e["tick"])
            if is_wh_question(e, heard):
                whs.append(e["tick"])
        last = (last + [e])[-(IMITATION_GAP + 1):]
    def exchanged(b):                                    # 그 주고받기에서 처음으로 다른 쪽이 받은 걸음
        return next((e["tick"] for e in b if e["who"] != b[0]["who"]), None)

    return {
        "주고받기": _first(exchanged(b) for b in bouts),
        "가리킨 것 해냄": _first(pointed),
        "첫 낱말": _first(e["tick"] for e in baby if nwords(e) >= 1),
        "두 낱말": _first(combos),
        "누가·뭐·어디·왜 묻기": _first(whs),
        "두 번 이상 주고받기": _first(b[-1]["tick"] for b in _conversations(events, turns)),
        "묻기": _first(e["tick"] for e in baby if is_question(e.get("text"))),
        "같이 본 것 이름 써 봄": _first(used.values()),
    }


def firsts_old(events):
    """⑧ 처음 셈(2026-12-14) — 견주어 보려고 남김: 두 낱말 = 사전 낱말 2개, 누가·뭐·어디·왜 = 그 낱말이 들어감,
    두 번 이상 주고받기 = 아기가 두 차례 이상인 주고받기."""
    turns = turns_of(events)
    bouts = bouts_of(turns)
    baby = [e for e in turns if e["who"] == "baby"]
    return {"두 낱말": _first(e["tick"] for e in baby if nwords(e) >= 2),
            "누가·뭐·어디·왜 묻기": _first(e["tick"] for e in baby if is_wh(e.get("text"))),
            "두 번 이상 주고받기": _first(b[-1]["tick"] for b in bouts if baby_turns(b) >= 2)}


def order_check(f):
    """사람 순서(STAGES)와 견줌: 앞 단계의 것보다 먼저 생긴 것들 [(뒤에 와야 할 것, 먼저 와야 할 것)].
    같은 걸음·같은 단계 안의 앞뒤는 어긋남 아님. 앞 단계의 것이 아직 안 생겼는데 생긴 것도 어긋남."""
    out = []
    for i, stage in enumerate(STAGES):
        for later in stage:
            for prev in STAGES[:i]:
                for earlier in prev:
                    a, b = f.get(earlier), f.get(later)
                    if b is not None and (a is None or b < a):
                        out.append((later, earlier))
    return out


def report(events, steps):
    """앞 절반·뒤 절반(같은 아기가 겪을수록 나아지나 — 12-08 사용자가 정한 재는 법과 같게) + 처음 생긴 걸음."""
    mid = steps / 2
    f = firsts(events)
    return {"앞 절반": measures(events, 0, mid), "뒤 절반": measures(events, mid, None), "처음 생긴 걸음": f,
            "사람 순서와 어긋남": [f"{a}: {b}보다 먼저" for a, b in order_check(f)],
            "처음 생긴 걸음(⑧ 처음 셈)": firsts_old(events)}
