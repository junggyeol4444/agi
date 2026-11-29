# -*- coding: utf-8 -*-
"""computer_world.py — 몸 없는 컴퓨터가 사는 세상.

아기는 몸이 없다. 화면을 보고, 읽고, 링크를 누르고, 검색하고, 사람에게 묻는다.
행동과 관측의 형식은 하나이고, 그 뒤의 "세상"만 바꿔 끼운다.

  SimSource   : 시뮬레이션. 사전 뜻풀이로 만든 페이지·링크·검색 (인터넷 안 씀)
  RealSource  : 진짜 인터넷. 페이지를 가져오는 함수를 주입받는다
                (기본은 crawler.py의 위키백과 통로 — 사용자 PC에서만 실제로 동작)
  SimPerson   : 시뮬레이션 사람. 가끔 말을 걸고, 물으면 대답(가끔 모름·틀림),
                가끔 부탁한다("X 찾아줘").
  RealPerson  : 진짜 사람(화면 채팅). 시뮬처럼 스스로 말하지 않는다.

한 걸음(= 아기의 하루)에 보는 것은 작게 유지한다(엔진 속도 때문).
  scr:<화면 종류>   home / page / results / error / answer
  chg:<변화>        new(새 화면) / more(다음 부분) / end(더 없음) / same(안 바뀜)
  link:yes|no       지금 보이는 부분에 누를 수 있는 단어가 있나
  who:spoke|quiet   사람이 이번에 말했나
  match:yes|no      마음에 둔 단어가 지금 화면 제목과 같은가
                    (단어 자체는 관측에 안 넣는다 — 내용 기억은 따로)
정해진 보상은 없다. 사람이 "고마워"라고 하는 것도 그냥 보이는 관측이다.
"""
import random
import re

ACTIONS = ["read", "follow", "back", "search", "ask", "wait"]
CHUNK = 4            # 한 번에 보이는 단어 수
HOME_LINKS = 8       # 시작 화면에 보이는 링크 수
MAX_RESULTS = 6

_PUNCT = re.compile(r"[\s\.,!?\"'“”‘’()\[\]{}<>:;·…~\-–—/]+")
# 붙어 있는 조사를 떼어 표제어와 맞춰 본다(긴 것부터).
_JOSA = sorted(["은", "는", "이", "가", "을", "를", "의", "에", "에서", "에게", "께",
                "로", "으로", "와", "과", "도", "만", "나", "이나", "이다", "다",
                "하다", "하는", "한", "할", "해", "적", "적인", "들"], key=len, reverse=True)


def split_words(text):
    return [t for t in _PUNCT.split(text or "") if t]


def strip_josa(token, vocab):
    """표제어에 있으면 그대로, 아니면 조사 하나를 떼어 표제어와 맞춰 본다."""
    if token in vocab:
        return token
    for j in _JOSA:
        if token.endswith(j) and len(token) > len(j):
            base = token[: -len(j)]
            if base in vocab:
                return base
    return None


class Screen:
    def __init__(self, kind, title=None, words=None, links=None, source=None, text=None):
        self.kind = kind
        self.title = title
        self.words = list(words or [])
        self.links = set(links or ())
        self.source = source
        self.text = text
        self.cursor = 0

    def visible(self):
        return self.words[self.cursor:self.cursor + CHUNK]

    def resolve(self, token):
        """보이는 글자(조사 붙은 것 포함)가 누를 수 있는 링크면 그 링크 이름."""
        if token in self.links:
            return token
        return strip_josa(token, self.links)

    def snapshot(self):
        return {"kind": self.kind, "title": self.title, "words": self.words,
                "links": sorted(self.links), "source": self.source,
                "text": self.text, "cursor": self.cursor}

    @classmethod
    def restore(cls, d):
        s = cls(d.get("kind", "home"), d.get("title"), d.get("words"), d.get("links"),
                d.get("source"), d.get("text"))
        s.cursor = int(d.get("cursor", 0))
        return s


# ───────────────────────── 세상 내용(페이지) ─────────────────────────
class SimSource:
    """사전 항목으로 만든 작은 백과사전. 인터넷 안 씀."""
    kind = "simulation"

    def __init__(self, entries):
        self.entries = {}
        for e in entries:
            w, d = e.get("word"), e.get("definition")
            if w and d and w not in self.entries:
                self.entries[w] = {"definition": d, "category": e.get("category")}
        self.vocab = set(self.entries)
        self._index = {}
        self._pages = {}
        for title, info in self.entries.items():
            words = split_words(info["definition"])
            links = set()
            for t in words:
                base = strip_josa(t, self.vocab)
                if base and base != title:
                    links.add(base)
                    self._index.setdefault(base, set()).add(title)
            self._index.setdefault(title, set()).add(title)
            self._pages[title] = (words, links)

    def titles(self):
        return sorted(self.entries)

    def page(self, title):
        if title not in self._pages:
            return None
        words, links = self._pages[title]
        return {"title": title, "words": [title] + words, "links": links,
                "text": self.entries[title]["definition"],
                "source": f"sim:{title}"}

    def search(self, query):
        hits = self._index.get(query, set())
        ordered = ([query] if query in hits else []) + sorted(h for h in hits if h != query)
        return ordered[:MAX_RESULTS]


class RealSource:
    """진짜 인터넷 통로. fetch(title) -> {"summary", "links"} 를 주입받는다.
    기본 fetch는 crawler.crawl (위키백과, 정직한 User-Agent). 사용자 PC에서만 동작.
    여기(개발 환경)에서는 가짜 fetch로만 시험한다."""
    kind = "internet"

    MIN_INTERVAL = 1.0   # 같은 곳에 너무 자주 요청하지 않는다(초)

    def __init__(self, fetch=None, lang="ko", seed_titles=None):
        if fetch is None:
            import crawler

            def fetch(title):
                return crawler.crawl(title, lang)
        self._fetch = fetch
        self.lang = lang
        self._cache = {}
        self.vocab = set()
        self.last_error = None
        self.seed_titles = seed_titles      # 시작 화면에 보일 단어들(엔진이 준다)
        self._last_request = 0.0

    def _get(self, title):
        if title in self._cache:
            return self._cache[title]
        import time
        wait = self.MIN_INTERVAL - (time.time() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.time()
        try:
            got = self._fetch(title)
            self.last_error = None
        except Exception as e:          # 끊김·차단 등은 '에러 화면'으로 겪는다
            got = None
            self.last_error = f"{type(e).__name__}: {e}"
        if got and got.get("summary"):
            links = [l for l in (got.get("links") or []) if isinstance(l, str) and l and l != title]
            words = split_words(got["summary"]) + links[:12]   # 맨 아래 '관련 링크'처럼 보인다
            self.vocab.update(links)
            self.vocab.add(title)
            page = {"title": title, "words": [title] + words, "links": set(links),
                    "text": got["summary"], "source": got.get("url") or f"web:{title}"}
        else:
            page = None
        self._cache[title] = page
        return page

    def titles(self):
        cached = [t for t, p in self._cache.items() if p]
        seeds = list(self.seed_titles() if callable(self.seed_titles) else (self.seed_titles or []))
        return sorted(set(cached) | set(seeds))

    def page(self, title):
        return self._get(title)

    def search(self, query):
        return [query] if self._get(query) else []


# ───────────────────────── 사람 ─────────────────────────
class SimPerson:
    """가끔 말을 걸고, 물으면 대답한다(가끔 모름·틀림), 가끔 부탁한다."""
    kind = "simulation"

    def __init__(self, source, rng, talk_rate=0.04, wrong_rate=0.1, unknown_rate=0.1):
        self.source, self.rng = source, rng
        self.talk_rate, self.wrong_rate, self.unknown_rate = talk_rate, wrong_rate, unknown_rate
        self.waiting_for = None       # 부탁해 둔 단어

    def answer(self, word):
        titles = self.source.titles()
        r = self.rng.random()
        if not word or word not in self.source.vocab or r < self.unknown_rate or not titles:
            return {"type": "answer", "word": word, "text": "몰라", "truth": None}
        if r < self.unknown_rate + self.wrong_rate:
            other = self.rng.choice(titles)
            page = self.source.page(other)
            return {"type": "answer", "word": word, "text": page["text"], "truth": False}
        page = self.source.page(word)
        return {"type": "answer", "word": word, "text": page["text"] if page else "몰라",
                "truth": True if page else None}

    def maybe_talk(self, screen):
        if self.waiting_for and screen.kind == "page" and screen.title == self.waiting_for:
            done = self.waiting_for
            self.waiting_for = None
            return {"type": "thanks", "word": done, "text": f"{done} 찾았네, 고마워"}
        if self.rng.random() >= self.talk_rate:
            return None
        titles = self.source.titles()
        if not titles:
            return None
        word = self.rng.choice(titles)
        if self.waiting_for is None and self.rng.random() < 0.5:
            self.waiting_for = word
            return {"type": "request", "word": word, "text": f"{word} 찾아줘"}
        return {"type": "mention", "word": word, "text": word}


class RealPerson:
    """화면 채팅의 진짜 사람. 스스로 말하지 않고, 들어온 말을 한 걸음에 하나씩 보여준다."""
    kind = "human"

    def __init__(self):
        self.inbox = []
        self.waiting_for = None

    def say(self, event):
        self.inbox.append(event)

    def answer(self, word):
        return {"type": "answer", "word": word, "text": "몰라", "truth": None}

    def maybe_talk(self, screen):
        if self.waiting_for and screen.kind == "page" and screen.title == self.waiting_for:
            done = self.waiting_for
            self.waiting_for = None
            return {"type": "found", "word": done, "text": f"{done} 페이지를 찾음"}
        return self.inbox.pop(0) if self.inbox else None


# ───────────────────────── 세상 ─────────────────────────
class ComputerWorld:
    """행동 하나 → 관측 토큰 묶음. 엔진(live_one)이 부르는 형식."""
    legacy_reward_enabled = False
    last_vision = last_audio = None
    last_vision_source = last_audio_source = None

    def __init__(self, source, person=None, seed=None):
        self.rng = random.Random(seed)
        self.source = source
        self.person = person if person is not None else SimPerson(source, self.rng)
        self.history = []
        self.screen = self._home()
        self.focus = None
        self.last_event = None        # 이번 걸음에 사람이 한 말
        self.last_read = None         # 이번 걸음에 읽은 부분 {"title","words","text","source"}
        self.last_effect = "new"

    # 화면 만들기
    def _home(self):
        titles = self.source.titles()
        shown = self.rng.sample(titles, min(HOME_LINKS, len(titles))) if titles else []
        return Screen("home", None, shown, shown, source="home")

    def _open(self, title):
        p = self.source.page(title)
        if not p:
            return Screen("error", title, [title], (), source=None)
        return Screen("page", title, p["words"], p["links"], source=p["source"], text=p["text"])

    def action_state(self):
        return {"screen": self.screen.kind, "has_link": self._has_link(),
                "person": self.last_event["type"] if self.last_event else "quiet"}

    def _has_link(self):
        return any(self.screen.resolve(w) for w in self.screen.visible())

    def choose_focus(self, interest=None):
        """주의: 보이는 단어 중 가장 궁금한 것. interest(word)->점수 를 엔진이 준다."""
        vocab = getattr(self.source, "vocab", set())
        vis = [self.screen.resolve(w) or strip_josa(w, vocab) or w for w in self.screen.visible()]
        if self.last_event and self.last_event.get("word"):
            vis = vis + [self.last_event["word"]]
        if not vis:
            self.focus = None
            return None
        if interest is None:
            self.focus = vis[0]
        else:
            self.focus = max(vis, key=lambda w: (interest(w), -vis.index(w)))
        return self.focus

    def step(self, action, prev_sit=None, years=None, query=None):
        """엔진 형식: (관측, 보상(항상 0), 들은 단어, 언어)."""
        s = self.screen
        effect = "same"
        self.last_read = None
        self.last_answer = None       # 이번 걸음에 새로 들은 대답만
        target = query or self.focus
        if action == "read":
            if s.cursor + CHUNK < len(s.words):
                s.cursor += CHUNK
                effect = "more"
            else:
                effect = "end"
        elif action == "follow":
            shown = [s.resolve(w) for w in s.visible()]
            shown = [w for w in shown if w]
            pick = target if target in shown else (shown[0] if shown else None)
            if pick is not None:
                self.history.append(s)
                self.screen = self._open(pick)
                effect = "new"
        elif action == "back":
            if self.history:
                self.screen = self.history.pop()
                effect = "new"
        elif action == "search":
            if target:
                found = self.source.search(target)
                self.history.append(s)
                if found:
                    self.screen = Screen("results", target, found, found, source="search")
                else:
                    self.screen = Screen("error", target, [target], (), source="search")
                effect = "new"
        elif action == "ask":
            if target:
                ans = self.person.answer(target)
                self.history.append(s)
                self.screen = Screen("answer", target, [target] + split_words(ans["text"]), (),
                                     source="person", text=ans["text"])
                self.last_answer = ans
                effect = "new"
        # wait: 아무것도 안 바뀜
        if len(self.history) > 50:
            self.history = self.history[-50:]
        self.last_effect = effect
        if self.screen.kind in ("page", "answer") and effect in ("new", "more"):
            self.last_read = {"title": self.screen.title, "kind": self.screen.kind,
                              "words": self.screen.visible(), "text": self.screen.text,
                              "source": self.screen.source,
                              "first_chunk": self.screen.cursor == 0}
        self.last_event = self.person.maybe_talk(self.screen)
        heard = self.last_event.get("word") if self.last_event else None
        return self.observation(), 0.0, heard, ("ko" if heard else None)

    def observation(self):
        tokens = [f"scr:{self.screen.kind}", f"chg:{self.last_effect}",
                  "link:yes" if self._has_link() else "link:no",
                  "who:spoke" if self.last_event else "who:quiet"]
        if self.focus:
            # 어떤 단어인지는 넣지 않는다(내용 기억은 엔진의 읽은 것·들은 것으로 따로 간다).
            # 여기서 배우는 건 '컴퓨터가 어떻게 움직이나'. 마음에 둔 단어가 화면 제목과
            # 같은지(찾던 걸 보고 있나)만 본다.
            tokens.append("match:yes" if self.screen.title == self.focus else "match:no")
        return tuple(tokens)

    # 저장/복원(내용 자체는 source에서 다시 만든다)
    def snapshot(self):
        return {"screen": self.screen.snapshot(),
                "history": [h.snapshot() for h in self.history[-20:]],
                "focus": self.focus, "last_effect": self.last_effect,
                "waiting_for": getattr(self.person, "waiting_for", None)}

    def restore(self, d):
        if not isinstance(d, dict):
            return
        try:
            self.screen = Screen.restore(d["screen"])
            self.history = [Screen.restore(h) for h in d.get("history", [])]
            self.focus = d.get("focus")
            self.last_effect = d.get("last_effect", "new")
            if hasattr(self.person, "waiting_for"):
                self.person.waiting_for = d.get("waiting_for")
        except Exception:
            self.screen = self._home()
            self.history = []


def sim_entries_from_dictionary(levels=("초급", "중급"), pos=None, limit=3000):
    """사전(국립국어원 한국어기초사전, CC BY-SA 2.0 KR)에서 페이지 재료를 가져온다.
    이미 받아 둔 dict_cache가 있으면 그걸 쓰고, 없으면 dict_loader가 받는다(사용자 PC)."""
    import dict_loader
    words = dict_loader.load_words(levels=levels, pos_filter=pos, limit=limit, save=False)
    return [w for w in words if w.get("definition")]
