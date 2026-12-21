# -*- coding: utf-8 -*-
"""language_learning.py — 말을 겪어서 배운다(한글). 정해진 틀·조사 목록 없음.

  Morphology   : 들은·읽은 글에서 '여러 단어 뒤에 붙는 끝부분'을 스스로 찾아
                 단어를 나눈다(조사·어미를 미리 넣지 않음). 사전 표제어는 컴퓨터가
                 원래 가진 기본 지식으로만 쓴다.
  FrameLearner : 사람 말에서 단어 자리를 비운 '틀'(예: "_ 찾아줘")을 기억하고,
                 그 틀을 들었을 때 찾기 / 대답하기 / 그냥 두기 중 무엇을 하면
                 사람이 좋아하는지 겪으면서 배운다(톰슨 표집 = 해 보면서 배우기).
                 사람 목소리의 좋음/아님만 타고난 신호로 받고, "고마워" 같은
                 단어가 그 신호와 함께 나온다는 것도 배운다.
처음엔 아무 말도 못 알아듣는다. 많이 겪을수록 는다.
"""
from collections import Counter, defaultdict
import random
import re

# 사람 말을 들은 뒤 아기가 하는 반응(2026-12-08 사용자가 정함: 정해 둔 '찾기·대답·그냥 듣기' 셋 대신, 몸 동작이나 말 중에서
# 겪은 결과로 고름). 이름은 그대로 화면·기록에 보인다.
JUST = "그냥"            # 하던 대로(눈길은 들은 낱말에 둔 채)
SEEK = "찾아보기"        # 그 낱말을 화면에 띄우러 감 — 그 말투 뒤에 그게 화면에 보일 때 좋아한 걸 겪은 뒤에만 고를 수 있음
BODY = ("몸:읽기", "몸:누르기", "몸:뒤로", "몸:찾기 칸", "몸:실행", "몸:처음 화면",
        "몸:글자 치기")   # 그 낱말에 몸 동작 하나(글자 치기: 키보드로 그 말을 침 — 2026-12-09)
SAY_READ, SAY_HEARD, SAY_ECHO, SAY_ASK, SAY_DUNNO = "말:읽은 것", "말:들은 것", "말:따라", "말:물음", "말:몰라"
# 들은 틀로 말하기(진행기록 131): 사람 말에서 자주 들은 짧은 틀('이건 _야'·'_ 켜 봐')에 낱말을 넣어 스스로 말함 — 아이의 첫
# 이어 말하기는 들은 말의 덩어리 틀에 낱말을 바꿔 넣는 것이 많고(Lieven·Pine·Baldwin 1997: 이어 말한 것의 평균 60%),
# 엄마 말의 51%가 52개 덩어리 틀로 시작하며 아이도 같은 틀을 엄마가 쓰는 만큼 씀(Cameron-Faulkner·Lieven·Tomasello 2003).
# 사람과 주고받는 중에(들은 말에 반응할 때 — baby._responses_for), 스스로 말해 본 낱말이 VOCAB_FOR_COMBINING개가 된 뒤부터.
SAY_FRAME = "말:틀"
SAYS = (SAY_READ, SAY_HEARD, SAY_ECHO, SAY_ASK, SAY_DUNNO, SAY_FRAME)
# 첫 이어 말하기가 나올 때 흔한 말하는 낱말 수는 50~100개(Bates·Goodman 1997이 Bates 외 1988·Nelson 1973 등을 들어 씀) —
# 그 아래 끝(50)부터 들은 틀로 말하기를 고를 수 있음
VOCAB_FOR_COMBINING = 50
OPTIONS = (JUST, SEEK) + BODY + SAYS
# 낱말만 올려 묻기('사과?' — 한 낱말 시기의 물음). 들은 묻는 말투가 생겨도 이것도 늘 고를 수 있고, 대답이 왔나로 같이 배운다.
# (전에는 묻는 말투가 하나라도 생기면 이걸 못 골라서, 그 말투들이 다 안 통해도(사람이 '응?') 그것만 써 봤다 — 2026-12-15,
# ⑧ 재 보니 씨앗 13: '응?' 240번, 뒤 절반 물음 7번. 낱말만 올린 물음은 대답이 왔는데도 다시 못 썼다)
WORD_Q = "(낱말만 올려 묻기)"
# 처음 믿음(겪기 전). '그냥'은 결과를 알기 어려워 조금 낮게 — 아기는 들으면 뭐든 해 본다(해 봐야 배운다).
_PRIOR = {o: ((1.0, 2.0) if o == JUST else (1.0, 1.0)) for o in OPTIONS}
_OLD_NAMES = {SEEK: "find", SAY_READ: "answer", JUST: "ignore"}   # 예전 기억(찾기·대답·그냥 듣기)을 옮길 때
MAX_SUFFIX = 3
_SPLIT = re.compile(r"[\s\.,!?\"'“”‘’()\[\]{}<>:;·…~\-–—/？！]+")


def tokens_of(text):
    return [t for t in _SPLIT.split(text or "") if t]


class Morphology:
    def __init__(self, prior_vocab=None):
        self.prior = set(prior_vocab or ())       # 사전 표제어(기본 지식)
        self.names = set()                        # 겪어서 아는 이름(읽은 글 제목, 화면에서 본 파일 이름) — 저장 안 함(들을 때 채움)
        self.freq = Counter()                     # 글자 덩어리가 통째로 나온 횟수
        self.suffix_stems = defaultdict(Counter)  # 끝부분 -> 앞부분 -> 횟수
        self.stem_suffixes = defaultdict(set)     # 앞부분 -> 붙어 본 끝부분들

    def add_prior(self, words):
        self.prior.update(w for w in words if w)

    def add_names(self, words):
        """겪어서 아는 이름(읽은 글 제목·화면에서 본 파일 이름)을 더한다 — 들을 때 통째로 알아듣는다."""
        self.names.update(w for w in words if w)

    def observe(self, text):
        for tok in tokens_of(text):
            self.freq[tok] += 1
            for i in range(1, min(MAX_SUFFIX, len(tok) - 1) + 1):
                stem, suf = tok[:-i], tok[-i:]
                self.suffix_stems[suf][stem] += 1
                self.stem_suffixes[stem].add(suf)

    def _free(self, stem):
        """혼자 나오거나, 서로 다른 끝부분과 붙어 본 앞부분 = 독립 단어.
        끝부분들이 모두 같은 글자로 시작하면(동+물, 동+물이) 아직 한 덩어리로 본다."""
        if stem in self.prior or self.freq.get(stem, 0) > 0:
            return True
        firsts = {suf[0] for suf in self.stem_suffixes.get(stem, ())}
        return len(firsts) >= 2

    def productivity(self, suf):
        """이 끝부분이 서로 다른 독립 단어 몇 개에 붙어 봤나(많을수록 조사·어미 같다)."""
        stems = self.suffix_stems.get(suf)
        if not stems:
            return 0
        return sum(1 for st in stems if self._free(st))

    def split(self, tok):
        """(앞부분, 끝부분). 근거가 없으면 통째로 (tok, '').
        이미 아는 낱말·이름(사전 표제어, 읽은 글 제목, 화면에서 본 파일 이름)은 통째로 둔다 — 아기는 아는 낱말을
        덩어리로 알아듣고 그걸 발판 삼아 옆 말을 나눈다(Bortfeld 외 2005). 전에는 '시계'도 '시'(사전에 있음)+'계'(여러
        말 뒤에 붙어 봄)로 떼어 내서, 사람이 '시계 켜 줘' 하면 없는 '시'를 찾았다."""
        if tok in self.prior or tok in self.names:
            return (tok, "")
        best, best_score = (tok, ""), 0.0
        for i in range(1, min(MAX_SUFFIX, len(tok) - 1) + 1):
            stem, suf = tok[:-i], tok[-i:]
            if not self._free(stem):
                continue
            p = self.productivity(suf)
            if p < 2:
                continue
            score = p * (2.0 if stem in self.prior else 1.0)
            if score > best_score:
                best, best_score = (stem, suf), score
        return best

    def segments(self, text):
        out = []
        for tok in tokens_of(text):
            stem, suf = self.split(tok)
            out.append(stem)
            if suf:
                out.append("~" + suf)
        return out

    def snapshot(self):
        return {"prior_n": len(self.prior), "freq": dict(self.freq),
                "suffix_stems": {s: dict(c) for s, c in self.suffix_stems.items()}}

    def restore(self, d):
        if not isinstance(d, dict):
            return
        self.freq = Counter(d.get("freq", {}))
        self.suffix_stems = defaultdict(Counter, {s: Counter(c) for s, c in d.get("suffix_stems", {}).items()})
        self.stem_suffixes = defaultdict(set)
        for s, stems in self.suffix_stems.items():
            for st in stems:
                self.stem_suffixes[st].add(s)


class FrameLearner:
    WIN_STAY = True          # 이긴 건 또 함(끄면 늘 겪은 만큼 골라 봄 — 견주기용)

    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        # 말투 -> 반응 -> [좋음+1, 아님+1](반응은 OPTIONS — 몸 동작·말·찾아보기·그냥)
        self.values = defaultdict(lambda: {o: list(v) for o, v in _PRIOR.items()})
        self.heard = Counter()            # 말 조각이 사람 말에 나온 횟수(내용어/기능어 구분용)
        self.tone_words = defaultdict(lambda: [0, 0])   # 단어 -> [좋음과 같이, 아님과 같이]
        self.history = []                 # (tick, 틀, 선택, 성공) — 얼마나 늘었는지 보기용
        self.targets = defaultdict(Counter)   # 틀 -> 좋은 반응을 받았을 때 보고 있던 화면 종류
        self.ask_values = defaultdict(lambda: [1.0, 1.0])   # 내가 물을 때 쓴 틀 -> [대답 옴+1, 못 알아들음+1]
        # 틀 -> 물음꼴(끝이 올라가는 말, 글로는 '?')로 들은 횟수. 물음 틀은 들은 물음에서만 — 아이의 첫 물음은 들은 물음의
        # 덩어리 틀에서 나오고(Dąbrowska 2000, Rowland 외 2003), 물음과 서술은 억양으로 5~9개월이면 가린다(Frota 외 2014).
        # 이름 붙이기('이건 사전이야')·시키는 말('시계 켜 봐')의 틀을 물음에 쓰던 것 고침(진행기록 130).
        self.asked_heard = Counter()
        self.stated_heard = Counter()      # 틀 -> 물음꼴이 아니게(서술·시키는 말) 들은 횟수 — 들은 틀로 말하기(SAY_FRAME)에 씀
        self.produced = Counter()          # 내가 스스로 말해 본 낱말(묻기·틀로 말하기) -> 횟수: 말하는 낱말 수
        self.forms = defaultdict(Counter)   # 틀 -> 좋은 반응을 받았을 때 누른 이름의 꼬리(''·'.txt'·'.exe' 등)
        self.not_targets = defaultdict(Counter)   # 틀 -> 보여 줬는데 '아니'였던 화면 종류
        self.last = {}                      # 틀 -> [선택, 맞았나]: 그 말투에서 마지막으로 해 보고 겪은 것
        self.sounds = {}                    # 들은 소리(나눈 자리 없이) -> 지금 그 소리를 알아듣는 말투
        self.carries = []                   # 같은 소리를 새로 나눠 듣고 겪은 걸 옮긴 것(최근) [옛 말투, 새 말투]
        self.carried = 0
        self.heard_how = defaultdict(lambda: [1.0, 1.0])   # '들은 것'을 말할 때 어떻게 들은 말이었나(대답·알려 줌·그냥 한 말) -> [좋음, 아님]

    # 내용어: 사람 말에서 드물게 나오는 조각(자주 나오는 건 '찾아줘' 같은 기능 조각)
    def content_word(self, segs, known, things=None):
        cands = [s for s in segs if not s.startswith("~")]
        if not cands:
            return None
        if things:
            # 말 속에 내가 아는 '것'(읽었거나 세상에 있는 이름)이 있으면 그게 말하려는 것이다
            # ('나무에 대해 말해줘' → '대해'가 아니라 '나무')
            named = [s for s in cands if s in things]
            if named:
                cands = named
        def score(s):
            return ((2.0 if s in known else 1.0) / (1.0 + self.heard.get(s, 0)), -cands.index(s))
        return max(cands, key=score)

    @staticmethod
    def sound_of(frame):
        """말투를 들은 소리 그대로(끝부분을 나눈 자리 없이): '_ 찾아 ~줘'와 '_ 찾아줘'는 같은 소리."""
        if not isinstance(frame, str):
            return None
        out = []
        for p in frame.split():
            if p.startswith("~") and out:
                out[-1] += p[1:]
            else:
                out.append(p)
        return " ".join(out)

    def current(self, frame):
        """같은 소리를 지금 알아듣는 말투(예전에 나눈 대로 적힌 말투가 와도 지금 말투로)."""
        if not isinstance(frame, str):
            return frame
        return self.sounds.get(self.sound_of(frame), frame)

    def frame_of(self, segs, word):
        parts = ["_" if s == word else s for s in segs]
        frame = " ".join(parts)
        key = self.sound_of(frame)
        old = self.sounds.get(key)
        if old is not None and old != frame:
            self._carry(old, frame)
        self.sounds[key] = frame
        return frame

    def _carry(self, old, new):
        """같은 소리를 새로 나눠 들었다(끝부분을 알게 됨): 그 말투로 겪은 것을 새로 나눈 말투로 옮긴다. 아이도 통째로
        익힌 말('찾아줘')을 '찾아 + 줘'로 알게 된 뒤에도 그 말에 무엇을 해야 하는지는 그대로 안다(덩어리로 익힌 말을
        나중에 나눠 알게 됨 — Tomasello 2003, Bannard·Lieven·Tomasello 2009). 전에는 말을 새로 나누는 순간 처음 듣는
        말투가 되어 해 오던 일을 다시 헤맸다(따라가 보니 그렇게 들은 부탁의 절반을 못 함 — 아는 말투는 89%)."""
        ov = self.values.pop(old, None)
        if ov is not None:
            nv = self.values[new]
            b_old, b_new = self._backoff(old), self._backoff(new)
            for o in OPTIONS:
                for i in (0, 1):
                    net = ov.get(o, _PRIOR[o])[i] - _PRIOR[o][i]
                    if net <= 0:
                        continue
                    nv.setdefault(o, list(_PRIOR[o]))[i] += net
                    if o != JUST and b_old != b_new:
                        # 비슷한 말투(빈자리 뒤 말이 같은 것)에 빌려주던 몫도 새로 나눈 말투 쪽으로 옮김
                        if b_new is not None:
                            self.values[b_new].setdefault(o, list(_PRIOR[o]))[i] += net
                        if b_old is not None and b_old in self.values:
                            row = self.values[b_old].setdefault(o, list(_PRIOR[o]))
                            row[i] = max(_PRIOR[o][i], row[i] - net)
        k_old, k_new = self._kind_key(old), self._kind_key(new)
        for table in (self.targets, self.forms, self.not_targets):
            moved = table.pop(old, None)
            if not moved:
                continue
            table[new].update(moved)
            if k_old != k_new:
                if k_new is not None:
                    table[k_new].update(moved)
                if k_old is not None and k_old in table:
                    table[k_old].subtract(moved)
                    table[k_old] = +table[k_old]
                    if not table[k_old]:
                        table.pop(k_old)
        lo = self.last.pop(old, None)
        if lo is not None and new not in self.last:
            self.last[new] = lo
        av = self.ask_values.pop(old, None)
        if av is not None:
            nav = self.ask_values[new]
            nav[0] += av[0] - 1.0
            nav[1] += av[1] - 1.0
        aq = self.asked_heard.pop(old, 0)
        if aq:
            self.asked_heard[new] += aq
        sq = self.stated_heard.pop(old, 0)
        if sq:
            self.stated_heard[new] += sq
        if ov is not None or lo is not None:
            self.carried += 1
            self.carries = (self.carries + [[old, new]])[-20:]

    def _backoff(self, frame):
        """처음 듣는 틀은 '빈자리 뒤 조각'이 같은 틀들의 경험을 빌린다."""
        parts = frame.split()
        if "_" not in parts:
            return None
        tail = [p for p in parts[parts.index("_") + 1:] if not p.startswith("~")]
        return ("tail", tail[-1]) if tail else None

    def observe_utterance(self, segs):
        for s in set(segs):
            self.heard[s] += 1

    def _counts(self, frame):
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        own = self.values[frame]
        b = self._backoff(frame)
        if b is None:
            return {o: list(own.get(o, _PRIOR[o])) for o in OPTIONS}
        other = self.values[b]
        g = lambda d, o: d.get(o, _PRIOR[o])
        return {o: [g(own, o)[0] + 0.5 * (g(other, o)[0] - 1.0), g(own, o)[1] + 0.5 * (g(other, o)[1] - 1.0)]
                for o in OPTIONS}

    def choose(self, frame, allowed=OPTIONS):
        """그 말투에서 마지막으로 한 게 맞았으면 또 그걸 하고(이긴 건 또 함), 틀렸거나 처음 듣는 말투면 겪은 만큼 골라 본다
        (해 보면서 배우기). 아이도 맞았던 생각은 그대로 두고 틀렸을 때만 다른 걸 골라 본다(win-stay, lose-sample —
        Bonawitz 외 2014). 전에는 '찾아 줘'에 찾기가 여러 번 맞았어도, 해 본 적 없는 '말로 대답'을 가끔 골라 봤다."""
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        last = self.last.get(frame) if self.WIN_STAY else None
        if last and last[1] and last[0] in allowed:
            return last[0]
        c = self._counts(frame)
        samples = {o: self.rng.betavariate(max(1e-3, c[o][0]), max(1e-3, c[o][1])) for o in allowed}
        return max(samples, key=samples.get)

    def experienced(self, frame):
        """이 말투(빈자리에 무엇이 들어가든 같은 말)에 무언가 해 보고(찾기·대답) 사람 반응을 겪은 적이 있나 — 겪어 온
        말투면 부탁·물음 같은 늘 듣는 말이고, 처음 듣는 말이면 무엇에 대해 새로 알려 주는 말일 수 있다."""
        v = self.values.get(self.current(frame))
        return v is not None and any(sum(v.get(o, _PRIOR[o])) > sum(_PRIOR[o]) for o in OPTIONS if o != JUST)

    def belief(self, frame):
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        c = self._counts(frame)
        return {o: c[o][0] / (c[o][0] + c[o][1]) for o in OPTIONS}

    def evidence(self, frame, option=SEEK):
        """그 말투에 그 행동을 해 보고 좋았던/아니었던 수(비슷한 말투에서 빌려 온 것 포함)."""
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        c = self._counts(frame)[option]
        return max(0.0, c[0] - 1.0), max(0.0, c[1] - 1.0)

    def update(self, frame, option, success, tick=None):
        """그 말투에 그 반응을 해 보고 사람 반응이 좋았나/아니었나."""
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        if option not in OPTIONS:
            return
        v = self.values[frame]
        v.setdefault(option, list(_PRIOR[option]))[0 if success else 1] += 1.0
        self.last[frame] = [option, bool(success)]
        b = self._backoff(frame)
        if b is not None:
            self.values[b].setdefault(option, list(_PRIOR[option]))[0 if success else 1] += 1.0
        self.history.append((tick, frame, option, bool(success)))
        del self.history[:-2000]

    def tried(self, frame_values):
        """그 말투에서 겪은 수(처음 믿음 빼고)."""
        return sum(a + b - sum(_PRIOR.get(o, (1.0, 1.0))) for o, (a, b) in frame_values.items())

    def learn_heard_how(self, how, success):
        if how:
            self.heard_how[how][0 if success else 1] += 1.0

    def pick_heard(self, records):
        """들은 말 가운데 말할 것: 어떻게 들은 말(대답·알려 줌·그냥 한 말)을 말했을 때 좋아했나를 겪은 대로(해 보며 배움)."""
        if not records:
            return None
        best, top = None, -1.0
        for r in records:
            a, b = self.heard_how[r.get("how") or "들음"]
            s = self.rng.betavariate(a, b) + 1e-6 * (r.get("tick") or 0)
            if s > top:
                best, top = r, s
        return best

    def note_question(self, frame):
        """물음꼴(끝이 올라가는 말)로 들은 틀을 센다(위 asked_heard)."""
        if isinstance(frame, str):
            self.asked_heard[frame] += 1

    def note_statement(self, frame):
        """물음꼴이 아니게 들은 틀을 센다(위 stated_heard)."""
        if isinstance(frame, str):
            self.stated_heard[frame] += 1

    @staticmethod
    def short_frame(frame):
        """덩어리 틀로 쓸 만한 짧은 틀: 빈자리 하나, 그 밖의 말(끝부분 '~' 빼고)은 하나나 둘 — 엄마 말의 덩어리 틀은 대개 두
        낱말·형태소(Cameron-Faulkner 외 2003). 그 밖의 말이 없는 틀('_'·'_ ~네')은 낱말 하나라 이어 말하기가 아님."""
        parts = frame.split() if isinstance(frame, str) else []
        return parts.count("_") == 1 and 1 <= len([p for p in parts if p != "_" and not p.startswith("~")]) <= 2

    def statement_frames(self):
        """들은 틀로 말하기에 쓸 수 있는 틀과 들은 횟수: 물음꼴이 아니게 들은 짧은 틀."""
        return {fr: n for fr, n in self.stated_heard.items() if n > 0 and self.short_frame(fr)}

    def choose_statement_frame(self):
        """들은 틀로 말할 때 쓸 틀: 많이 들은 틀일수록 자주(아이도 엄마가 쓰는 만큼 씀 — Cameron-Faulkner 외 2003)."""
        frames = self.statement_frames()
        if not frames:
            return None
        keys = sorted(frames)
        r = self.rng.random() * sum(frames[k] for k in keys)
        for k in keys:
            r -= frames[k]
            if r < 0:
                return k
        return keys[-1]

    def question_frames(self):
        """물을 때 쓸 수 있는 여러 낱말 물음 틀(배운 것): 물음꼴로 들은 짧은 틀(빈자리 하나, 그 밖의 말 하나나 둘 — short_frame).
        말해 본 낱말이 VOCAB_FOR_COMBINING개가 된 뒤부터(여러 낱말 물음도 이어 말하기라서 — 그 전엔 낱말만 올려 묻기만).
        예전엔 '아는 걸 말해 줬을 때 사람이 좋아했던 틀'이어야 했다(물음인지 가릴 길이 그것뿐이던 때). 물음꼴(억양)로 가리게 된
        뒤(진행기록 130)엔 그 조건 때문에 사람이 물어 준 틀이 하나도 안 생겼다(아기가 물음에 되묻기만 해서 말해 준 적이 없음).
        아이의 첫 물음도 들은 덩어리 틀에서 시작하고, 많이 들은 것부터 씀(Dąbrowska 2000 — 초록, Rowland 외 2003 — 진행기록 132).
        해 달라는 말을 물음꼴로 한 틀('_ 켜 줄래')도 들어오지만, 써 보면 대답이 안 와서(사람이 알려 달라는 말로 듣지 않음) 덜 고른다."""
        if len(self.produced) < VOCAB_FOR_COMBINING:
            return []
        return [fr for fr, n in self.asked_heard.items() if n >= 1 and self.short_frame(fr)]

    def choose_question(self):
        """물을 때 쓸 틀: 물음 틀(question_frames)과 낱말만 올려 묻기(WORD_Q) 중에서. 들은 만큼 자주 고르고(아이도 엄마가 쓰는
        만큼 같은 틀을 씀 — Cameron-Faulkner 외 2003), 써 봤을 때 대답이 안 오던 틀은 덜 고른다(해 보면서 배움 — 들은 횟수 ×
        대답이 온 정도를 뽑은 값). 낱말만 올려 묻기의 들은 횟수는 낱말 하나로 물은 것('뭐라고?'·'메모장?' — 틀 '_')에 1을 더함."""
        frames = self.question_frames()
        if not frames:
            self.rng.betavariate(*self.ask_values[WORD_Q])     # (물음 틀이 없을 때 예전과 같은 차례로 뽑음)
            return WORD_Q
        weights = {fr: self.asked_heard[fr] * self.rng.betavariate(*self.ask_values[fr]) for fr in sorted(frames)}
        weights[WORD_Q] = (1 + self.asked_heard.get("_", 0)) * self.rng.betavariate(*self.ask_values[WORD_Q])
        r = self.rng.random() * sum(weights.values())
        for fr, w in weights.items():
            r -= w
            if r < 0:
                return fr
        return WORD_Q

    def learn_ask(self, frame, answered):
        if frame:
            self.ask_values[frame][0 if answered else 1] += 1.0

    def _kind_key(self, frame):
        """보여 줄 화면 종류를 빌려 올 비슷한 말투: 빈자리 뒤 말이 모두 같은 것('파일 열어줘'끼리). 끝말 하나만 같은 건
        ('파일 열어줘'와 '페이지 열어줘') 무엇을 보여 달라는지가 다를 수 있어 빌리지 않는다 — 아이의 처음 말은 낱말마다
        따로 익힌 덩어리다(Tomasello 2000). 무엇을 할지(찾기·대답)는 끝말이 같은 말투에서 그대로 빌린다(_backoff)."""
        parts = frame.split() if isinstance(frame, str) else []
        if "_" not in parts:
            return None
        tail = [p for p in parts[parts.index("_") + 1:] if not p.startswith("~")]
        return ("kind", " ".join(tail)) if tail else None

    def learn_target(self, frame, screen_kind):
        """이 틀로 부탁받았을 때 어떤 화면을 보여 줘야 사람이 좋아했나(겪은 대로)."""
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        self.targets[frame][screen_kind] += 1
        b = self._kind_key(frame)
        if b is not None:
            self.targets[b][screen_kind] += 1

    def learn_not_target(self, frame, screen_kind):
        """이 틀로 부탁받았을 때 이 화면을 보여 줬더니 아니라고 했다."""
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        self.not_targets[frame][screen_kind] += 1
        b = self._kind_key(frame)
        if b is not None:
            self.not_targets[b][screen_kind] += 1

    def ruled_out(self, frame):
        """좋아한 적은 없고 두 번 넘게 아니라고 한 화면 종류(이 틀, 없으면 비슷한 틀)."""
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        out = set()
        for key in (frame, self._kind_key(frame)):
            if key is None:
                continue
            bad, good = self.not_targets.get(key, {}), self.targets.get(key, {})
            out |= {k for k, n in bad.items() if n >= 2 and not good.get(k)}
        return out

    def _blocked(self, frame, kind):
        """이 말투에서 직접 겪어 보니 그 화면은 아니었다(두 번 넘게 '아니', 맞은 적은 없음)."""
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        bad, good = self.not_targets.get(frame) or {}, self.targets.get(frame) or {}
        return bad.get(kind, 0) >= 2 and not good.get(kind)

    def _borrowed_kind(self, frame):
        """비슷한 말투(빈자리 뒤 말이 모두 같은 것)에서 빌려 온 화면 종류 — 이 말투에서 직접 겪어 틀린 거면 빌리지 않음."""
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        b = self._kind_key(frame)
        if b is None or not self.targets.get(b):
            return None, False
        kind = self.targets[b].most_common(1)[0][0]
        return kind, self._blocked(frame, kind)

    def target_kind(self, frame):
        """이 말투의 부탁에 보여 줘야 할 화면 종류: 이 말투에서 맞았던 것, 없으면 비슷한 말투에서 빌려 옴. 빌려 온 게 이
        말투에선 여러 번 틀렸으면 빌리지 않고 다시 알아본다 — 아이도 따로 익힌 말이 일반 규칙을 막는다(went가 goed를
        막음 — Marcus 외 1992). 전에는 '_ 페이지 열어줘'가 '_ 파일 열어줘'의 '파일'을 빌려 와서, 파일이 아니라는 말을
        일곱 번 들어도 계속 파일을 열었다."""
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        own = self.targets.get(frame)
        if own:
            return own.most_common(1)[0][0]
        kind, blocked = self._borrowed_kind(frame)
        return None if blocked else kind

    def learn_form(self, frame, tail):
        """이 틀의 부탁에는 이런 꼬리가 붙은 이름을 눌렀을 때 사람이 좋아했다(겪은 대로)."""
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        self.forms[frame][tail] += 1
        b = self._kind_key(frame)
        if b is not None:
            self.forms[b][tail] += 1

    def form_counts(self, frame):
        frame = self.current(frame)          # 예전에 나눈 대로 적힌 말투가 와도 지금 말투로
        own = self.forms.get(frame)
        if own:
            return own
        b = self._kind_key(frame)
        if b is None or self._borrowed_kind(frame)[1]:
            return Counter()                 # 빌려 온 화면이 이 말투에선 틀렸으니 이름 꼬리도 빌리지 않음
        return self.forms.get(b, Counter())

    def learn_tone(self, segs, good):
        for s in set(segs):
            self.tone_words[s][0 if good else 1] += 1

    def reaction_word(self, s):
        """반응 말: 좋음이나 아님 한쪽과 늘(열에 여덟 넘게, 두 번 넘게) 같이 들은 말('아니', '맞아', '고마워').
        양쪽과 다 들은 말('그거')이나 아무 말에나 붙는 끝부분('~야')은 반응 말이 아니다."""
        if not s or s.startswith("~"):
            return False
        g, b = self.tone_words.get(s, (0, 0))
        return g + b >= 2 and max(g, b) >= 0.8 * (g + b)

    def tone_of(self, segs):
        """사람 글만 보고 좋음/아님을 짐작(배운 반응 말로). 근거 없으면 None. 전에는 끝부분('~야')과 양쪽과 다 들은
        말까지 셌서, 사람이 채팅으로 'X 뭐야?' 하고 연달아 물으면 두 번째 물음부터 반응으로 듣고 넘어갔다."""
        good = bad = 0.0
        for s in segs:
            if self.reaction_word(s):
                g, b = self.tone_words[s]
                good += g / (g + b)
                bad += b / (g + b)
        if good + bad == 0:
            return None
        return good > bad

    def snapshot(self):
        return {"values": {k if isinstance(k, str) else "\x00".join(k): v for k, v in self.values.items()},
                "heard": dict(self.heard),
                "tone_words": {k: v for k, v in self.tone_words.items()},
                "history": self.history,
                "ask_values": dict(self.ask_values),
                "asked_heard": dict(self.asked_heard),
                "stated_heard": dict(self.stated_heard), "produced": dict(self.produced),
                "targets": {(k if isinstance(k, str) else "\x00".join(k)): dict(v) for k, v in self.targets.items()},
                "forms": {(k if isinstance(k, str) else "\x00".join(k)): dict(v) for k, v in self.forms.items()},
                "not_targets": {(k if isinstance(k, str) else "\x00".join(k)): dict(v) for k, v in self.not_targets.items()},
                "last": {k: list(v) for k, v in self.last.items() if isinstance(k, str)},
                "sounds": dict(self.sounds), "carries": [list(c) for c in self.carries], "carried": self.carried,
                "heard_how": {k: list(v) for k, v in self.heard_how.items()}}

    def restore(self, d):
        if not isinstance(d, dict):
            return
        for k, v in d.get("values", {}).items():
            key = tuple(k.split("\x00")) if "\x00" in k else k
            self.values[key] = {o: list(v.get(o) or v.get(_OLD_NAMES.get(o)) or _PRIOR[o]) for o in OPTIONS}
        self.heard = Counter(d.get("heard", {}))
        for k, v in d.get("heard_how", {}).items():
            self.heard_how[k] = list(v)
        for k, v in d.get("tone_words", {}).items():
            self.tone_words[k] = list(v)
        self.history = [tuple(h) for h in d.get("history", [])]
        for k, v in d.get("ask_values", {}).items():
            self.ask_values[k] = list(v)
        # 물음꼴로 들은 틀(진행기록 130). 그 전 기억엔 없어서, 물음을 다시 들을 때까지는 낱말만 올려 묻는다.
        self.asked_heard = Counter(d.get("asked_heard", {}))
        self.stated_heard = Counter(d.get("stated_heard", {}))      # 들은 틀로 말하기(진행기록 131)
        self.produced = Counter(d.get("produced", {}))
        for k, v in d.get("targets", {}).items():
            key = tuple(k.split("\x00")) if "\x00" in k else k
            self.targets[key] = Counter(v)
        for k, v in d.get("forms", {}).items():
            key = tuple(k.split("\x00")) if "\x00" in k else k
            self.forms[key] = Counter(v)
        for k, v in d.get("not_targets", {}).items():
            key = tuple(k.split("\x00")) if "\x00" in k else k
            self.not_targets[key] = Counter(v)
        if "last" in d:
            old_to_new = {v: k for k, v in _OLD_NAMES.items()}
            self.last = {k: [old_to_new.get(v[0], v[0])] + list(v[1:]) for k, v in d["last"].items()}
        else:                                # 예전 기억: 겪은 기록에서 말투마다 마지막 것을 찾음
            self.last = {}
            for h in self.history:
                if len(h) >= 4 and isinstance(h[1], str) and h[3] is not None:
                    self.last[h[1]] = [h[2], bool(h[3])]
        self.carries = [list(c) for c in d.get("carries", [])]
        self.carried = int(d.get("carried", 0))
        if "sounds" in d:
            self.sounds = dict(d["sounds"])
        else:
            self._join_same_sounds()

    def _join_same_sounds(self):
        """예전 기억(같은 소리를 여러 말투로 나눠 따로 겪은 것): 소리마다 가장 많이 겪은 말투 하나로 모은다(한 번만)."""
        self.sounds = {}
        groups = defaultdict(list)
        for frame, v in list(self.values.items()):
            if isinstance(frame, str) and "_" in frame.split():
                n = sum(v.get(o, _PRIOR[o])[i] - _PRIOR[o][i] for o in OPTIONS for i in (0, 1))
                groups[self.sound_of(frame)].append((n, frame))
        for key, rows in groups.items():
            rows.sort(key=lambda r: (-r[0], r[1]))
            keep = rows[0][1]
            for _n, other in rows[1:]:
                self._carry(other, keep)
            self.sounds[key] = keep


def _has_batchim(word):
    """소리로 들리는 성질(받침 있음/없음). 조사 고르기는 이걸로 '배운다'."""
    last = (word or " ")[-1]
    if not ("가" <= last <= "힣"):
        return None
    return (ord(last) - 0xAC00) % 28 != 0


class SpeechLearner:
    """말하기: 들은 말·읽은 글의 조각 순서를 배워서 새 문장을 지어낸다.
    정해진 문장 틀 없음. 많이 들을수록 길고 자연스러워진다."""
    START, END = "<s>", "</s>"

    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.bi = defaultdict(Counter)
        self.tri = defaultdict(Counter)
        self.after_sound = defaultdict(Counter)   # (받침 있음?) -> 뒤에 붙은 끝부분

    def observe(self, segs):
        seq = [self.START] + list(segs) + [self.END]
        for i in range(1, len(seq)):
            self.bi[seq[i - 1]][seq[i]] += 1
            if i >= 2:
                self.tri[(seq[i - 2], seq[i - 1])][seq[i]] += 1
        self.observe_sounds(segs)

    def observe_sounds(self, segs):
        """받침 소리 뒤에 어떤 끝부분이 붙나만 배운다(어떤 말투에서 들었든 같은 소리 규칙)."""
        seq = [self.START] + list(segs)
        for i in range(1, len(seq)):
            if seq[i].startswith("~") and not seq[i - 1].startswith(("~", "<")):
                self.after_sound[_has_batchim(seq[i - 1])][seq[i]] += 1

    def _candidates(self, p2, p1):
        c = self.tri.get((p2, p1))
        if c and sum(c.values()) >= 2:
            return c, 1.0
        return self.bi.get(p1, Counter()), 0.6

    def generate(self, start, assoc=None, max_len=8, jump=None):
        """start로 시작해 배운 순서대로 잇는다. assoc(조각)->점수: 그 단어와 함께 겪은 것.
        jump{조각: 점수}: 첫 말 다음에 그 단어와 함께 겪은 말로 건너뛸 수 있다(연상).
        건너뛴 뒤에는 다시 배운 순서대로 잇는다."""
        out = [start]
        p2, p1 = self.START, start
        conf = 1.0
        for step in range(max_len - 1):
            cands, trust = self._candidates(p2, p1)
            total = sum(cands.values())
            leaps = {}
            if step == 0 and jump:
                known = {t: v for t, v in jump.items() if t != start and t in self.bi and v > 0}
                z = sum(known.values())
                leaps = {t: v / z for t, v in known.items()} if z else {}
            if not total and not leaps:
                break
            if not total:
                cands, total, trust = Counter(), 1, 0.6
            weights = {}
            for tok, n in cands.items():
                if tok == start and tok != self.END:
                    continue
                w = n / total
                if tok.startswith("~"):
                    snd = self.after_sound.get(_has_batchim(p1))
                    if snd:
                        w *= (1 + snd.get(tok, 0)) / (1 + sum(snd.values()) / max(1, len(snd)))
                elif assoc is not None and tok != self.END:
                    w *= 1.0 + assoc(tok)
                weights[tok] = w
            for tok, v in leaps.items():
                weights[tok] = weights.get(tok, 0.0) + v
            if not weights:
                break
            toks = list(weights)
            tok = self.rng.choices(toks, weights=[weights[t] for t in toks], k=1)[0]
            conf *= trust * weights[tok] / sum(weights.values())
            if tok == self.END or conf < 0.02:
                break
            out.append(tok)
            p2, p1 = p1, tok
        return self.render(out), conf, len(out)

    @staticmethod
    def render(segs):
        text = ""
        for s in segs:
            if s.startswith("~"):
                text += s[1:]
            else:
                text += (" " if text else "") + s
        return text

    def snapshot(self):
        return {"bi": {k: dict(v) for k, v in self.bi.items()},
                "tri": {"\x00".join(k): dict(v) for k, v in self.tri.items()},
                "after_sound": {str(k): dict(v) for k, v in self.after_sound.items()}}

    def restore(self, d):
        if not isinstance(d, dict):
            return
        self.bi = defaultdict(Counter, {k: Counter(v) for k, v in d.get("bi", {}).items()})
        self.tri = defaultdict(Counter, {tuple(k.split("\x00")): Counter(v) for k, v in d.get("tri", {}).items()})
        conv = {"True": True, "False": False, "None": None}
        self.after_sound = defaultdict(Counter, {conv.get(k, None): Counter(v) for k, v in d.get("after_sound", {}).items()})


class SemanticMemory:
    """읽은 글에서 뜻을 겪어서 배운다(패턴으로 뽑지 않는다).

    - 함께 나옴: 한 페이지 안에서 같이 읽은 단어
    - 넓은 말: 내 설명에 나오고, 다른 많은 설명에도 나오는 말(예: '동물')
    - 비슷한 말: 설명에 같은 말들이 많이 겹치는 단어(예: 개 ↔ 고양이)
    모두 겪은 횟수로 세고, 숫자로 보인다. 확실하다고 단정하지 않는다."""

    def __init__(self):
        self.cooc = defaultdict(Counter)      # 제목 -> 그 설명 속 말 -> 횟수
        self.mentions = defaultdict(set)      # 말 -> 그 말이 나온 설명(제목)들
        self.pages = set()
        self.texts = {}                       # 제목 -> 읽은 글 그대로(다시 나눠 볼 수 있게)

    def remember_text(self, title, text):
        self.texts[title] = text

    def rebuild(self, segment):
        """단어 나누기가 늘었으면, 예전에 읽은 글도 지금 아는 만큼 다시 나눠 본다."""
        self.cooc = defaultdict(Counter)
        self.mentions = defaultdict(set)
        self.pages = set()
        for title, text in self.texts.items():
            self.observe_page(title, segment(text))

    def observe_page(self, title, segs):
        content = [s for s in segs if not s.startswith("~") and s != title]
        if not content:
            return
        self.pages.add(title)
        for s in content:
            self.cooc[title][s] += 1
            self.mentions[s].add(title)

    def related(self, word, k=6):
        out = Counter(self.cooc.get(word, {}))
        for t in self.mentions.get(word, ()):     # 그 말이 나온 설명의 제목도 관련
            out[t] += 1
        return [w for w, _ in out.most_common(k)]

    def broader(self, word, k=3):
        """넓은 말 후보: 내 설명에 있고, 다른 설명에도 많이 나오는 말. (말, 점수)"""
        own = self.cooc.get(word)
        if not own:
            return []
        n = max(1, len(self.pages))
        scored = []
        for w, c in own.items():
            general = len(self.mentions.get(w, ())) - 1          # 나 말고 몇 설명에 나왔나
            if general <= 0:
                continue
            has_page = 1.5 if w in self.pages else 1.0          # 그 말도 설명이 있는 '것'
            scored.append((w, round(c * general / n * has_page, 3)))
        return sorted(scored, key=lambda x: -x[1])[:k]

    def similar(self, word, k=3):
        a = self.cooc.get(word)
        if not a:
            return []
        out = []
        for other, b in self.cooc.items():
            if other == word:
                continue
            keys = set(a) | set(b)
            inter = sum(min(a.get(x, 0), b.get(x, 0)) for x in keys)
            union = sum(max(a.get(x, 0), b.get(x, 0)) for x in keys)
            if inter:
                out.append((other, round(inter / union, 3)))
        return sorted(out, key=lambda x: -x[1])[:k]

    def snapshot(self):
        return {"cooc": {k: dict(v) for k, v in self.cooc.items()}, "texts": dict(self.texts)}

    def restore(self, d):
        if not isinstance(d, dict):
            return
        self.texts = dict(d.get("texts", {}))
        for t, row in d.get("cooc", {}).items():
            self.cooc[t] = Counter(row)
            self.pages.add(t)
            for s in row:
                self.mentions[s].add(t)
