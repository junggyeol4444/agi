"""예시를 보고 방법 배우기 — 처음부터 만들어 둔 해독기는 없다.

아기가 가진 건 아주 작은 글자 조작(밀기·뒤집기·건너뛰기·반 바꾸기·xor·숫자↔글자 순서)뿐이다.
  1. 읽은 글에서 'A → B' 같은 예시를 보면, 작은 조작을 이어 붙여 A를 B로 만드는 방법을 스스로 찾고
     그걸 '배운 방법'으로 간직한다(어느 페이지에서 배웠는지 이름을 붙여).
  2. 읽은 글로 '말 같음'을 스스로 배운다(글자 두 개씩 이어지는 빈도, 아는 단어). 정답을 알려 주는 사람은 없다.
  3. 말 같지 않은 이상한 글(수수께끼)을 만나면 잊지 않고 남겨 두고, 틈날 때마다 아직 안 해 본 방법을 써 본다:
     배운 방법 → 배운 방법의 모양(값만 바꿔서) → 스스로 조작을 이어 붙여 보기(짧은 것부터 점점 길게).
  4. 풀리면(결과가 말 같으면) 어떻게 몇 번째에 풀었는지 남기고, 그 방법이 어떤 '생김새'의 글에 맞는지 배운다.
     스스로 이어 붙여 찾은 방법도 배운 방법이 된다.
LLM을 쓰지 않는다. 판단은 모두 읽은 글에서 센 것으로 한다.
"""
import math
import re

MAX_DEPTH_EXAMPLE = 3      # 예시에서 방법을 찾을 때 이어 붙이는 조작 수
MAX_DEPTH_BLIND = 3        # 예시 없이 스스로 찾을 때(짧은 것부터, 여러 번에 나눠서)
MAX_PUZZLES = 50           # 남겨 두는 수수께끼 수(넘으면 새것은 안 받음 — 남긴 것은 잊지 않음)
MIN_SEEN_CHARS = 300       # 이만큼 읽기 전에는 '이상한 글'을 판단하지 않는다
OK_LIKENESS = 0.6
OK_KNOWN = 0.5
OK_GAIN = 0.25

_ARROW = re.compile(r"(?:→|->|=>|⇒)")
_TOKEN = re.compile(r"[^\s.,!?;:\"'“”‘’()\[\]{}<>…·]+")

FAMILIES = ("latin", "digit", "hangul")


def _family(ch):
    o = ord(ch)
    if 97 <= o <= 122 or 65 <= o <= 90:
        return "latin"
    if 48 <= o <= 57:
        return "digit"
    if 0xAC00 <= o <= 0xD7A3:
        return "hangul"
    return None


def _block(ch):
    """(시작, 크기) — 글자가 속한 묶음."""
    o = ord(ch)
    if 97 <= o <= 122:
        return 97, 26
    if 65 <= o <= 90:
        return 65, 26
    if 48 <= o <= 57:
        return 48, 10
    if 0xAC00 <= o <= 0xD7A3:
        return 0xAC00, 11172
    return None


# ───────────── 작은 조작들(이것만 타고난다) ─────────────
def _shift(s, fam, k):
    out = []
    for ch in s:
        b = _block(ch)
        if b and _family(ch) == fam:
            out.append(chr(b[0] + (ord(ch) - b[0] + k) % b[1]))
        else:
            out.append(ch)
    return "".join(out)


def _mirror(s):
    out = []
    for ch in s:
        b = _block(ch)
        if b and _family(ch) == "latin":
            out.append(chr(b[0] + b[1] - 1 - (ord(ch) - b[0])))
        else:
            out.append(ch)
    return "".join(out)


def _xor(s, k):
    out = []
    for ch in s:
        o = ord(ch)
        if o >= 128:
            return None
        n = o ^ k
        if not (32 <= n < 127):
            return None
        out.append(chr(n))
    return "".join(out)


def _pos2letter(s):
    groups = re.split(r"\s*[/|]\s*|\s{2,}", s.strip())
    words = []
    for g in groups:
        nums = re.findall(r"\d+", g)
        if not nums or re.search(r"[^\d\s,\-.]", g):
            return None
        letters = []
        for n in nums:
            v = int(n)
            if not 1 <= v <= 26:
                return None
            letters.append(chr(96 + v))
        words.append("".join(letters))
    return " ".join(words)


def _letter2pos(s):
    words = []
    for w in s.split():
        nums = []
        for ch in w.lower():
            if not ("a" <= ch <= "z"):
                return None
            nums.append(str(ord(ch) - 96))
        words.append(" ".join(nums))
    return " / ".join(words) if words else None


def apply_op(op, s):
    if s is None:
        return None
    name = op[0]
    if name == "shift":
        return _shift(s, op[1], op[2])
    if name == "mirror":
        return _mirror(s)
    if name == "reverse":
        return s[::-1]
    if name == "reverse_words":
        return " ".join(w[::-1] for w in s.split(" "))
    if name == "reverse_order":
        return " ".join(s.split(" ")[::-1])
    if name == "swap_halves":
        n = len(s) // 2
        return s[n:] + s[:n]
    if name == "drop_spaces":
        return s.replace(" ", "")
    if name == "every":
        return s[op[2]::op[1]]
    if name == "xor":
        return _xor(s, op[1])
    if name == "pos2letter":
        return _pos2letter(s)
    if name == "letter2pos":
        return _letter2pos(s)
    return None


def apply_steps(steps, s):
    for op in steps:
        s = apply_op(op, s)
        if s is None or s == "":
            return None
    return s


def key_of(steps):
    return "|".join(":".join(str(x) for x in op) for op in steps)


def steps_of(key):
    out = []
    for part in key.split("|"):
        bits = part.split(":")
        op = [bits[0]] + [int(b) if re.fullmatch(r"-?\d+", b) else b for b in bits[1:]]
        out.append(tuple(op))
    return out


def skeleton(steps):
    """값을 뺀 모양: shift:latin:3 → shift:latin, xor:5 → xor."""
    sk = []
    for op in steps:
        if op[0] == "shift":
            sk.append(("shift", op[1]))
        elif op[0] == "xor":
            sk.append(("xor",))
        else:
            sk.append(op)
    return sk


_FIXED = [("mirror",), ("reverse",), ("reverse_words",), ("reverse_order",), ("swap_halves",),
          ("drop_spaces",), ("pos2letter",), ("letter2pos",),
          ("every", 2, 0), ("every", 2, 1), ("every", 3, 0), ("every", 3, 1), ("every", 3, 2)]


def blind_ops():
    """예시 없이 스스로 써 볼 조작(값을 하나하나 바꿔 보는 것 포함)."""
    ops = list(_FIXED)
    ops += [("shift", "latin", k) for k in range(1, 26)]
    ops += [("shift", "digit", k) for k in range(1, 10)]
    return ops


def _derived_ops(cur, dst):
    """예시를 보고 값을 알아내는 조작: 첫 글자끼리의 차이(밀기), 첫 글자 xor."""
    ops = []
    for fam in FAMILIES:
        a = next((c for c in cur if _family(c) == fam), None)
        if a is None:
            continue
        i = cur.index(a)
        if i < len(dst) and _family(dst[i]) == fam:
            b = _block(a)
            k = (ord(dst[i]) - ord(a)) % b[1]
            if k:
                ops.append(("shift", fam, k))
    if cur and dst and ord(cur[0]) < 128 and ord(dst[0]) < 128 and cur[0] != dst[0]:
        ops.append(("xor", ord(cur[0]) ^ ord(dst[0])))
    return ops


def induce(src, dst, max_depth=MAX_DEPTH_EXAMPLE):
    """src를 dst로 만드는 가장 짧은 조작 잇기(없으면 None). 너비 우선."""
    if not src or not dst or src == dst:
        return None
    frontier = [(src, [])]
    seen = {src}
    for _depth in range(max_depth):
        nxt = []
        for cur, steps in frontier:
            for op in list(_FIXED) + _derived_ops(cur, dst):
                out = apply_op(op, cur)
                if not out or out in seen:
                    continue
                if out == dst:
                    return steps + [op]
                seen.add(out)
                nxt.append((out, steps + [op]))
        frontier = nxt
        if len(frontier) > 20000:
            frontier = frontier[:20000]
    return None


def look_of(s):
    """글의 생김새: 글자 종류·띄어쓰기·길이."""
    fams = [_family(c) for c in s if not c.isspace()]
    fams = [f for f in fams if f]
    if not fams:
        script = "other"
    else:
        top = max(set(fams), key=fams.count)
        script = top if fams.count(top) >= 0.8 * len(fams) else "mixed"
    spaced = "띄움" if " " in s.strip() else "붙임"
    n = len(s)
    size = "짧음" if n < 10 else ("중간" if n < 30 else "김")
    return f"{script}/{spaced}/{size}"


# ───────────── '말 같음'을 읽은 글로 배운다 ─────────────
class LanguageSense:
    """글자 종류(라틴·한글·숫자)마다 따로: 두 글자 이어짐 빈도, 평소 점수. 단어는 함께."""
    def __init__(self):
        self.pairs = {}     # 두 글자 → 횟수 (^·$는 단어 시작·끝)
        self.firsts = {}    # 앞 글자 → 횟수
        self.words = {}     # 단어 → 횟수
        self.chars = {}     # 글자 종류 → 본 글자들
        self.seen = 0
        self.fam_seen = {}  # 글자 종류 → 읽은 글자 수
        self._sum, self._n = {}, {}      # 글자 종류 → 평소 단어 점수 합·수

    @staticmethod
    def tokens(text):
        return [t.lower() for t in _TOKEN.findall(text or "")]

    @staticmethod
    def script(t):
        fams = [_family(c) for c in t if _family(c)]
        if not fams:
            return "other"
        return max(set(fams), key=fams.count)

    def observe(self, text):
        toks = self.tokens(text)
        for t in toks:
            self.words[t] = self.words.get(t, 0) + 1
            w = "^" + t + "$"
            for a, b in zip(w, w[1:]):
                self.pairs[a + b] = self.pairs.get(a + b, 0) + 1
                self.firsts[a] = self.firsts.get(a, 0) + 1
            fam = self.script(t)
            self.chars.setdefault(fam, set()).update(t)
            self.seen += len(t)
            for c in t:
                f = _family(c)
                if f:
                    self.fam_seen[f] = self.fam_seen.get(f, 0) + 1
        for t in toks[:200]:
            fam = self.script(t)
            self._sum[fam] = self._sum.get(fam, 0.0) + self.word_score(t)
            self._n[fam] = self._n.get(fam, 0) + 1

    def word_score(self, t):
        """글자 이어짐이 평소 같은 정도(그 글자 종류에서 아무 글자나 고를 때보다 얼마나 나은지, 글자당)."""
        v = len(self.chars.get(self.script(t), ())) + 2
        w = "^" + t + "$"
        tot = 0.0
        for a, b in zip(w, w[1:]):
            p = (self.pairs.get(a + b, 0) + 0.1) / (self.firsts.get(a, 0) + 0.1 * v)
            tot += math.log(p) - math.log(1.0 / v)
        return tot / max(1, len(w) - 1)

    def typical(self, fam=None):
        if fam is None:
            n = sum(self._n.values())
            return sum(self._sum.values()) / n if n else 1.0
        return self._sum.get(fam, 0.0) / self._n[fam] if self._n.get(fam) else 1.0

    def known(self, t):
        return self.words.get(t, 0) >= 1 and (len(t) >= 2 or _family(t) == "hangul")

    def likeness(self, s):
        toks = self.tokens(s)
        if not toks:
            return 0.0, 0.0
        known = sum(1 for t in toks if self.known(t)) / len(toks)
        flow = sum(max(0.0, min(1.0, self.word_score(t) / max(0.2, self.typical(self.script(t))))) for t in toks) / len(toks)
        return 0.6 * known + 0.4 * flow, known

    def familiar_script(self, t):
        """이 글자 종류를 충분히 읽어 봤나(처음 보는 글자는 '암호'가 아니라 그냥 모르는 글)."""
        fams = [_family(c) for c in t if _family(c)]
        if not fams:
            return False
        top = max(set(fams), key=fams.count)
        return self.fam_seen.get(top, 0) >= MIN_SEEN_CHARS

    def strange_runs(self, text):
        """읽은 글 속 말 같지 않은 부분(이상한 글) 찾기."""
        if self.seen < MIN_SEEN_CHARS:
            return []
        out = []

        def min_len(t):
            return 2 if t and _family(t[0]) == "hangul" else 3

        for line in re.split(r"[\n.!?]+", text or ""):
            raw = line.split()
            run, scores = [], []
            for tok in raw + [None]:
                t = (_TOKEN.findall(tok) or [""])[0].lower() if tok else None
                sc = self.word_score(t) if t else 0.0
                odd = (bool(t) and len(t) >= min_len(t) and not self.known(t) and not t.isdigit()
                       and self.familiar_script(t) and sc < 0.2 * max(0.2, self.typical(self.script(t))))
                if odd:
                    run.append(tok)
                    scores.append(sc)
                    continue
                if run and t and len(t) < min_len(t) and not self.known(t):
                    run.append(tok)          # 짧은 모르는 조각은 이어진 이상한 글 안에 둔다
                    continue
                while run and len((_TOKEN.findall(run[-1]) or [""])[0]) < min_len(run[-1]):
                    run.pop()
                long_one = run and len(run[0]) >= (4 if _family(run[0][0]) == "hangul" else 8)
                if scores and sum(scores) / len(scores) < -0.5 and (len(scores) >= 2 or long_one):
                    out.append((" ".join(run).strip(".,;:\"'“”‘’()"), -sum(scores) / len(scores)))
                run, scores = [], []
            nums = re.findall(r"(?:\b\d{1,2}\b[\s,\-/]*){5,}", line)
            for n in nums:
                vals = [int(x) for x in re.findall(r"\d+", n)]
                if all(1 <= v <= 26 for v in vals) and vals != sorted(vals):
                    out.append((n.strip(" ,-/"), 1.0))
        return out


class MethodLearner:
    def __init__(self):
        self.sense = LanguageSense()
        self.tools = {}       # 방법 id → {steps(key), name, examples, wins, tries, looks{생김새:[풀림, 해봄]}, how}
        self.puzzles = {}     # 이상한 글 → {since, where, look, tries, tried[], blind_at, last}
        self.solved = []      # [{text, answer, tool, tries, at, where}]
        self.set_aside = {}   # 자리가 없어 미뤄 둔 수수께끼(버리지 않음)
        self.tick = 0
        self.turn = 0

    # ── 상태 저장 ──
    def snapshot(self):
        return {"sense": {"pairs": self.sense.pairs, "firsts": self.sense.firsts, "words": self.sense.words,
                          "chars": {f: sorted(c) for f, c in self.sense.chars.items()}, "seen": self.sense.seen,
                          "fam_seen": self.sense.fam_seen,
                          "sum": self.sense._sum, "n": self.sense._n},
                "tools": self.tools, "puzzles": self.puzzles, "solved": self.solved[-200:], "tick": self.tick, "turn": self.turn,
                "set_aside": dict(list(self.set_aside.items())[-500:])}

    def restore(self, st):
        if not st:
            return
        s = st.get("sense") or {}
        self.sense.pairs = dict(s.get("pairs") or {})
        self.sense.firsts = dict(s.get("firsts") or {})
        self.sense.words = dict(s.get("words") or {})
        ch = s.get("chars") or {}
        self.sense.chars = {f: set(c) for f, c in ch.items()} if isinstance(ch, dict) else {}
        self.sense.seen = s.get("seen", 0)
        self.sense.fam_seen = dict(s.get("fam_seen") or {})
        sm, n = s.get("sum"), s.get("n")
        self.sense._sum = dict(sm) if isinstance(sm, dict) else {}
        self.sense._n = dict(n) if isinstance(n, dict) else {}
        self.tools = dict(st.get("tools") or {})
        self.puzzles = dict(st.get("puzzles") or {})
        self.solved = list(st.get("solved") or [])
        self.set_aside = dict(st.get("set_aside") or {})
        self.tick = st.get("tick", 0)
        self.turn = st.get("turn", 0)

    # ── 읽기 ──
    def observe(self, text, where=None, tick=None):
        """읽은 글: 말 같음을 배우고, 예시에서 방법을 배우고, 이상한 글은 수수께끼로 남긴다."""
        if tick is not None:
            self.tick = tick
        events = []
        pairs = self.example_pairs(text)
        plain = _ARROW.sub(" ", text or "")
        for a, b in pairs:                      # 예시 양쪽 글은 '말 같음'을 배울 때 빼 둔다(암호 쪽이 섞이지 않게)
            plain = plain.replace(a, " ").replace(b, " ")
        strange = self.sense.strange_runs(plain)
        for s, _odd in strange:                 # 이상한 글은 '말 같음'을 배우는 데 쓰지 않는다
            plain = plain.replace(s, " ")
        self.sense.observe(plain)
        for a, b in pairs:
            got = self.learn_example(a, b, where)
            if got:
                events.append(("learned", got))
        for s, odd in strange:
            if s in self.puzzles or s in self.set_aside or any(p["text"] == s for p in self.solved):
                continue
            if len(self.puzzles) >= MAX_PUZZLES:
                # 가득 차면 덜 이상한 것을 '미뤄 둔 것'으로 옮긴다(버리지 않음 — 나중에 자리가 나면 다시 꺼냄)
                weakest = min(self.puzzles, key=lambda x: self.puzzles[x].get("odd", 1.0))
                if self.puzzles[weakest].get("odd", 1.0) >= odd:
                    self.set_aside[s] = {"since": self.tick, "where": where, "odd": odd}
                    continue
                self.set_aside[weakest] = self.puzzles.pop(weakest)
            self.puzzles[s] = {"since": self.tick, "where": where, "look": look_of(s), "tries": 0,
                               "tried": [], "blind_at": 0, "last": None, "odd": round(odd, 3)}
            events.append(("puzzle", s))
        return events

    @staticmethod
    def example_pairs(text):
        """'A → B' 모양을 찾는다. 왼쪽이 길면 오른쪽과 같은 단어 수만큼 끝에서 떼어 본 것도 후보."""
        out = []
        for line in re.split(r"[\n,;]+", text or ""):
            parts = _ARROW.split(line)
            if len(parts) != 2:
                continue
            left = parts[0].split(":")[-1].split(")")[-1].strip()
            right = re.split(r"[.!?]", parts[1])[0].strip()
            if not left or not right or len(left) > 60 or len(right) > 60:
                continue
            lw, rw = left.split(), right.split()
            cands = [left]
            if len(lw) > len(rw):
                cands.insert(0, " ".join(lw[-len(rw):]))
            for c in cands:
                out.append((c, right))
        return out

    def learn_example(self, src, dst, where=None):
        steps = induce(src, dst)
        if steps is None:
            return None
        key = key_of(steps)
        for tid, t in self.tools.items():
            if t["steps"] == key:
                t["examples"] = (t.get("examples") or [])[-9:] + [[src, dst]]
                return tid
        tid = f"방법{len(self.tools) + 1}"
        self.tools[tid] = {"steps": key, "name": where or "예시", "examples": [[src, dst]], "wins": 0, "tries": 0,
                           "looks": {}, "how": "예시를 보고", "at": self.tick}
        return tid

    # ── 풀기(끈질기게) ──
    def judge(self, before, after):
        if not after or after == before:
            return False
        lk, known = self.sense.likeness(after)
        lk0, _ = self.sense.likeness(before)
        return lk >= OK_LIKENESS and known >= OK_KNOWN and lk - lk0 >= OK_GAIN

    def _fit(self, tid, look):
        t = self.tools[tid]
        w, n = (t.get("looks") or {}).get(look, [0, 0])
        return ((w + 1) / (n + 2), (t["wins"] + 1) / (t["tries"] + 2))

    def _candidates(self, p):
        """아직 안 해 본 것: 배운 방법(생김새에 맞는 순) → 배운 방법의 모양에 다른 값 → 스스로 이어 붙이기."""
        tried = set(p["tried"])
        order = sorted(self.tools, key=lambda tid: self._fit(tid, p["look"]), reverse=True)
        for tid in order:
            k = self.tools[tid]["steps"]
            if k not in tried:
                yield k, tid, "배운 방법"
        seen_sk = set()
        for tid in order:
            sk = skeleton(steps_of(self.tools[tid]["steps"]))
            skk = key_of(sk)
            if skk in seen_sk:
                continue
            seen_sk.add(skk)
            for steps in self._fill(sk):
                k = key_of(steps)
                if k not in tried:
                    yield k, tid, "배운 방법의 모양"

    @staticmethod
    def _fill(sk):
        """모양에 값을 하나씩 넣어 본다(밀기 1~, xor 1~127)."""
        slots = []
        for op in sk:
            if op[0] == "shift":
                size = 26 if op[1] == "latin" else (10 if op[1] == "digit" else 11172)
                slots.append([("shift", op[1], k) for k in range(1, min(size, 60))])
            elif op[0] == "xor":
                slots.append([("xor", k) for k in range(1, 128)])
            else:
                slots.append([op])
        combos = [[]]
        for s in slots:
            combos = [c + [o] for c in combos for o in s]
            if len(combos) > 5000:
                combos = combos[:5000]
        return combos

    def _blind(self, index):
        """스스로 이어 붙이기: index번째 조합(1개짜리 전부 → 2개짜리 전부 → 3개짜리...)."""
        ops = blind_ops()
        n = len(ops)
        for depth in range(1, MAX_DEPTH_BLIND + 1):
            total = n ** depth
            if index < total:
                steps = []
                x = index
                for _ in range(depth):
                    steps.append(ops[x % n])
                    x //= n
                return steps
            index -= total
        return None

    def work(self, budget=12, tick=None):
        """틈날 때: 가장 오래 안 본 수수께끼 하나에 아직 안 해 본 방법을 budget번 써 본다."""
        if tick is not None:
            self.tick = tick
        if not self.puzzles:
            return None
        self.turn = getattr(self, "turn", 0) + 1       # 돌아가며(오래 안 본 것부터) 본다
        text = min(self.puzzles, key=lambda s: (self.puzzles[s].get("turn") or 0, self.puzzles[s]["since"]))
        p = self.puzzles[text]
        p["last"], p["turn"] = self.tick, self.turn
        used = 0
        for k, tid, how in self._candidates(p):
            if used >= budget:
                break
            used += 1
            p["tried"].append(k)
            out = self._try(text, p, k, tid)
            if out is not None:
                return self._solved(text, p, k, out, tid, how)
        while used < budget:
            steps = self._blind(p["blind_at"])
            if steps is None:
                break
            p["blind_at"] += 1
            k = key_of(steps)
            if k in p["tried"]:
                continue
            used += 1
            out = self._try(text, p, k, None)
            if out is not None:
                return self._solved(text, p, k, out, None, "스스로 이어 붙여서")
        return {"text": text, "solved": False, "tries": p["tries"]}

    def _try(self, text, p, k, tid):
        p["tries"] += 1
        out = apply_steps(steps_of(k), text)
        ok = self.judge(text, out)
        if tid is not None and k == self.tools[tid]["steps"]:
            t = self.tools[tid]
            t["tries"] += 1
            lk = t.setdefault("looks", {}).setdefault(p["look"], [0, 0])
            lk[1] += 1
            if ok:
                t["wins"] += 1
                lk[0] += 1
        return out if ok else None

    def _solved(self, text, p, k, out, tid, how):
        if tid is None or k != self.tools[tid]["steps"]:
            # 새로 찾은 방법도 배운 방법으로 간직한다
            same = next((i for i, t in self.tools.items() if t["steps"] == k), None)
            if same is None:
                same = f"방법{len(self.tools) + 1}"
                self.tools[same] = {"steps": k, "name": "스스로 찾음" if tid is None else self.tools[tid]["name"],
                                    "examples": [], "wins": 0, "tries": 0, "looks": {}, "how": how, "at": self.tick}
            t = self.tools[same]
            t["wins"] += 1
            t["tries"] += 1
            lk = t.setdefault("looks", {}).setdefault(p["look"], [0, 0])
            lk[0] += 1
            lk[1] += 1
            tid = same
        rec = {"text": text, "answer": out, "tool": tid, "steps": k, "how": how, "tries": p["tries"],
               "since": p["since"], "at": self.tick, "where": p.get("where")}
        self.solved.append(rec)
        self.puzzles.pop(text, None)
        if self.set_aside and len(self.puzzles) < MAX_PUZZLES:      # 자리가 났으니 미뤄 둔 것을 다시 꺼낸다
            back = max(self.set_aside, key=lambda x: self.set_aside[x].get("odd", 0))
            old = self.set_aside.pop(back)
            self.puzzles[back] = {"since": old.get("since", self.tick), "where": old.get("where"), "look": look_of(back),
                                  "tries": old.get("tries", 0), "tried": list(old.get("tried") or []),
                                  "blind_at": old.get("blind_at", 0), "last": None, "odd": old.get("odd", 0)}
        return dict(rec, solved=True)

    def view(self):
        return {"배운 방법": [{"id": i, "이름": t["name"], "조작": t["steps"], "어떻게": t.get("how"),
                            "풀어 봄": f"{t['wins']}/{t['tries']}"} for i, t in self.tools.items()],
                "풀지 못한 수수께끼": [{"글": s, "해 본 수": p["tries"], "처음 본 곳": p.get("where")}
                                for s, p in self.puzzles.items()],
                "푼 수수께끼": [{"글": r["text"], "답": r["answer"], "방법": r["tool"], "몇 번째": r["tries"]}
                             for r in self.solved[-10:]]}
