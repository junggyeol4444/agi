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

집(시뮬)은 아기가 자라는 PC다. 몸(누르기·두 번 누르기·찾기·글자 치기)은 밖(사용자의 윈도우 PC, screen_world.py)과 같게,
집 안 물건은 밖보다 적고 쉽게, 인터넷은 없다 — 인터넷은 밖이다(사용자 2026-12-09 "시뮬이 집이고 인터넷이 밖").
사전은 집 PC의 '사전' 프로그램이다(아기 자기 사전 — 컴퓨터의 강점, 아기_성장_조사와_재설계안.txt 3-2·3-5):
  follow = 한 번 클릭(바탕화면·폴더의 아이콘은 골라지기만, 링크는 그리로 감)
  run    = 두 번 클릭(아이콘을 연다 — 폴더 창·메모장 창·프로그램이 켜짐·사전, 링크는 그리로 감)
  search = 사전 창이면 사전에서 찾기, 아니면 시작 검색(이름이 딱 맞는 프로그램·파일·폴더가 바로 열림, 없으면 사전에서
           찾은 것이 사전 창으로 — 밖에서 시작 검색에 없으면 웹 결과가 브라우저로 뜨는 자리. 집엔 인터넷이 없어 사전).
           (ComputerWorld를 인터넷으로 쓸 때(화면 장치가 없을 때)는 예전처럼 브라우저 창이면 웹 검색, 시작 검색이 없으면 웹 검색)
  home   = 바탕화면(Win+D), back = 앞 화면(Alt+←)
  type   = 글자 치기(키보드): 앞 창이 메모장이면 마음에 둔 말을 치고 Enter. 바탕화면·폴더에선 그 이름의 아이콘이 골라짐
           (윈도우의 '치면 그 이름으로 가기'), 그 밖엔 글자를 받을 칸이 없어 그대로. (밖에서 글자 치기는 사용자 허락 전까지 안 함)

한 걸음(= 아기의 하루)에 보는 것은 작게 유지한다(엔진 속도 때문).
  scr:<화면 종류>   home(바탕화면) / folder / file(메모장) / output(켜진 프로그램) / dict(사전 첫 화면) /
                    page(사전 뜻풀이) / results(사전에서 찾은 것) / error / answer
                    (인터넷으로 쓸 때: web(브라우저 시작 페이지) / page / results)
  chg:<변화>        new(새 화면) / more(다음 부분) / end(더 없음) / same(안 바뀜)
  link:yes|no       지금 보이는 부분에 누를 수 있는 단어가 있나
  who:spoke|quiet   사람이 이번에 말했나
  match:yes|no      마음에 둔 단어가 지금 화면 제목과 같은가
                    (단어 자체는 관측에 안 넣는다 — 내용 기억은 따로)
정해진 보상은 없다. 사람이 "고마워"라고 하는 것도 그냥 보이는 관측이다.
"""
import random
import re
import zlib

ACTIONS = ["read", "follow", "back", "search", "ask", "wait", "run", "home", "type"]
CHUNK = 4            # 한 번에 보이는 단어 수
HOME_LINKS = 8       # 브라우저 시작 페이지에 보이는 링크 수(바탕화면엔 아이콘만)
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
    def __init__(self, kind, title=None, words=None, links=None, source=None, text=None, targets=None):
        self.kind = kind
        self.targets = dict(targets or {})   # 링크 이름 -> ("folder"|"file", 경로) — 파일 화면용
        self.title = title
        self.words = list(words or [])
        self.links = set(links or ())
        self.source = source
        self.text = text
        self.cursor = 0
        self.typed = []                      # 이 창(메모장)에 아기가 쳐 넣은 말들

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
                "text": self.text, "cursor": self.cursor, "typed": list(self.typed),
                "targets": {k: list(v) for k, v in self.targets.items()}}

    @classmethod
    def restore(cls, d):
        s = cls(d.get("kind", "home"), d.get("title"), d.get("words"), d.get("links"),
                d.get("source"), d.get("text"),
                {k: tuple(v) for k, v in (d.get("targets") or {}).items()})
        s.cursor = int(d.get("cursor", 0))
        s.typed = list(d.get("typed") or [])
        return s


# ───────────────────────── 세상 내용(페이지) ─────────────────────────
class SimSource:
    """사전 항목으로 만든 작은 백과사전. 인터넷 안 씀.
    foreign: 다른 나라 말 항목(영어·일본어 낱말, 번역 — 컴퓨터 강점, 재설계안 3-5). 집 '사전' 프로그램에서 펴 보고 찾을 수
    있다(12-14 사용자 "이어 줘"). 사람(보호자)이 고르는 낱말(titles)은 그대로 한국어 표제어만."""
    kind = "simulation"

    def __init__(self, entries, foreign=()):
        self.entries = {}
        for e in entries:
            w, d = e.get("word"), e.get("definition")
            if w and d and w not in self.entries:
                self.entries[w] = {"definition": d, "category": e.get("category")}
        self._native = sorted(self.entries)
        for e in foreign or ():
            w, d = e.get("word"), e.get("definition")
            if w and d and w not in self.entries:
                self.entries[w] = {"definition": d, "category": e.get("category"), "lang": e.get("lang")}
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
        """한국어 표제어(사람이 말할 때 고르는 낱말)."""
        return list(self._native)

    def all_titles(self):
        """사전에 든 것 전부 — 다른 나라 말 항목까지."""
        return sorted(self.entries)

    def foreign_titles(self):
        """다른 나라 말 항목만."""
        native = set(self._native)
        return [t for t in sorted(self.entries) if t not in native]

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

    def __init__(self, fetch=None, lang="ko", seed_titles=None, search=None):
        if fetch is None:
            import crawler

            def fetch(title):
                return crawler.crawl(title, lang)
            if search is None:
                def search(query):
                    return crawler.search(query, lang, MAX_RESULTS)
        self._search = search          # None이면 '그 이름의 페이지가 있나'로만 찾는다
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
        """검색 결과 제목 목록. 끊기면 에러 화면으로 겪는다."""
        if self._search is None:
            return [query] if self._get(query) else []
        import time
        wait = self.MIN_INTERVAL - (time.time() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.time()
        try:
            found = [t for t in (self._search(query) or []) if isinstance(t, str) and t][:MAX_RESULTS]
            self.last_error = None
        except Exception as e:
            self.last_error = f"{type(e).__name__}: {e}"
            return []
        self.vocab.update(found)
        return found


# ───────────────────────── 파일·프로그램(자비스) ─────────────────────────
FILES_LINK = "내파일"
INTERNET_LINK = "인터넷"            # 바탕화면의 브라우저 아이콘 — ComputerWorld를 인터넷으로 쓸 때만(집엔 없음)
DICT_PROGRAM = "사전.exe"           # 집 PC의 사전 프로그램: 아기 자기 사전(인터넷이 아님 — 인터넷은 밖, 2026-12-09)
DICT_FOREIGN_SHOWN = 2               # 사전 첫 화면에 같이 보이는 다른 나라 말 낱말 수(정해 둔 값 — 바꿔도 됨)


# ───────────────────────── 키보드(컴퓨터 쪽) ─────────────────────────
# 집 PC의 키보드: 글쇠 하나를 누르면 글자 하나가 나온다. 한글은 두벌식(표준 배열)으로 닿소리·홀소리 하나씩 나오고, 컴퓨터가
# 그것을 모아 글자로 만든다(입력기). 아기는 어느 글쇠가 무슨 글자인지 모른 채 시작해서 눌러 보고 화면에 나온 것을 보며 익힌다
# (다시 짜기 ⑤, 2026-12-14). 한/영 전환은 아직 없어서 한글 글쇠(ko:)와 영문 글쇠(en:)를 따로 둔 글쇠로 친다.
_DUBEOLSIK = {"q": "ㅂ", "w": "ㅈ", "e": "ㄷ", "r": "ㄱ", "t": "ㅅ", "y": "ㅛ", "u": "ㅕ", "i": "ㅑ", "o": "ㅐ", "p": "ㅔ",
              "a": "ㅁ", "s": "ㄴ", "d": "ㅇ", "f": "ㄹ", "g": "ㅎ", "h": "ㅗ", "j": "ㅓ", "k": "ㅏ", "l": "ㅣ",
              "z": "ㅋ", "x": "ㅌ", "c": "ㅊ", "v": "ㅍ", "b": "ㅠ", "n": "ㅜ", "m": "ㅡ",
              "Q": "ㅃ", "W": "ㅉ", "E": "ㄸ", "R": "ㄲ", "T": "ㅆ", "O": "ㅒ", "P": "ㅖ"}
KEYBOARD = {**{"ko:" + k: v for k, v in _DUBEOLSIK.items()},
            **{"en:" + c: c for c in "abcdefghijklmnopqrstuvwxyz"},
            **{c: c for c in "0123456789.,?!"}, "space": " "}
_INITIAL = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_MEDIAL = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
_FINAL = ["", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ", "ㅁ", "ㅂ", "ㅄ",
          "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]
_VOWEL_PAIRS = {("ㅗ", "ㅏ"): "ㅘ", ("ㅗ", "ㅐ"): "ㅙ", ("ㅗ", "ㅣ"): "ㅚ", ("ㅜ", "ㅓ"): "ㅝ", ("ㅜ", "ㅔ"): "ㅞ",
                ("ㅜ", "ㅣ"): "ㅟ", ("ㅡ", "ㅣ"): "ㅢ"}
_FINAL_PAIRS = {("ㄱ", "ㅅ"): "ㄳ", ("ㄴ", "ㅈ"): "ㄵ", ("ㄴ", "ㅎ"): "ㄶ", ("ㄹ", "ㄱ"): "ㄺ", ("ㄹ", "ㅁ"): "ㄻ",
                ("ㄹ", "ㅂ"): "ㄼ", ("ㄹ", "ㅅ"): "ㄽ", ("ㄹ", "ㅌ"): "ㄾ", ("ㄹ", "ㅍ"): "ㄿ", ("ㄹ", "ㅎ"): "ㅀ",
                ("ㅂ", "ㅅ"): "ㅄ"}
_SPLIT = {v: list(k) for k, v in list(_VOWEL_PAIRS.items()) + list(_FINAL_PAIRS.items())}


def jamo_seq(text):
    """글을 글쇠 하나에 나오는 글자들로 나눈다(한글 글자 → 닿소리·홀소리, 겹홀소리·겹받침은 둘로). 그 밖의 글자는 그대로."""
    out = []
    for ch in str(text or ""):
        n = ord(ch) - 0xAC00
        if 0 <= n < 11172:
            parts = [_INITIAL[n // 588], _MEDIAL[(n % 588) // 28]] + ([_FINAL[n % 28]] if n % 28 else [])
        else:
            parts = [ch]
        for x in parts:
            out.extend(_SPLIT.get(x, [x]))
    return out


def compose(chars):
    """두벌식 입력기: 글쇠에서 나온 글자들을 차례로 모아 글로 만든다."""
    out, cur = [], [None, None, None]          # 지금 모으는 글자 [첫소리, 가운뎃소리, 받침]

    def flush():
        l, v, f = cur
        if l and v:
            out.append(chr(0xAC00 + (_INITIAL.index(l) * 21 + _MEDIAL.index(v)) * 28 + _FINAL.index(f or "")))
        else:
            out.extend(x for x in (l, v) if x)
        cur[:] = [None, None, None]

    for c in chars:
        if c in _MEDIAL:
            l, v, f = cur
            if f:
                pair = _SPLIT.get(f)
                if pair:
                    cur[2] = pair[0]
                    flush()
                    cur[:] = [pair[1], c, None]
                else:
                    cur[2] = None
                    flush()
                    cur[:] = [f, c, None]
            elif v and (v, c) in _VOWEL_PAIRS:
                cur[1] = _VOWEL_PAIRS[(v, c)]
            elif l and not v:
                cur[1] = c
            else:
                flush()
                cur[:] = [None, c, None]
        elif c in _INITIAL or c in _FINAL:
            l, v, f = cur
            if l and v and not f and c in _FINAL:
                cur[2] = c
            elif l and v and f and (f, c) in _FINAL_PAIRS:
                cur[2] = _FINAL_PAIRS[(f, c)]
            else:
                flush()
                if c in _INITIAL:
                    cur[0] = c
                else:
                    out.extend(_SPLIT.get(c, [c]))
        else:
            flush()
            out.append(c)
    flush()
    return "".join(out)
EDITORS = ("메모장.exe",)           # 켜면 글을 쓸 수 있는 빈 창이 뜨는 프로그램
NEW_NOTE = "제목 없음"              # 새 메모장 창의 이름(윈도우 메모장처럼)
ICON_KINDS = ("home", "folder")     # 이 화면의 이름은 아이콘: 한 번 누르면 골라지고 두 번 누르면 열린다(윈도우 기본처럼)
BROWSER_KINDS = ("web", "page", "results")   # 브라우저 창 화면(여기서 찾기 = 웹 검색)
TEXT_EXT = (".txt", ".md", ".py", ".csv", ".json", ".log", ".ini", ".html")


def in_dict(screen):
    """지금 앞 창이 집 PC의 사전 프로그램인가(첫 화면·찾은 것·뜻풀이·못 찾음). 사전 창에서 찾기 = 사전에서 찾기."""
    kind = getattr(screen, "kind", None)
    src = str(getattr(screen, "source", None) or "")
    return (kind in ("dict", "results", "error") and src == "dict") or (kind == "page" and src.startswith("sim:"))


def in_browser(screen):
    """지금 앞 창이 브라우저인가(웹 검색이 실패한 화면·없는 페이지 화면도 브라우저 안). 집 사전 창은 브라우저가 아님."""
    if in_dict(screen):
        return False
    kind = getattr(screen, "kind", None)
    return kind in BROWSER_KINDS or (kind == "error" and getattr(screen, "source", None) in ("search", None))


def start_match(files, query):
    """시작 검색(윈도우 키 → 이름 → Enter)에 바로 열리는 것: 이름이 딱 맞는 프로그램 → 파일 → 폴더. 없으면 None.
    ("file", 경로) 또는 ("folder", 경로)."""
    if files is None or not query or not hasattr(files, "find"):
        return None
    try:
        found = files.find(query, limit=10)
    except Exception:
        found = []
    hits = [p for p in found if p.split("/")[-1] == query or p.split("/")[-1].rsplit(".", 1)[0] == query]
    progs = [p for p in hits if files.is_program(p)]
    if progs:
        return ("file", progs[0])
    full = [p for p in hits if p.split("/")[-1] == query]
    if full or hits:
        return ("file", (full or hits)[0])
    if "/" not in query and files.list(query) is not None:
        return ("folder", query)
    return None


class SimFiles:
    """시뮬레이션 파일: 사전 분류별 폴더, 단어별 파일(내용=뜻풀이), 프로그램 몇 개."""
    kind = "simulation"

    def __init__(self, entries):
        self.tree = {"": []}
        self.files = {}
        for e in entries:
            cat = (e.get("category") or "기타").split(">")[-1].strip() or "기타"
            folder = cat
            if folder not in self.tree:
                self.tree[folder] = []
                self.tree[""].append(folder)
            name = e["word"] + ".txt"
            self.tree[folder].append(name)
            self.files[folder + "/" + name] = e.get("definition") or ""
        self.tree["프로그램"] = ["메모장.exe", "사전.exe", "시계.exe", "주사위.exe"]
        self.tree[""].append("프로그램")
        self.programs = {"프로그램/메모장.exe", "프로그램/사전.exe", "프로그램/시계.exe", "프로그램/주사위.exe"}
        self.desktop = ["프로그램/메모장.exe", "프로그램/시계.exe"]   # 바탕화면 바로가기가 있는 것(사람 PC처럼 몇 개만)

    def list(self, path):
        return self.tree.get(path)

    def read(self, path):
        if path in self.programs:          # 진짜 파일처럼: 프로그램도 열 수는 있다(글은 아님)
            return ""                       # 글이 아닌 파일: 읽을 내용 없음(안내 문구를 뜻으로 배우지 않게)
        return self.files.get(path)

    def is_program(self, path):
        return path in self.programs

    def move(self, path, folder):
        """파일 하나를 다른 폴더로 옮긴다(누군가 정리함). 새 경로, 못 옮기면 None."""
        if path not in self.files or folder not in self.tree or folder in ("", "프로그램"):
            return None
        old, name = path.rsplit("/", 1)
        if old == folder:
            return None
        self.tree[old].remove(name)
        self.tree[folder].append(name)
        new = folder + "/" + name
        self.files[new] = self.files.pop(path)
        return new

    def find(self, query, limit=3):
        """컴퓨터 검색처럼: 이름에 그 말이 든 파일·프로그램(경로)."""
        names = sorted(set(self.files) | self.programs)
        exact = [p for p in names if p.split("/")[-1].rsplit(".", 1)[0] == query]
        part = [p for p in names if p not in exact and query in p.split("/")[-1]]
        return (exact + part)[:limit]

    def run(self, path, tick, rng):
        if path.endswith("시계.exe"):
            return f"지금은 {tick}걸음째"
        if path.endswith("주사위.exe"):
            return f"주사위 {rng.randint(1, 6)}"
        return None


class RealFiles:
    """진짜 파일: config.ALLOWED_FOLDERS 안만 본다(읽기만). 프로그램은 ALLOWED_PROGRAMS만."""
    kind = "files"

    def __init__(self, roots, programs=(), max_bytes=20000):
        import os
        self.os = os
        # realpath: 바로가기(심볼릭 링크)를 따라간 진짜 위치로 비교한다(허락한 폴더 밖으로 못 나가게)
        self.roots = {os.path.basename(os.path.normpath(r)) or r: os.path.realpath(r)
                      for r in roots if os.path.isdir(r)}
        self.programs = {os.path.realpath(p) for p in programs}
        self.max_bytes = max_bytes

    def _abs(self, path):
        os = self.os
        if not path:
            return None
        root, _, rest = path.partition("/")
        base = self.roots.get(root)
        if base is None:
            return None
        full = os.path.realpath(os.path.join(base, rest)) if rest else base
        if os.path.commonpath([full, base]) != base:      # 허락한 폴더 밖은 못 본다
            return None
        return full

    def list(self, path):
        if path == "":
            return sorted(self.roots)
        full = self._abs(path)
        if full is None or not self.os.path.isdir(full):
            return None
        try:
            return sorted(self.os.listdir(full))[:200]
        except OSError:
            return None

    def read(self, path):
        full = self._abs(path)
        if full is None or not self.os.path.isfile(full):
            return None
        if not full.lower().endswith(TEXT_EXT):
            return ""                       # 글이 아닌 파일: 읽을 내용 없음(안내 문구를 뜻으로 배우지 않게)
        try:
            with open(full, "r", encoding="utf-8", errors="replace") as f:
                return f.read(self.max_bytes)
        except OSError as e:
            return f"(못 엶: {type(e).__name__})"

    def is_program(self, path):
        full = self._abs(path)
        return full is not None and full in self.programs

    def find(self, query, limit=3, max_seen=3000):
        """허락한 폴더 안에서만, 이름에 그 말이 든 파일(목록만 본다. 읽거나 바꾸지 않음)."""
        os = self.os
        exact, part, seen = [], [], 0
        for root_name, base in sorted(self.roots.items()):
            for dirpath, dirnames, filenames in os.walk(base):
                dirnames.sort()
                if dirpath[len(base):].count(os.sep) >= 4:
                    dirnames[:] = []
                for fn in sorted(filenames):
                    seen += 1
                    if seen > max_seen:
                        return (exact + part)[:limit]
                    if query in fn:
                        rel = os.path.relpath(os.path.join(dirpath, fn), base).replace(os.sep, "/")
                        path = f"{root_name}/{rel}"
                        (exact if fn.rsplit(".", 1)[0] == query else part).append(path)
        return (exact + part)[:limit]

    def run(self, path, tick, rng):
        import subprocess
        full = self._abs(path)
        if full is None or full not in self.programs:
            return None
        try:
            r = subprocess.run([full], capture_output=True, text=True, timeout=10)
            return (r.stdout or r.stderr or "(출력 없음)")[:2000]
        except Exception as e:
            return f"(실행 못 함: {type(e).__name__})"


# ───────────────────────── 사람 ─────────────────────────
def _batchim(word):
    last = (word or " ")[-1]
    return ("가" <= last <= "힣") and (ord(last) - 0xAC00) % 28 != 0


def _josa(word, pair):
    a, b = pair
    return word + (a if _batchim(word) else b)


# 사람이 쓰는 말투(세상 쪽). 아기는 이 목록을 모른다 — 들으면서 배운다.
REQUEST_SAYINGS = [lambda x: f"{x} 찾아줘", lambda x: f"{x} 좀 보여줘",
                   lambda x: f"{x} 어디 있어?", lambda x: f"{x} 페이지 열어줘"]
QUESTION_SAYINGS = [lambda x: f"{_josa(x, ('이', '가'))} 뭐야?", lambda x: f"{_josa(x, ('은', '는'))} 뭐야?",
                    lambda x: f"{x} 알아?", lambda x: f"{x}에 대해 말해줘"]
MENTION_SAYINGS = [lambda x: f"{x} 봤어", lambda x: f"{x} 좋다", lambda x: f"{x} 얘기 들었어"]
# 아기가 건 말을 받아 주는 말(세상 쪽, 다시 짜기 ③ 2026-12-14). 아기는 이 목록을 모른다.
REPLY_SAYINGS = [lambda x: f"응, {x}", lambda x: f"{x}?", lambda x: f"그래, {x}"]
# 이야기하던 그것을 아기가 찾아 보였을 때 받아 주는 말(③ — 아기가 하면 곧바로 말로 받기). 아기는 이 목록을 모른다.
FOUND_SAYINGS = [lambda x: f"{x} 찾았네", lambda x: f"그래, {x}", lambda x: f"응, 그게 {x}"]
# 아기가 보고 있는 것·새로 연 것·고른 것에 이름 붙여 주는 말(③ 같이 보기 — Tomasello & Farrar 1986). 아기는 이 목록을 모른다.
LABEL_SAYINGS = [lambda x: _josa(x, ("이네", "네")), lambda x: "이건 " + _josa(x, ("이야", "야")), lambda x: f"{x} 있다"]
# 시키는 말(다시 짜기 ④, 재설계안 3-1 보호자 8): 아기가 지금 보고 있는 것만. 가리키며 말하기(손짓+말) → 손짓 없이 한 단계 →
# 두 단계. 아기는 이 목록을 모른다. how: open(폴더·파일 아이콘) · start(프로그램 아이콘) · press(사전 창의 낱말)
POINT_SAYINGS = {"open": [lambda x: "이거 열어 봐", lambda x: f"{x} 열어 봐"],
                 "start": [lambda x: "이거 켜 봐", lambda x: f"{x} 켜 봐"],
                 "press": [lambda x: "이거 눌러 봐", lambda x: f"{x} 눌러 봐"]}
ASK_SAYINGS = {"open": [lambda x: f"{x} 열어 봐", lambda x: f"{x} 열어 줄래?"],
               "start": [lambda x: f"{x} 켜 봐", lambda x: f"{x} 켜 줄래?"],
               "press": [lambda x: f"{x} 눌러 봐", lambda x: f"{x} 눌러 줄래?"]}
TWO_STEP_SAYINGS = [lambda a, b: f"{a} 열고 {b} 열어 봐", lambda a, b: f"{a} 들어가서 {b} 열어 줄래?"]
FILE_SAYINGS = [lambda x: f"{x} 파일 열어줘", lambda x: f"{x} 파일 좀 보여줘"]
RUN_SAYINGS = [lambda x: f"{x} 실행해줘", lambda x: f"{x} 켜줘"]
WRITE_SAYINGS = [lambda x: f"{x} 적어 줘", lambda x: f"메모장에 {x} 써 줘", lambda x: f"{x} 메모해 줘"]
# 해 달라는 말의 끝('켜 줄래?'·'눌러 볼래?'·'열어 줘'·'켜 봐' — 물음꼴이어도 뭘 알려 달라는 말이 아님). 사람 쪽 사정, 아기는 모른다.
REQUEST_ENDS = ("줄래", "볼래", "줘", "봐")


def _understands_question(text, word):
    """아기의 질문을 알아듣나: 그 단어가 들어 있고, 사람이 쓰는 묻는 말투가 있으면. 해 달라는 말을 물음꼴로 한 것('사전 켜
    줄래?')은 알려 달라는 물음으로 듣지 않는다(진행기록 132 — 그 전엔 '?'만 있으면 뜻을 알려 줌).
    (사람 쪽 사정. 아기는 이 규칙을 모르고, 대답이 오는지로 배운다)"""
    text = text or ""
    if not word or word not in text:
        return False
    if any(q in text for q in ("뭐야", "뭐", "알아", "말해", "왜")):
        return True
    toks = split_words(text.rstrip(" ?？"))
    if toks and toks[-1] != word and toks[-1].endswith(REQUEST_ENDS):
        return False
    return "?" in text


# 까닭을 묻는 말투(세상 쪽). 뜻풀이에 까닭이 들어 있는 말에 대해서만 묻는다.
WHY_SAYINGS = [lambda x: f"{_josa(x, ('은', '는'))} 왜 그래?", lambda x: f"{x} 왜 그런 거야?", lambda x: f"왜 {x}야?"]
REASON_MARKS = ("때문", "위해", "해서", "므로", "인해", "라서", "니까")
# 부탁이 이뤄졌다고 사람이 느끼는 화면(세상 쪽 사정 — 아기는 겪어서 배운다)
SATISFIED_BY = {"request": "page", "file_request": "file", "run_request": "output",
                "write_request": "file",        # 적어 달라는 부탁: 메모장 창에 그 말을 아기가 쳐 넣었을 때
                "folder_request": "folder"}     # 폴더 열어 달라는 부탁(④ 보이는 폴더)
# 도와주는 말(귀띔): 아기가 부탁을 못 하고 헤매면 지금 화면에서 다음에 할 것 하나를 말해 준다
HINT_SAYINGS = {"follow": [lambda x: f"{x} 눌러 봐", lambda x: f"{x} 눌러 볼래?"],
                "search": [lambda x: f"{x} 찾아봐", lambda x: f"{x} 검색해 봐"],
                "run": [lambda x: f"{x} 실행해 봐", lambda x: f"{x} 켜 봐"],              # 프로그램 아이콘
                "open": [lambda x: f"{x} 열어 봐", lambda x: f"{x} 두 번 눌러 봐"],       # 폴더·파일·사전 아이콘
                "home": [lambda x: "바탕화면으로 가 봐", lambda x: "처음 화면으로 가 봐"],
                "read": [lambda x: "아래로 내려 봐", lambda x: "더 내려 봐"],
                "type": [lambda x: f"{x} 쳐 봐", lambda x: f"{x} 써 봐"]}
GOOD_SAYINGS = ["고마워", "맞아", "잘했어", "그래 그거야"]
BAD_SAYINGS = ["아니야", "그거 말고", "됐어"]


class SimPerson:
    """여러 말투로 말한다. 속뜻(부탁/질문/그냥 말)은 아기에게 보이지 않는다.
    아기가 한 것에 따라 목소리로 좋음/아님을 보인다(타고난 신호처럼)."""
    kind = "simulation"
    PATIENCE = 30            # 찾아 달라는 부탁: 찾는 데는 시간이 걸린다
    QUESTION_PATIENCE = 8    # 물어본 것: 대답은 바로 나와야 한다(오래 안 기다림)
    # 도와주기(사람 쪽 사정 — Wood·Bruner·Ross 1976의 '못 하면 더 돕고, 해내면 덜 돕기'). 아기는 이 규칙을 모른다.
    HINT_AFTER = 8           # 부탁하고 이만큼 지나도 못 하면 귀띔
    HINT_GAP = 3             # 귀띔한 걸 했는데 아직이면 이만큼 뒤에 다음 귀띔
    HELP_FADE = 0.6          # 귀띔 없이 해내면 다음엔 도울 마음을 이만큼으로
    HELP_FADE_HINTED = 0.9   # 귀띔 받고 해내면 조금만 줄임
    HELP_MORE = 0.3          # 못 해내면 이만큼 더 도움
    # 사람이 스스로 무언가를 찾다가 헤매기(사람 쪽 사정 — 아기는 사람이 치고 누른 것만 본다)
    SEEK_RATE = 0.03         # 부탁이 없을 때 걸음마다 이 확률로 무언가를 찾기 시작
    SEEK_PATIENCE = 14       # 이만큼 못 찾으면 그만둠
    SEEK_SELF_FIND = 0.08    # 여섯 번 넘게 해 본 뒤엔 걸음마다 이 확률로 스스로 찾아냄
    AWAY_RATE = 0.01         # 할 일이 없을 때 걸음마다 이 확률로 잠깐 자리를 비움
    AWAY_STEPS = 12          # 이만큼 있다가 돌아옴
    # 아기가 '몰라'라고 하면(사용자가 정함 2026-12-08): 할 일 부탁이면 사람이 직접 해 보이고(아기는 보고 배움), 물음이면 가끔
    # '같이 찾아보자' 하고 찾아서 그 글을 보여 주며 알려 준다(모르면 찾아본다를 보고 배우게 — 자라면 스스로 찾게).
    DEMO_QUESTION_RATE = 0.3  # 물음에 '몰라'일 때 같이 찾아보는 비율(나머지는 바로 알려 줌) — 정해 둔 값
    # 주고받기(다시 짜기 ③, 설계안 3-1): 아기가 먼저 말을 걸어도 바로 말로 받는다(알아들을 낱말이 있으면 그 말로 받고
    # 이어서 기다림, 없으면 되묻기). 물음·왜에 대답이 오면 맞아/아니야로 끝내지 않고 그 뜻을 말해 주고 이어서 기다린다.
    # (바로 받기 — Goldstein 2003·Gratier 2015·Zhang 2024, 되묻기 — Dingemanse 2013) 사람 쪽 사정, 아기는 모른다.
    REPAIR = "뭐라고?"
    # 되묻기 고침(2026-12-17, 진행기록 128): 되묻는 꼴에는 열린 것('뭐라고?'·'응?')과 사람이 한 말의 일부를 되풀이한 것
    # ('처음?' ← '처음 화면으로 가 봐')이 있고, 그러면 처음 말한 쪽이 다시 말해 준다(Schegloff·Jefferson·Sacks 1977,
    # Dingemanse·Blythe·Dirksmeyer 2014 — 일부 되풀이엔 확인하거나 덧붙여 말함). 그래서 아기가 사람이 방금 한 말을 되물으면
    # 그 말을 한 번 다시 해 주고('뭐라고?'엔 그대로, '처음?'엔 '응, 처음 화면으로 가 봐'), 사람의
    # '뭐라고?'도 한 번만 한다 — 되묻거나 다시 말해 준 뒤에도 못 알아들으면 또 묻지 않고 기다린다(물음 기다릴 때 '한 번
    # 되묻고 기다림'과 같게). 씨앗 21에서 아기 '뭐라고?' ↔ 사람 '뭐라고?'가 1677번 돌고 그동안 부탁이 안 끝났다.
    OPEN_REPAIRS = ("응?", "뭐?", "어?")      # 아기의 열린 되묻기('뭐라고'로 시작하는 말도)
    SAID_MEMORY = 3          # 사람이 '방금' 한 말: 몇 걸음 안에 한 말까지 — 정해 둔 값(이야기 뒤 기다림 MENTION_WAIT 3과 같게)
    # 같이 보기(③ 뒷부분, 보호자 1·2·6): 먼저 말을 꺼낼 때(그냥 말·물음) 아기가 보고 있는 것으로 할 비율, 할 일이 없을 때
    # 아기가 새로 연 것·고른 것에 이름을 붙여 주는 비율 — 둘 다 정해 둔 값(연구는 '보는 것에 대해 말한다'까지, 비율은 없음)
    FOLLOW_IN = 0.8
    # 이름 붙여 주거나 아기 말을 받아 준 뒤(이야기 — mention) 아기 차례를 기다리는 걸음: 주고받기가 끊기는 쉼과 같게 —
    # 연구는 2~3초 안에 받으면 이어진 것(Zhang 외 2024 2초, Gratier 외 2015 3초), 시뮬은 ③ 받아 줌·⑧ 셈과 같은 짝으로
    # 2걸음 넘게 쉬면 끝(3걸음째 그만 기다림). 전에는 12걸음(정해 둔 값)을 기다려서, 아기가 자주 말을 걸면 사람이 늘
    # 기다리는 중이라 먼저 가리키며 시키는 일(④)이 230걸음 넘어서야 처음 나왔다(⑧ 재 보니 — 2026-12-15).
    MENTION_WAIT = 3
    # 기다림이 끝난 뒤에도 그 이야기는 한동안 기억해서, 아기가 그걸 찾아 보이면 알아봐 준다(③ 'X 찾았네'). 옛 12걸음.
    TOPIC_MEMORY = 12
    LABEL_RATE = 0.3
    # 시키는 말(다시 짜기 ④ — CDC 이정표: 15개월 손짓+말, 18개월 손짓 없이 한 단계, 30개월 두 단계). 사람은 아기가 해낸 만큼
    # 다음 단계로 올린다(아기 나이 시계가 아니라 사람이 본 것으로 — 사람 쪽 사정). 시키는 건 아기가 지금 보고 있는 것만.
    ASK_LEVEL_UP = 3       # 이 단계 부탁을 귀띔·해 보임 없이 이만큼 해내면 다음 단계 — 정해 둔 값
    ASK_LEVEL_DOWN = 3     # 잇달아 이만큼 못 하면 한 단계 쉽게 — 정해 둔 값
    # 낱말마다 아기 수준에 맞춰 말하기(고를 것 3 — Leung·Tunkel·Yurovsky 2021, Psychological Science 32(7): 24~29개월
    # 41명, 부모가 아이가 안다고 믿는 동물은 짧게 부르고 모른다고 믿는 동물은 더 길게(꾸밈말·견줌을 붙여) 부름. 이름은 거의
    # 늘 말함(94%). 안다고 믿은 걸 아이가 잘못 고르면 다음에 그걸 부를 때 더 길게. 모른다고 믿은 걸 아이가 맞게 골라도 믿음은
    # 안 바꿈). 사람 쪽 사정 — 아기는 모른다. 사람이 '안다'고 믿는 건 아기가 그 낱말을 스스로 말하거나 쳐 넣은 걸 볼 때.
    # 묻는 말('배?'·'배는 뭐야?')에 든 낱말은 안다고 안 믿는다 — 물어본 건 모른다는 표시(2026-12-15, 진행기록 126).
    # 시키는 말(④)에만 씀 — 연구가 '고르라고 부르는 말'을 본 것이라서. 꾸밈말에 넣을 뜻풀이 낱말 수는 정해 둔 값.
    DESCRIBE_WORDS = 8
    # 묻는 말: '?'로 끝나거나 끝이 물음말 — 재는 셈(round142_tests/talk_measure.is_question)과 같은 기준
    ASK_ENDS = ("누가", "누구", "뭐", "무엇", "어디", "왜")
    ENDINGS = ("이야", "야", "요", "네", "지")    # 사람이 아기 말을 알아들을 때 떼어 보는 끝(사람 쪽 사정)

    def __init__(self, source, rng, talk_rate=0.2, wrong_rate=0.1, unknown_rate=0.1):
        self.source, self.rng = source, rng
        self.talk_rate, self.wrong_rate, self.unknown_rate = talk_rate, wrong_rate, unknown_rate
        self.pending = None           # {"intent", "word", "age"} — 아기는 못 본다
        self.files = None             # 세상에 파일이 있으면 파일·프로그램도 부탁한다
        self.waiting_for = None       # 채팅으로 진짜 사람이 부탁한 것(호환)
        self._heard = None
        self.help = {}                # 부탁 종류 -> 도울 마음(0~1, 처음엔 1)
        self.hint_log = []            # [부탁 종류, 귀띔 수, 해냄, 아기가 도와 달라고 한 수] — 재는 데만 씀(아기는 못 봄)
        self.seeking = None           # 사람이 스스로 찾고 있는 것 {"word", "tries", "typos"}
        self.seek_log = []            # [찾던 것, 해 본 수, 어떻게 끝났나] — 재는 데만 씀
        # 이 일만 쓰는 주사위(세상 주사위를 안 건드림). 씨앗은 주사위 상태의 숫자들로만 만든다 — 상태 끝의 None은
        # hash가 파이썬 판마다 달라서(3.12부터 바뀜) 같은 씨앗이라도 판마다 세상이 다르게 움직였다
        _st = rng.getstate()[1]
        self._seek_rng = random.Random(hash(_st))
        self._away_rng = random.Random(hash(_st) ^ 0x2F2F)   # 자리 비우기만 쓰는 주사위
        self._talk_rng = random.Random(hash(_st) ^ 0x5A5A)   # 아기 말을 받아 주는 말 고르기만 쓰는 주사위
        self.saw_baby = None          # 세상이 걸음마다 넣어 줌: 아기가 방금 한 것 {"action", "effect", "selected"}(사람이 봄)
        self._last_selected = None
        self.ask_level = 1            # 시키는 단계(1 가리키며·2 한 단계·3 두 단계) — 사람이 아기를 보고 맞춤
        self.seen_written = set()     # 아기가 메모장에 제대로 쳐 넣은 낱말(사람이 봄) — '적어 줘'는 이걸 본 뒤에(⑤)
        self.level_wins = 0
        self.level_fails = 0
        self.level_log = []           # [단계, 해냄, 귀띔 수, 해 보임] — 재는 데만 씀(아기는 못 봄)
        self.knows = set()            # 아기가 안다고 사람이 믿는 낱말(아기가 말하거나 쳐 넣은 걸 봄 — 틀릴 수 있음)
        self.ref_log = []             # [낱말, 안다고 믿었나, 덧붙인 꾸밈말 있나] — 재는 데만 씀(아기는 못 봄)
        self.away = 0                 # 자리를 비운 동안 남은 걸음
        self.beliefs = None           # 사람이 아는 파일 자리 {이름(확장자 뺌): 폴더} — 사람이 본 대로(틀릴 수 있음)
        self.demoing = None           # 사람이 직접 해 보이는 중인 부탁(아기 손 대신 사람 손으로 화면을 움직임)

    # 아기가 낱말에 붙은 끝까지 한 낱말로 들어 말하면('사전이?'·'사전이야?') 사람은 무슨 말인지 알아듣고, 맞는 꼴로 되짚어
    # 확인하며 대답한다('사전? …'). 부모는 아이가 뜻한 걸 자주 확인하고 틀린 말을 맞는 꼴로 고쳐 말해 주며, 아이는 그 다른
    # 꼴에서 고쳐 준 걸 알아챔(Chouinard·Clark 2003 — 초록만 읽음, 진행기록 133). 그 전엔 '몰라'라서 씨앗 3 아기가 '사전이?'를
    # 121번 물었다. 끝은 조사와 사람이 아기에게 쓰는 '~이야'·'~이네'. (사람 쪽 사정, 아기는 모른다)
    MEANT_ENDS = tuple(sorted(set(_JOSA) | {"이야", "야", "이네", "네"}, key=len, reverse=True))

    def meant_word(self, word):
        """아기가 말한 낱말이 뜻하는 표제어: 표제어면 그대로, 아니면 끝 하나를 떼어 맞춰 봄(없으면 None)."""
        vocab = self.source.vocab
        if not word or word in vocab:
            return word or None
        for j in self.MEANT_ENDS:
            if word.endswith(j) and len(word) > len(j) and word[: -len(j)] in vocab:
                return word[: -len(j)]
        return None

    def answer(self, word):
        """'묻기'(ask) 행동에 대한 대답. 가끔 모름·틀림. 끝까지 붙여 말한 낱말은 맞는 꼴로 되짚어 대답(위 meant_word)."""
        titles = self.source.titles()
        r = self.rng.random()
        meant = self.meant_word(word)
        if not meant or r < self.unknown_rate or not titles:
            return {"type": "answer", "word": word, "text": "몰라", "truth": None}
        if r < self.unknown_rate + self.wrong_rate:
            other = self.rng.choice(titles)
            page = self.source.page(other)
            return {"type": "answer", "word": word, "text": page["text"], "truth": False}
        page = self.source.page(meant)
        text = page["text"] if page else "몰라"
        if page and meant != word:
            text = f"{meant}? {text}"
        return {"type": "answer", "word": word, "text": text, "truth": True if page else None}

    def hear(self, text):
        """아기가 한 말을 듣는다(다음 걸음에 반응)."""
        self._heard = text

    def understands(self, text, word):
        """아기의 질문을 알아듣나(_understands_question)."""
        return _understands_question(text, word)

    def reason_of(self, word):
        """그 말의 뜻풀이 중 까닭이 든 문장(없으면 None)."""
        page = self.source.page(word) if word else None
        if not page:
            return None
        for sent in re.split(r"(?<=[.!?])\s+|\n", page["text"]):
            if any(m in sent for m in REASON_MARKS):
                return sent.strip()
        return None

    def answer_to(self, text, word):
        """아기가 한 말 그대로에 대답: '왜'로 물으면 까닭만, 아니면 보통 대답."""
        if "왜" in (text or ""):
            reason = self.reason_of(self.meant_word(word) or word)
            return {"type": "answer", "word": word, "text": reason or "몰라", "truth": True if reason else None,
                    "why": True}
        return self.answer(word)

    JOSA_PAIRS = (("은", "는"), ("이", "가"), ("을", "를"), ("과", "와"))

    def recast(self, said, word):
        """아기가 단어 뒤 끝부분을 틀리게 말하면 맞게 고쳐 다시 말해 준다(어른이 아이 말을 고쳐 주듯).
        (사람 쪽 사정. 아기는 이 규칙을 모르고, 고쳐 준 말을 들으며 배운다)"""
        if not said or not word or not said.startswith(word):
            return None
        rest = said[len(word):]
        for with_b, without_b in self.JOSA_PAIRS:
            for wrong, right in ((with_b, without_b), (without_b, with_b)):
                if rest.startswith(wrong) and _josa(word, (with_b, without_b)) == word + right:
                    return word + right + rest[len(wrong):]
        return None

    def _come_back(self):
        """돌아왔다: 자리를 비운 동안 옮겨진 것은 모른다 — 그중 하나가 필요해서 옛 자리에서 찾기 시작한다."""
        b = self._believe_all()
        wrong = [(stem, folder) for stem, folder in sorted(b.items())
                 if self._actual_folder(stem) not in (None, folder)]
        if wrong and self.seeking is None and self.pending is None:
            stem, folder = self._away_rng.choice(wrong)
            self.seeking = {"word": stem, "tries": 0, "typos": [], "moved": True,
                            "believed": folder, "actual": self._actual_folder(stem)}

    def saw_move(self, stem, to):
        """보는 앞에서 옮겨졌다: 새 자리를 안다."""
        self._believe_all()[stem] = to

    def _told_place(self, said):
        """아기가 '무엇 어디'를 말해 줬다: 내가 아는 자리와 같으면 '알아', 몰랐던 거면 고쳐 알고 고마워한다.
        (사람 쪽 사정 — 아기는 이 규칙을 모르고, 사람의 대답으로 배운다)"""
        b = self._believe_all()
        for stem in sorted(b, key=lambda s: (-len(s), s)):
            if stem not in said:
                continue
            actual = self._actual_folder(stem)
            if not actual or actual not in said.replace(stem, " ", 1):
                continue
            if b[stem] == actual:
                return {"type": "knew", "text": "응 알아"}
            b[stem] = actual
            return {"type": "thanks", "text": "아 그게 거기 있구나, 고마워"}
        return None

    # ── 사람이 스스로 찾다가 헤매기 ──
    def _typo(self, word):
        """한 글자를 잘못 친 말(사람이 헤매는 까닭)."""
        r = self._seek_rng
        i = r.randrange(len(word))
        ch = word[i]
        for _ in range(10):
            new = chr(0xAC00 + r.randrange(11172))
            if new != ch:
                return word[:i] + new + word[i + 1:]
        return word

    def act(self, screen):
        """사람이 자기 일로 무언가를 찾는다(부탁이 없을 때, 사람이 곁에 있을 때만). 이번 걸음에 사람이 친 것·누른 것을 준다."""
        if self.pending is not None or self.talk_rate <= 0:
            return []
        r = self._seek_rng
        sk = self.seeking
        if self.away > 0:
            return []
        if sk is not None and sk.get("moved"):
            sk["tries"] += 1
            if sk["tries"] > self.SEEK_PATIENCE:
                self.seek_log = (self.seek_log + [[sk["word"], sk["tries"], "그만둠(옮겨진 것)"]])[-500:]
                self.seeking = None
                return []
            return [{"do": "click", "as": "follow", "word": sk["believed"]}]   # 있던 자리를 연다(믿는 대로)
        if sk is None:
            if r.random() >= self.SEEK_RATE:
                return []
            pool = [t for t in self.source.titles() if len(t) >= 2 and all("가" <= c <= "힣" for c in t)]
            if self.files is not None:
                pool += [p.split("/")[-1].rsplit(".", 1)[0] for p in sorted(getattr(self.files, "files", {}) or {})]
            pool = [t for t in pool if len(t) >= 2 and all("가" <= c <= "힣" for c in t)]
            if not pool:
                return []
            w = r.choice(sorted(set(pool)))
            sk = self.seeking = {"word": w, "tries": 0, "typos": [self._typo(w) for _ in range(2)]}
        sk["tries"] += 1
        if sk["tries"] > 6 and r.random() < self.SEEK_SELF_FIND:
            self.seek_log = (self.seek_log + [[sk["word"], sk["tries"], "스스로 찾음"]])[-500:]
            self.seeking = None
            return [{"do": "click", "as": "follow", "word": sk["word"]}]
        if sk["tries"] > self.SEEK_PATIENCE:
            self.seek_log = (self.seek_log + [[sk["word"], sk["tries"], "그만둠"]])[-500:]
            self.seeking = None
            return []
        return [{"do": "type", "as": "search", "word": sk["typos"][(sk["tries"] - 1) % len(sk["typos"])]}]

    # ── 도와주기(귀띔) ──
    def _maybe_hint(self, screen, p):
        """헤매면 지금 화면에서 다음에 할 것 하나를 말해 준다. 말한 걸 안 했는데 아직 할 수 있으면 HINT_GAP걸음 기다렸다가
        같은 말을 다시, 화면이 바뀌어 못 하게 됐으면 지금 화면에서 다시 귀띔한다. 잘하게 될수록 덜 돕는다(부탁 종류마다
        도울 마음). (같은 귀띔을 걸음마다 되풀이하던 것을 고침 — ⑧ 재 보니 씨앗 7에서 '바탕화면으로 가 봐'를 15번 잇달아
        했다, 2026-12-15. 기다리는 동안에도 했나는 걸음마다 본다)"""
        h = p.get("hint")
        if h is not None and not h.get("checked"):
            if self._did(screen, h):
                h["checked"] = True
                p["next_hint"] = p["age"] + self.HINT_GAP
                return None
            step = self._next_step(screen, p)
            if step is not None and list(step[:2]) == [h["action"], h["name"]]:
                if p["age"] < h.setdefault("again", p["age"] + self.HINT_GAP):
                    return None                  # 아직 안 했다: 조금 기다린다
                h["times"] += 1
                h["again"] = p["age"] + self.HINT_GAP
                p["hints"] = p.get("hints", 0) + 1
                return {"type": "utter", "text": h["text"]}
            h["checked"] = True
            return self._give_hint(p, step)
        if p["age"] < max(self.HINT_AFTER, p.get("next_hint", 0)):
            return None
        if "helping" not in p:
            p["helping"] = self.rng.random() < self.help.get(p["intent"], 1.0)
        if not p["helping"]:
            return None
        return self._give_hint(p, self._next_step(screen, p))

    def demo_next(self, screen):
        """해 보이는 중이면 이번 걸음에 사람이 할 동작(아기 손 대신): {"as": 동작, "word": 이름}. 아니면 None."""
        p = self.demoing
        if p is None or self.pending is not p:
            self.demoing = None
            return None
        q = p if p["intent"] in SATISFIED_BY else {"word": p["word"], "intent": "request"}   # 물음: 그 글을 연다
        action, name, _kind = self._next_step(screen, q)
        return {"as": action, "word": name, "demo": True}

    def _give_hint(self, p, step):
        if step is None:
            return None
        action, name, kind = step
        say = "open" if action == "run" and kind != "output" else action     # 두 번 누르기: 프로그램은 '켜 봐', 그 밖은 '열어 봐'
        text = self.rng.choice(HINT_SAYINGS[say])(name)
        p["hint"] = {"action": action, "name": name, "kind": kind, "text": text, "times": 1, "checked": False}
        p["hints"] = p.get("hints", 0) + 1
        return {"type": "utter", "text": text}

    def _satisfied(self, screen, p):
        """부탁이 이뤄졌나(사람이 화면을 보고 안다): 그 종류의 화면에 그것이 열렸다. 적어 달라는 부탁은 메모장 창에
        아기가 그 말을 쳐 넣었을 때(이미 있던 글에 그 말이 들어 있는 건 아님)."""
        if p["intent"] == "write_request":
            return screen.kind == "file" and p["word"] in (getattr(screen, "typed", None) or [])
        return screen.kind == SATISFIED_BY[p["intent"]] and screen.title == p["word"]

    def _did(self, screen, h):
        """귀띔한 걸 했나(화면을 보고 안다)."""
        name, act, kind = h["name"], h["action"], h.get("kind", "page")
        if act == "home":
            return screen.kind == "home"
        if act == "read":
            return any(screen.resolve(t) == name for t in screen.visible())     # 내려서 그게 보인다
        if act == "type":
            return screen.kind == "file" and name in (getattr(screen, "typed", None) or [])   # 메모장에 쳐 넣었다
        stem = name.rsplit(".", 1)[0]
        if name in EDITORS or name + ".exe" in EDITORS:
            return screen.kind == "file" and str(getattr(screen, "source", "") or "").startswith("note:")  # 메모장이 켜졌다
        if act == "search" and kind == "results":
            return screen.kind in ("results", "error") and screen.title == name
        opened = (getattr(screen, "targets", None) or {}).get("__path__", (None, None))[1]
        if kind == "file" and opened and "." in name and opened.split("/")[-1] != name:
            return False                  # 같은 이름의 다른 파일을 열었다('시계.exe' 대신 '시계.txt')
        return screen.kind == kind and screen.title in (name, stem)     # 누르거나 찾아서 그것을 열었다·켰다

    def _path_of(self, word, intent):
        if self.files is None:
            return None
        pool = (sorted(getattr(self.files, "programs", ()) or ()) if intent == "run_request"
                else sorted(getattr(self.files, "files", {}) or {}))
        for path in pool:
            if path.split("/")[-1].rsplit(".", 1)[0] == word:
                return path
        return None

    def _right_file(self, path, intent):
        """부탁한 그 파일인가: 실행해 달라면 프로그램, 파일을 열어 달라면 프로그램이 아닌 것. 사전에 '시계'라는 말이 있어
        '시계.txt'(글)와 '시계.exe'(프로그램)가 같은 이름으로 함께 있다 — 사람은 어느 쪽을 바라는지 안다.
        어느 파일인지 모르면(경로가 없으면) 맞는 것으로 친다."""
        if not path or self.files is None or not hasattr(self.files, "is_program"):
            return True
        return bool(self.files.is_program(path)) == (intent == "run_request")

    def _next_step(self, screen, p):
        """사람이 아는 길: 지금 화면에서 부탁한 것 쪽으로 한 걸음(한 번 누르기·두 번 누르기·찾기·바탕화면 중 하나).
        집은 윈도우처럼 움직인다(집_설계안.txt ①): 아이콘은 두 번 눌러야 열리고, 링크는 한 번, 찾기는 브라우저에선 웹 검색,
        그 밖에선 시작 검색(이름이 딱 맞는 프로그램·파일이 바로 열림). 사람은 이걸 안다(아기는 모름).
        전에는 이름 앞부분만 보고 골라서, '시계 켜줘'에 '시계.txt 눌러 봐' 같은 틀린 길을 알려 줬다."""
        word, intent = p["word"], p["intent"]
        targets = getattr(screen, "targets", None) or {}
        names = [n for n in (screen.resolve(t) for t in screen.visible()) if n]
        icons = screen.kind in ICON_KINDS
        dictwin = in_dict(screen)                 # 사전 창에선 '찾기'가 사전에서 찾기(시작 검색이 아님)
        browser = dictwin or in_browser(screen)   # 시작 검색이 안 되는 창
        if intent == "write_request":
            # 적어 달라는 부탁: 메모장 창이면 그 말을 치고, 아니면 메모장을 켠다(바탕화면 바로가기 또는 시작 검색)
            if screen.kind == "file":
                return ("type", word, "file")
            editor = next((n for n in names if n in EDITORS), None)
            if icons and editor:
                return ("run", editor, "file")
            if not browser:
                return ("search", EDITORS[0].rsplit(".", 1)[0], "file")
            return ("home", None, "home")
        if intent == "request":
            # 찾아 달라는 말: 집에선 사전에서 찾는다(집엔 인터넷이 없음 — 2026-12-09). 사전 창이면 거기서 찾고, 아니면
            # 시작 검색(같은 이름의 내 파일·프로그램이 없으면 사전에서 찾은 것이 뜬다)
            if word in names and not icons:
                return ("follow", word, "page")
            if dictwin:
                return ("search", word, "results")
            if start_match(self.files, word) is not None:
                # 시작 검색이면 같은 이름의 내 파일·프로그램이 열린다 — 사전에서 찾으려면 사전을 열어야
                if screen.kind == "home" and DICT_PROGRAM in names:
                    return ("run", DICT_PROGRAM, "dict")
                return ("home", None, "home")
            return ("search", word, "results")     # 내 PC에 같은 이름이 없으면 시작 검색이 사전에서 찾은 것으로 이어짐
        want = {"run_request": "output", "folder_request": "folder"}.get(intent, "file")
        for n in names:
            kind, path = (tuple(targets.get(n) or ("page",)) + (None,))[:2]
            if icons and intent == "folder_request" and kind == "folder" and n == word:
                return ("run", n, "folder")        # 열어 달란 폴더가 보인다(④)
            if (icons and intent != "folder_request" and kind == "file" and n.rsplit(".", 1)[0] == word
                    and self._right_file(path, intent)):
                return ("run", n, want)
        # 보이는 것으로 시킨 부탁(④)은 사람이 그 자리를 안다(p["path"]), 아니면 사람이 아는 파일 자리에서
        path = p.get("path") if p.get("path") is not None else self._path_of(word, intent)
        if intent == "folder_request":
            if not path:                           # 맨 위 내파일인데 안 보임(다른 화면) / 자리를 모름
                return ("home", None, "home") if screen.kind != "home" else None
        elif path and not browser and start_match(self.files, word) == ("file", path):
            return ("search", word, want)          # 시작 검색으로 바로 열린다·켜진다
        if path:
            if screen.kind == "home" and FILES_LINK in names:
                return ("run", FILES_LINK, "folder")
            src = screen.source or ""
            if screen.kind == "folder" and src.startswith("files:"):
                cur = src.split(":", 1)[1]
                parts = path.split("/")
                have = cur.split("/") if cur else []
                if parts[:len(have)] == have and len(parts) > len(have):
                    nxt = parts[len(have)]          # 다음에 열 폴더(그 파일이면 위에서 이미 '열어 봐')
                    if nxt in names:
                        return ("run", nxt, "folder")
                    return ("read", nxt, "folder")  # 이 폴더 아래쪽에 있다
            if screen.kind != "home":
                return ("home", None, "home")
        if intent == "folder_request":
            return None                            # 폴더는 시작 검색으로 안 열림 — 길을 모름
        return ("search", word, want)

    @staticmethod
    def _asks_help(said, p):
        """아기가 한 말이 부탁한 그것을 묻는 말투로 되묻는 것인가(그 말이 들어 있고 '?'로 끝남). 사람 쪽 사정 —
        아기는 이 규칙을 모르고, 그렇게 말하면 도와주는지를 겪어서 안다."""
        return bool(said) and p.get("word") in said and said.strip().endswith("?")

    def _end_help(self, p, ok):
        """부탁이 끝났다: 귀띔 없이 해냈으면 다음엔 덜 돕고, 못 했으면 더 돕는다."""
        it, n = p["intent"], p.get("hints", 0)
        h = self.help.get(it, 1.0)
        if ok:
            h *= self.HELP_FADE if n == 0 else self.HELP_FADE_HINTED
        else:
            h = min(1.0, h + self.HELP_MORE)
        self.help[it] = round(h, 3)
        self.hint_log = (self.hint_log + [[it, n, bool(ok), p.get("asked", 0)]])[-1000:]

    # 이야깃거리가 아닌 말(사람이 아는 것): 묻는 말·되묻는 말·대답 말·가리키는 말. 아기가 이걸 따라 해도 '응, 뭐라고'처럼
    # 그걸 이야깃거리로 받지 않는다(⑧ 재 보니 씨앗 7에서 아기 '뭐라고?' ↔ 사람 '응, 뭐라고'가 822번 돌았다 — 2026-12-15)
    NOT_TOPICS = frozenset(("뭐", "뭐라고", "무엇", "누구", "누가", "어디", "언제", "왜", "어떻게", "응", "몰라", "그래",
                            "아니", "이거", "이건", "저거", "그거", "여기", "거기"))

    def _topic_of(self, said, screen):
        """아기 말에서 알아들을 낱말(이야깃거리): 지금 화면에서 눈에 띄는 이름(제목·누를 수 있는 것·아이콘·아기가 친 것)
        먼저, 아니면 사전에 있는 말(토씨 하나 떼어 봄). 글 속 아무 낱말은 아님(전엔 화면 글의 낱말 모두였다).
        사람 쪽 사정 — 아기는 이 규칙을 모른다."""
        names = set()
        salient = [getattr(screen, "title", None) or ""] + sorted(str(x) for x in (getattr(screen, "links", None) or ()))
        if getattr(screen, "kind", None) in ICON_KINDS:
            salient += [str(x) for x in (getattr(screen, "words", None) or [])]
        for t in getattr(screen, "typed", None) or []:
            salient += split_words(t)
        for w in salient:
            w = str(w or "")
            if w:
                names.update((w, w.rsplit(".", 1)[0]))
        names -= self.NOT_TOPICS
        found = None
        for tok in split_words(said):
            for t in (tok,) + tuple(tok[:-len(e)] for e in self.ENDINGS if tok.endswith(e) and len(tok) > len(e)):
                base = strip_josa(t, names)
                if base in names:
                    return base
                base = strip_josa(t, self.source.vocab)
                if found is None and base in self.source.vocab and base not in self.NOT_TOPICS:
                    found = base
        return found

    def _watch_writing(self, screen):
        """아기가 방금 메모장에 친 글을 본다(⑤): 사전에 있는 낱말이 그대로 쳐졌으면 '낱말을 쓸 줄 안다'로 기억."""
        sb = self.saw_baby or {}
        if sb.get("action") != "type" or getattr(screen, "kind", None) != "file":
            return
        native = set(self.source.titles())
        for t in (getattr(screen, "typed", None) or [])[-1:]:
            for w in split_words(t):
                if w in native:
                    self.seen_written.add(w)
                    self.knows.add(w)         # 쳐 넣을 줄 알면 안다고 믿는다(고를 것 3)

    def _in_view(self, screen):
        """아기가 지금 보고 있는 것 중 사람이 이름을 아는 것(한국어 표제어): 화면 제목, 골라 둔 것, 눈이 간 곳의 낱말 순.
        사람 쪽 사정 — 아기는 모른다."""
        native = set(self.source.titles())
        out = []
        sel = (self.saw_baby or {}).get("selected")
        cands = [str(getattr(screen, "title", "") or ""), str(sel or "")]
        try:
            cands += [str(w) for w in screen.visible()]
        except Exception:
            pass
        for w in cands:
            for c in (w, w.rsplit(".", 1)[0], strip_josa(w, native)):
                if c and c in native and c not in out:
                    out.append(c)
                    break
        return out

    def _is_asking(self, said):
        """아기 말이 묻는 말인가: '?'로 끝나거나 끝 낱말이 누가·누구·뭐·무엇·어디·왜로 시작('배는 뭐야')."""
        t = str(said or "").strip()
        toks = split_words(t)
        return t.endswith("?") or bool(toks and toks[-1].startswith(self.ASK_ENDS))

    def _note_said(self, said):
        """아기가 스스로 한 말에 든 낱말은 '안다'고 믿는다(고를 것 3 — 사람 쪽 사정, 틀릴 수 있음).
        묻는 말('배?'·'배는 뭐야?')이면 안 믿는다 — 물어본 건 모른다는 표시(진행기록 126). 전에 믿던 건 그대로 둔다."""
        if self._is_asking(said):
            return
        native = set(self.source.titles())
        for t in split_words(said or ""):
            if t in self.NOT_TOPICS:
                continue
            self.knows.add(t)
            base = strip_josa(t, native)
            if base:
                self.knows.add(base)

    def _describe(self, word, how, intent=None):
        """모른다고 믿는 낱말에 붙이는 꾸밈말 한 마디(고를 것 3): 사전 낱말은 뜻풀이 앞부분, 아이콘은 무엇인지(폴더·글·프로그램)."""
        if how == "press":
            page = self.source.page(word)
            if not page:
                return None
            first = re.split(r"(?<=[.!?])\s+|\n", str(page.get("text") or "").strip())[0]
            ws = split_words(first)[:self.DESCRIBE_WORDS]
            return f"{_josa(word, ('은', '는'))} {' '.join(ws)}" if ws else None
        kind = {"folder_request": "폴더", "file_request": "글", "run_request": "프로그램"}.get(intent)
        return f"{_josa(word, ('은', '는'))} {_josa(kind, ('이야', '야'))}" if kind else None

    def _fit_to_baby(self, p, ev, how):
        """시키는 말을 그 낱말을 아기가 아는지(사람 믿음)에 맞춘다: 안다고 믿으면 그대로(짧게), 모른다고 믿으면 꾸밈말을 붙임."""
        w = p.get("word")
        known = w in self.knows
        desc = None if known else self._describe(w, how, p.get("intent"))
        if desc:
            ev = dict(ev, text=f"{ev['text']}, {desc}" if not ev["text"].endswith(("?", "!")) else f"{ev['text']} {desc}")
            p["described"] = True
        self.ref_log = (self.ref_log + [[w, known, bool(desc)]])[-1000:]
        return p, ev

    def _label_target(self, screen):
        """아기가 방금 새로 연 것(그 화면 이름)이나 새로 고른 것(아이콘)이 사람이 아는 이름이면 그 이름. 아니면 None."""
        sb = self.saw_baby or {}
        sel = sb.get("selected")
        picked = sel is not None and sel != self._last_selected
        self._last_selected = sel
        native = set(self.source.titles())
        if sb.get("effect") == "new" and getattr(screen, "kind", None) in ("page", "file", "folder"):
            t = str(getattr(screen, "title", "") or "")
            for c in (t, t.rsplit(".", 1)[0]):
                if c in native:
                    return c
        if picked:
            for c in (str(sel), str(sel).rsplit(".", 1)[0]):
                if c in native:
                    return c
        return None

    def _is_open_repair(self, said):
        """아기의 열린 되묻기: '응?'·'뭐?'·'어?'이거나 '뭐라고'로 시작."""
        t = str(said or "").strip()
        return t in self.OPEN_REPAIRS or t.startswith("뭐라고")

    def _echo_of_mine(self, said, mine_text):
        """아기 말이 사람이 한 말(mine_text)의 일부를 차례 그대로 되풀이한 것인가. 되묻는 말·대답 말(NOT_TOPICS)은 빼고
        보고, 낱말 끝 조사만 다르면 같은 낱말로 본다('처음?' ← '처음 화면으로 가 봐')."""
        core = [w for w in split_words(said) if w not in self.NOT_TOPICS]
        mine = [w for w in split_words(mine_text) if w not in self.NOT_TOPICS]
        if not core or not mine:
            return False

        def same(a, b):
            if a == b:
                return True
            long_w, short_w = (a, b) if len(a) > len(b) else (b, a)
            return long_w.startswith(short_w) and long_w[len(short_w):] in _JOSA

        rest = iter(mine)
        return all(any(same(c, m) for m in rest) for c in core)

    def _answer_talk(self, said, screen):
        """아기가 건 말에 할 말(위 되묻기 고침) — (할 말 또는 None, 받은 낱말 또는 None). 차례대로:
        아기가 '뭐라고?'처럼 열어 되물음 → 방금 한 말을 다시(한 번만), 아니면 기다림 / 방금 한 말의 일부를 되풀이함 → 그 말을
        다시(한 번만) / 알아들을 낱말이 있음 → 그 말로 받음 / 없음 → '뭐라고?' — 단 방금 되묻거나 다시 말해 줬으면 기다림."""
        ls = getattr(self, "_last_said", None)
        fresh = ls is not None and self._calls - ls["at"] <= self.SAID_MEMORY
        mine = fresh and ls["kind"] == "say"
        if self._is_open_repair(said):
            if mine:
                self._said_kind = "again"
                return ls["text"], None
            return None, None
        if mine and self._echo_of_mine(said, ls["text"]):
            # 일부 되풀이('처음?')엔 맞다고 하며 다시 말해 줌 — 처음 말한 쪽은 확인하거나 덧붙여 말한다(Dingemanse 외 2014)
            self._said_kind = "again"
            return (ls["text"] if ls["text"].startswith("응") else f"응, {ls['text']}"), None
        w = self._topic_of(said, screen)
        if w is not None:
            self._said_kind = "say"
            return self._talk_rng.choice(REPLY_SAYINGS)(w), w
        if fresh and ls["kind"] in ("repair", "again"):
            return None, None
        self._said_kind = "repair"
        return self.REPAIR, None

    def _reply_text(self, said, screen):
        """아기 말을 받아 주는 말 하나(하던 부탁·물음은 그대로 둠) — _answer_talk. 할 말이 없으면 None(기다림)."""
        return self._answer_talk(said, screen)[0]

    def _requestables(self, screen):
        """아기가 지금 보고 있는 화면에서 시킬 수 있는 것(④): [(부탁 종류, 낱말, 화면의 이름, 말 종류, 경로)].
        아이콘 화면: 폴더는 열기, 프로그램은 켜기(사전·메모장은 빼고), 글 파일은 열기. 사전 창: 보이는 낱말 누르기."""
        out = []
        kind = getattr(screen, "kind", None)
        targets = getattr(screen, "targets", None) or {}
        if kind in ICON_KINDS:
            for n in [str(w) for w in (getattr(screen, "words", None) or []) if str(w) != str(screen.title)]:
                tk, path = (tuple(targets.get(n) or ()) + (None, None))[:2]
                if tk == "folder":
                    out.append(("folder_request", n, n, "open", path))
                elif tk == "file" and path and self.files is not None and n not in EDITORS and n != DICT_PROGRAM:
                    stem = n.rsplit(".", 1)[0]
                    if self.files.is_program(path):
                        out.append(("run_request", stem, n, "start", path))
                    elif "." in n and "." + n.rsplit(".", 1)[1] in TEXT_EXT:
                        out.append(("file_request", stem, n, "open", path))
        elif kind in ("dict", "results", "page"):
            native = set(self.source.titles())
            for n in sorted(str(x) for x in (getattr(screen, "links", None) or ())):
                if n in native and n != screen.title:
                    out.append(("request", n, n, "press", None))
        return out

    def _two_steps(self, screen):
        """두 단계로 시킬 거리(④): 보이는 폴더 A와 그 안의 것 B → [(부탁 종류, B 낱말, A, B, B 경로)]."""
        out = []
        if getattr(screen, "kind", None) not in ICON_KINDS or self.files is None:
            return out
        targets = getattr(screen, "targets", None) or {}
        for a in [str(w) for w in (getattr(screen, "words", None) or [])]:
            tk, path = (tuple(targets.get(a) or ()) + (None, None))[:2]
            if tk != "folder" or path is None:
                continue
            for b in self.files.list(path) or []:
                child = f"{path}/{b}" if path else b
                if self.files.list(child) is not None:
                    out.append(("folder_request", b, a, b, child))
                elif b in EDITORS or b == DICT_PROGRAM:
                    continue
                elif self.files.is_program(child):
                    out.append(("run_request", b.rsplit(".", 1)[0], a, b, child))
                elif "." in b and "." + b.rsplit(".", 1)[1] in TEXT_EXT:
                    out.append(("file_request", b.rsplit(".", 1)[0], a, b, child))
        return out

    def _visible_request(self, screen):
        """지금 시킬 말(④): 단계 1은 가리키며(손짓+말), 2는 손짓 없이 한 단계, 3은 두 단계(거리가 없으면 한 단계).
        (부탁, 말) 또는 None(시킬 게 안 보임). 고르는 건 따로 둔 주사위로."""
        rng = self._talk_rng
        if self.ask_level >= 3:
            two = self._two_steps(screen)
            if two:
                intent, word, a, b, path = rng.choice(two)
                say_b = word if intent != "folder_request" else b
                how = {"run_request": "start"}.get(intent, "open")
                return self._fit_to_baby({"intent": intent, "word": word, "age": 0, "level": 3, "path": path, "via": a},
                                         {"type": "utter", "text": rng.choice(TWO_STEP_SAYINGS)(a, say_b)}, how)
        opts = self._requestables(screen)
        if not opts:
            return None
        intent, word, name, how, path = rng.choice(opts)
        p = {"intent": intent, "word": word, "age": 0, "level": min(self.ask_level, 2), "path": path}
        if self.ask_level <= 1:
            return self._fit_to_baby(p, {"type": "utter", "text": rng.choice(POINT_SAYINGS[how])(word), "point": name}, how)
        return self._fit_to_baby(p, {"type": "utter", "text": rng.choice(ASK_SAYINGS[how])(word)}, how)

    def _level_after(self, p, ok):
        """시킨 걸 해냈나로 다음에 시킬 단계를 맞춘다(④ — 사람 쪽 사정, 아기가 해낸 만큼). 단계가 붙은 부탁만."""
        if "level" not in p:
            return
        if ok and not p.get("hints") and not p.get("demo"):
            self.level_wins += 1
            self.level_fails = 0
            if self.level_wins >= self.ASK_LEVEL_UP and self.ask_level < 3:
                self.ask_level += 1
                self.level_wins = 0
        elif ok:
            self.level_fails = 0
        else:
            # 안다고 믿었는데 못 했다: 이제 모른다고 보고 다음엔 꾸밈말을 붙여 길게 부른다(고를 것 3). 해냈을 땐 믿음을 안 바꿈.
            self.knows.discard(p.get("word"))
            self.level_fails += 1
            self.level_wins = 0
            if self.level_fails >= self.ASK_LEVEL_DOWN and self.ask_level > 1:
                self.ask_level -= 1
                self.level_fails = 0
        self.level_log = (self.level_log + [[p.get("level"), bool(ok), p.get("hints", 0), bool(p.get("demo"))]])[-1000:]

    def _reply_to(self, said, screen):
        """아기가 건 말을 받는다(③) — _answer_talk: 알아들을 낱말이 있으면 그 말로 받고 이어서 기다리고, 방금 한 말을
        되물으면 다시 말해 주고, 못 알아들으면 되묻는다(한 번만 — 또 못 알아들으면 기다림)."""
        text, w = self._answer_talk(said, screen)
        if text is None:
            return None
        if w is not None:
            self.pending = {"intent": "mention", "word": w, "age": 0, "reply": True}
        return {"type": "utter", "text": text}

    def _tone(self, good):
        return {"type": "tone", "good": good,
                "text": self.rng.choice(GOOD_SAYINGS if good else BAD_SAYINGS)}

    def _short_ok(self, word, said):
        """낱말 몇 개(4개까지)로 한 짧은 대답: 물은 말 말고 그 뜻풀이에 든 말이 있고, 말한 것 대부분이 뜻풀이에
        있으면 맞힌 걸로 친다(어린아이의 한두 낱말 대답을 어른이 알아듣듯이). 사람 쪽 사정 — 아기는 이 규칙을 모른다."""
        page = self.source.page(word)
        got = split_words(said)
        if not page or not got or len(got) > 4:
            return False
        want = split_words(page["text"])
        rest = [g for g in got if not g.startswith(word)]          # 물은 말(토씨 붙은 것 포함)은 빼고
        hits = [g for g in rest if any(t.startswith(g) for t in want)]
        return bool(hits) and len(hits) * 2 >= len(rest)

    def _answer_ok(self, word, said):
        page = self.source.page(word)
        if not page or not said:
            return False
        want = set(split_words(page["text"]))
        got = set(split_words(said))
        return said.strip() == page["text"].strip() or len(want & got) >= max(2, len(want) // 3)

    def _actual_folder(self, stem):
        for path in sorted(getattr(self.files, "files", {}) or {}):
            folder, name = path.rsplit("/", 1)
            if name.rsplit(".", 1)[0] == stem:
                return folder
        return None

    def _believe_all(self):
        if self.beliefs is None:
            self.beliefs = {}
            for path in sorted(getattr(self.files, "files", {}) or {}):
                folder, name = path.rsplit("/", 1)
                self.beliefs[name.rsplit(".", 1)[0]] = folder        # 처음엔 정리해 둔 대로 안다
        return self.beliefs

    def maybe_talk(self, screen):
        """한 걸음에 사람이 하는 말(_maybe_talk). 사람이 방금 한 말을 기억해 둔다(되묻기 고침 — 방금 한 말을 되물으면
        다시 말해 주고, '뭐라고?'는 한 번만)."""
        self._said_kind = None
        ev = self._maybe_talk(screen)
        if isinstance(ev, dict) and ev.get("text"):
            kind = self._said_kind or ("repair" if ev["text"] == self.REPAIR else "say")
            self._last_said = {"text": str(ev["text"]), "at": self._calls, "kind": kind}
        return ev

    def _maybe_talk(self, screen):
        said, self._heard = self._heard, None
        if said is not None and self.away == 0:
            self._note_said(said)                 # 아기가 말한 낱말은 안다고 믿는다(고를 것 3)
        self._calls = getattr(self, "_calls", 0) + 1      # 몇 번째 걸음인가(사람 쪽에서 센 것 — 이야기 기억에 씀)
        self._watch_writing(screen)
        if self.away > 0:                         # 자리에 없다: 듣지도 보지도 못함
            self.away -= 1
            if self.away == 0:
                self._come_back()
                return {"type": "back", "text": "나 왔어"}
            return None
        sk = self.seeking
        if sk is not None and self.pending is None:
            w = sk["word"]
            if sk.get("moved"):                   # 옮겨진 줄 모르고 옛 자리에서 찾는 중: 새 자리를 알려 줘야 도움
                # 새 자리를 말해 줌(무엇인지까지 말하거나, 한 낱말로 그 자리만 말해도 — 찾던 건 사람이 앎)
                if said is not None and sk["actual"] in said and (w in said or said.strip(" ?") == sk["actual"]):
                    self.seeking = None
                    self.beliefs[w] = sk["actual"]
                    self.seek_log = (self.seek_log + [[w, sk["tries"], "아기가 도움(옮겨진 자리)"]])[-500:]
                    return {"type": "thanks", "text": "아 거기로 옮겨졌구나, 고마워"}
            else:
                shown = screen.kind in ("page", "file") and screen.title == w
                told = said is not None and w in said
                if shown or told:                 # 아기가 보여 주거나 알려 줬다
                    self.seeking = None
                    self.seek_log = (self.seek_log + [[w, sk["tries"], "아기가 도움"]])[-500:]
                    return {"type": "thanks", "text": self._seek_rng.choice(["고마워! 그거 찾고 있었어", "오 그거야, 고마워"])}
        if said is not None and self.pending is None and self.beliefs is not None:
            told = self._told_place(said)         # 아기가 무엇이 어디 있는지 말해 줬다
            if told is not None:
                return told
        if sk is not None and self.pending is None:
            return None                           # 찾느라 바빠서 말 안 함
        if (self.pending is None and self.files is not None and self.talk_rate > 0 and self.AWAY_RATE > 0
                and self._away_rng.random() < self.AWAY_RATE):
            self._believe_all()
            self.away = self.AWAY_STEPS
            return {"type": "away", "text": "잠깐 나갔다 올게"}
        p = self.pending
        if p is not None:
            p["age"] += 1
            if p["intent"] in SATISFIED_BY:
                if self._satisfied(screen, p):
                    self.pending = None
                    if p.get("demo"):                # 사람이 해 보여서 됐다(아기가 한 게 아님)
                        self.demoing = None
                        self._end_help(p, False)
                        return {"type": "utter", "text": f"이렇게 하는 거야. {p['word']}", "demo_done": True,
                                "word": p["word"]}
                    self._end_help(p, True)
                    self._level_after(p, True)
                    # 고마워로 끝내지 않는다(④·③): 그것에 대해 아기가 이어 말하면 또 받는다
                    self.pending = {"intent": "mention", "word": p["word"], "age": 0, "cont": True}
                    return self._tone(True)
                if p.get("demo"):
                    pass                             # 해 보이는 중(오래 걸리면 아래에서 그만둠)
                elif said is not None and said.strip(" ?.") == "몰라":
                    # 할 일 부탁에 모른다고 하면 직접 해 보인다(사용자가 정함 2026-12-08 — 아기라서. 자라면 스스로)
                    p["demo"] = True
                    self.demoing = p
                    self._level_after(p, False)
                    return {"type": "utter", "text": "내가 해 볼게, 봐"}
                elif said is not None and self._asks_help(said, p) and p["age"] < self.PATIENCE:
                    # 부탁한 그것을 묻는 말투로 되묻는다('시계?') — 어떻게 하는지 묻는 것으로 알아듣고, 지금 화면에서
                    # 다음에 할 것 하나를 알려 준다(아이가 도와 달라고 하면 어른은 돕는다). 부탁은 그대로 기다린다.
                    p["asked"] = p.get("asked", 0) + 1
                    return self._give_hint(p, self._next_step(screen, p))
                elif said is not None and p["age"] < self.PATIENCE:
                    # 시킨 걸 하는 대신 말을 했다: '아니야'로 끝내지 않고 그 말을 받아 주고 부탁은 그대로 기다린다(④·③).
                    # 기다림 끝(PATIENCE)이 지나면 말을 해도 아래에서 부탁을 그만둔다 — 아기가 걸음마다 말하면 부탁이 끝나지
                    # 않던 것 고침(되묻기 고침). 할 말이 없으면(되묻기 한 번 뒤) 조용히 기다림.
                    text = self._reply_text(said, screen)
                    return {"type": "utter", "text": text} if text is not None else None
                elif p["age"] < self.PATIENCE:   # 기다리는 동안만 귀띔(전에는 귀띔하느라 끝내 그만두지 않을 수 있었음)
                    hint = self._maybe_hint(screen, p)
                    if hint is not None:
                        return hint
            elif p["intent"] == "question" and p.get("demo"):
                page = self.source.page(p["word"])
                if screen.kind == "page" and screen.title == p["word"] and page:
                    self.pending = None
                    self.demoing = None
                    return {"type": "teach", "word": p["word"], "text": page["text"], "demo_done": True}
            elif p["intent"] == "question" and said is not None:
                page = self.source.page(p["word"])
                if said.strip() == "몰라" and page and self.rng.random() < self.DEMO_QUESTION_RATE:
                    p["demo"] = True                  # '같이 찾아보자' — 찾아서 그 글을 보여 주며 알려 줌
                    self.demoing = p
                    return {"type": "utter", "text": "같이 찾아보자"}
                self.pending = None
                if said.strip() == "몰라" and page:
                    # 모른다고 하면 사람은 꾸짖지 않고 알려 준다(아기가 배우는 큰 길)
                    return {"type": "teach", "word": p["word"], "text": page["text"]}
                if (page and self._asks_help(said, p) and not self._answer_ok(p["word"], said)
                        and not self._short_ok(p["word"], said)):
                    # 물은 그것을 되물었다('사과?'): 몰라서 묻는 것으로 듣고 알려 준다 — 채점하지 않음(③)
                    return {"type": "teach", "word": p["word"], "text": page["text"]}
                if (not p.get("repaired") and self._topic_of(said, screen) is None
                        and not self._answer_ok(p["word"], said) and not self._short_ok(p["word"], said)):
                    p["repaired"] = True                  # 무슨 말인지 모르겠다: 한 번 되묻고 그대로 기다린다(③)
                    p["age"] = 0
                    self.pending = p
                    return {"type": "utter", "text": self.REPAIR}
                if page and not self._answer_ok(p["word"], said) and self._short_ok(p["word"], said):
                    # 한두 낱말로 맞힌 말: 맞다고 하고 길게 늘려 다시 말해 준다(어른이 아이 말을 늘려 주듯)
                    ev = dict(self._tone(True), expand=page["text"], word=p["word"])
                else:
                    ev = self._tone(self._answer_ok(p["word"], said))
                if page:
                    # 맞아/아니야로 끝내지 않는다(③): 그 뜻을 말해 주고, 아기가 이어 받으면 또 받는다
                    ev = dict(ev, expand=ev.get("expand") or page["text"], word=p["word"])
                    self.pending = {"intent": "mention", "word": p["word"], "age": 0, "cont": True}
                return ev
            elif p["intent"] == "why" and said is not None:
                self.pending = None
                reason = self.reason_of(p["word"])
                if said.strip() == "몰라" and reason:
                    return {"type": "teach", "word": p["word"], "text": reason}     # 까닭만 알려 준다
                want = set(split_words(reason or ""))
                ev = self._tone(bool(want) and len(want & set(split_words(said))) >= max(2, len(want) // 2))
                if reason:
                    # 맞아/아니야로 끝내지 않는다(③): 까닭을 말해 주고 이어서 기다린다
                    ev = dict(ev, expand=reason, word=p["word"])
                    self.pending = {"intent": "mention", "word": p["word"], "age": 0, "cont": True}
                return ev
            elif p["intent"] == "mention" and said is not None and p["word"] in said:
                # 그냥 한 말을 아기가 되물었다: 그게 뭔지 알려 준다(사용자가 정함 2026-12-08)
                page = self.source.page(p["word"])
                self.pending = None
                if page:
                    return {"type": "teach", "word": p["word"], "text": page["text"]}
                return None
            elif p["intent"] == "mention" and said is not None:
                self.pending = None
                return self._reply_to(said, screen)      # 아기가 딴 얘기로 받았다: 그 얘기로 받는다(③)
            elif (p["intent"] in ("question", "why", "mention") and said is None and not p.get("noticed")
                  and screen.kind in ("page", "file") and str(screen.title or "").rsplit(".", 1)[0] == p["word"]):
                # 아기가 이야기하던 그것을 찾아 보였다: 곧바로 받아 주고 다시 기다린다 — 아기에게 다음 차례(③)
                p["noticed"] = True
                p["age"] = 0
                return {"type": "utter", "text": self._talk_rng.choice(FOUND_SAYINGS)(p["word"])}
            wait = {"mention": self.MENTION_WAIT, "question": self.QUESTION_PATIENCE,
                    "why": self.QUESTION_PATIENCE}.get(p["intent"], self.PATIENCE)
            if p["intent"] in ("question", "why") and getattr(screen, "title", None) == p["word"]:
                p["looked"] = True                   # 물은 그걸 아기가 찾아보는 게 보인다
            if p.get("demo") or p.get("looked"):
                wait = max(wait, self.PATIENCE)       # 해 보이는 동안·아기가 찾아보는 동안은 기다려 줌(사람 쪽 사정)
            if p["age"] >= wait:
                self.pending = None
                if p.get("demo"):                 # 해 보이다 못 끝냄(길을 못 찾음): 조용히 그만둠
                    self.demoing = None
                    if p["intent"] in SATISFIED_BY:
                        self._end_help(p, False)
                    return None
                if p["intent"] in SATISFIED_BY:
                    # 못 했다: '아니야'로 끝내지 않고 사람이 해 보인다(④ — 해 보일 길이 있을 때). 길이 없으면 조용히 그만둠
                    self._level_after(p, False)
                    if self._next_step(screen, p) is not None:
                        p["demo"] = True
                        p["age"] = 0
                        self.pending = p
                        self.demoing = p
                        return {"type": "utter", "text": "내가 해 볼게, 봐"}
                    self._end_help(p, False)
                    return None
                if p["intent"] in ("question", "why"):
                    # 대답이 안 왔다: '아니야' 대신 알려 준다(③ 채점으로 끝내지 않음)
                    page = self.source.page(p["word"])
                    tell = self.reason_of(p["word"]) if p["intent"] == "why" else (page or {}).get("text")
                    return {"type": "teach", "word": p["word"], "text": tell} if tell else None
                if p["intent"] == "mention" and not p.get("noticed"):
                    self.recent_topic = {"word": p["word"], "at": self._calls}   # 이야기는 한동안 기억(찾아 보이면 알아봄)
                return None
            return None
        roll = self.rng.random()                  # 이 걸음에 말을 꺼낼지(세상 주사위 — 예전과 같은 차례로 굴림)
        if said is not None and self.talk_rate > 0:
            return self._reply_to(said, screen)       # 아기가 먼저 말을 걸었다: 바로 받는다(③)
        rt = getattr(self, "recent_topic", None)
        if rt is not None:
            if self._calls - rt["at"] > self.TOPIC_MEMORY:
                self.recent_topic = None
            elif (screen.kind in ("page", "file") and str(screen.title or "").rsplit(".", 1)[0] == rt["word"]
                  and self.talk_rate > 0):
                # 조금 전에 이야기하던 그것을 아기가 찾아 보였다: 알아봐 주고 다시 아기 차례를 기다린다(③)
                self.recent_topic = None
                self.pending = {"intent": "mention", "word": rt["word"], "age": 0, "noticed": True}
                return {"type": "utter", "text": self._talk_rng.choice(FOUND_SAYINGS)(rt["word"])}
        w = self._label_target(screen) if self.talk_rate > 0 else None
        if w is not None and self._talk_rng.random() < self.LABEL_RATE:
            # 아기가 새로 열거나 고른(가리킨) 것에 곧바로 이름을 붙여 준다 — 이어서 기다림(③ 보호자 2·6)
            self.pending = {"intent": "mention", "word": w, "age": 0, "label": True}
            return {"type": "utter", "text": self._talk_rng.choice(LABEL_SAYINGS)(w)}
        if roll >= self.talk_rate:
            return None
        titles = self.source.titles()
        if not titles:
            return None
        word = self.rng.choice(titles)
        intents = ["request", "question", "mention"]
        if self.files is not None and getattr(self.files, "files", None):
            intents += ["file_request", "run_request"]
            if any(p.split("/")[-1] in EDITORS for p in getattr(self.files, "programs", ()) or ()):
                intents.append("write_request")     # 메모장이 있는 PC면 적어 달라고도 함
        if self.reason_of(word):
            intents.append("why")       # 까닭이 있는 말이면 '왜'도 묻는다
        intent = self.rng.choice(intents)
        if intent == "write_request":
            pass                            # (낱말은 아래에서 — 아기가 친 걸 본 뒤에만, 보이는 것·친 것에서)
        elif intent == "file_request":
            word = self.rng.choice(sorted(self.files.files)).split("/")[-1].rsplit(".", 1)[0]
        elif intent == "run_request":
            progs = sorted(getattr(self.files, "programs", ()))
            if not progs:
                return None
            word = self.rng.choice(progs).split("/")[-1].rsplit(".", 1)[0]
        sayings = {"request": REQUEST_SAYINGS, "question": QUESTION_SAYINGS, "mention": MENTION_SAYINGS,
                   "file_request": FILE_SAYINGS, "run_request": RUN_SAYINGS, "why": WHY_SAYINGS,
                   "write_request": WRITE_SAYINGS}[intent]
        text = self.rng.choice(sayings)(word)
        if intent == "write_request":
            # 적어 달라는 말(⑤): 아기가 메모장에 낱말을 제대로 친 걸 본 뒤에만 — 그 전엔 끄적이는 때라 시키지 않는다
            # (CDC: 18개월 끄적이기, 3살 보여 주면 따라 그리기, 5살 이름 글자 몇 개). 낱말은 지금 보이는 것(보고 따라
            # 쓰기)이나 아기가 전에 친 것에서. 그 전엔 보이는 것으로 시키는 말(④)로 바꾼다.
            pick = sorted(set(self._in_view(screen)) | self.seen_written)
            if self.seen_written and pick:
                word = self._talk_rng.choice(pick)
                text = self._talk_rng.choice(WRITE_SAYINGS)(word)
            else:
                intent = "request"
        if intent in ("request", "file_request", "run_request"):
            # 시키는 말(④): 사전에서 아무 낱말이나 뽑아 시키지 않고, 아기가 지금 보고 있는 것으로 자란 만큼 시킨다
            made = self._visible_request(screen)
            if made is not None:
                self.pending, ev = made
                return ev
            seen = self._in_view(screen)
            if not seen:
                return None                   # 시킬 것도 이름 붙일 것도 안 보인다: 이번엔 말 안 함
            intent, word = "mention", seen[0]
            text = self._talk_rng.choice(LABEL_SAYINGS)(word)
        if intent in ("mention", "question") and self._talk_rng.random() < self.FOLLOW_IN:
            seen = self._in_view(screen)
            if seen:                          # 아기가 보고 있는 것에 대해 말한다(③ 같이 보기)
                word = seen[0]
                text = self._talk_rng.choice(LABEL_SAYINGS if intent == "mention" else QUESTION_SAYINGS)(word)
        self.pending = {"intent": intent, "word": word, "age": 0}
        return {"type": "utter", "text": text}


class RealPerson:
    """화면 채팅의 진짜 사람. 스스로 말하지 않고, 들어온 말을 한 걸음에 하나씩 보여준다."""
    kind = "human"

    def __init__(self):
        self.inbox = []
        self.waiting_for = None

    def say(self, event):
        self.inbox.append(event)

    def hear(self, text):
        self.last_heard = text          # 화면에 아기 말로 보인다

    def answer(self, word):
        # 진짜 사람은 바로 대답하지 않는다: 화면의 '아기가 물어본 것'에서 나중에 대답한다
        return {"type": "answer", "word": word, "text": None, "truth": None, "waiting": True}

    def maybe_talk(self, screen):
        if self.waiting_for and screen.kind == "page" and screen.title == self.waiting_for:
            done = self.waiting_for
            self.waiting_for = None
            return {"type": "found", "word": done, "text": f"{done} 페이지를 찾음"}
        return self.inbox.pop(0) if self.inbox else None


# ───────────────────────── 세상 ─────────────────────────
FRIEND_TOPICS = ("식생활", "삶", "의생활", "주생활", "자연", "동식물", "문화")   # 친구가 아는 사전 갈래(정해 둔 것)


class SimFriend:
    """가끔 놀러 오는 다른 사람(친구) — 시뮬 사람과 아는 게 다르다. 사전 갈래 몇 개(먹고 입고 사는 것·자연·동식물·문화)만
    알고, 갈래가 없는 말은 반쯤만 앎. 아기가 물으면 아는 건 알려 주고 모르는 건 '몰라'. 아기 화면에 보이는 것 중 모르는
    걸 정말 몰라서 묻기도 함('X 뭐야?') — 대답을 들으면 알게 되어 고마워함(몰라서 맞다·틀리다 하지 않음).
    아기가 나중에 '무엇 + 뜻'을 말해 주면 그것도 알게 되어 고마워함.
    (사람 쪽 사정 — 아기는 누가 무엇을 아는지 모르고, 물어보고 들어 보며 배운다)"""
    kind = "친구"
    VISIT_RATE = 0.01        # 없을 때 걸음마다 놀러 올 가능성
    VISIT_STEPS = 20         # 한 번 오면 머무는 걸음
    ASK_RATE = 0.15          # 와 있을 때 걸음마다 아기에게 물을 가능성
    ASK_PATIENCE = 4         # 대답을 기다리는 걸음

    def __init__(self, source, rng):
        self.source = source
        self._rng = random.Random(hash(rng.getstate()) ^ 0x5151)   # 친구만 쓰는 주사위(세상 주사위를 안 건드림)
        self.here = 0
        self.asking = None
        self._heard = None
        self.learned = set()
        self.log = []

    def knows(self, word):
        if not word:
            return False
        if word in self.learned:
            return True
        info = (getattr(self.source, "entries", None) or {}).get(word)
        if info is None:
            return False
        cat = (info.get("category") or "").split(">")[0].strip()
        if cat:
            return cat in FRIEND_TOPICS
        return zlib.crc32(word.encode("utf-8")) % 2 == 0

    def answer(self, word):
        page = self.source.page(word) if self.knows(word) else None
        if page:
            return {"type": "answer", "word": word, "text": page["text"], "truth": True, "who": self.kind}
        return {"type": "answer", "word": word, "text": "몰라", "truth": None, "who": self.kind}

    def understands(self, text, word):
        """아기의 질문을 알아듣나(_understands_question)."""
        return _understands_question(text, word)

    def answer_to(self, text, word):
        return self.answer(word)

    def hear(self, text):
        self._heard = text

    def _learn(self, word, how):
        self.learned.add(word)
        self.log = (self.log + [[word, how]])[-200:]

    def step(self, screen):
        """한 걸음: 오고 가기, 물은 것의 대답 듣기, 새로 묻기. 아기에게 보이는 일(dict) 또는 None."""
        said, self._heard = self._heard, None
        if self.here <= 0:
            if self.VISIT_RATE > 0 and self._rng.random() < self.VISIT_RATE:
                self.here = self.VISIT_STEPS
                return {"type": "friend", "what": "came", "text": "안녕, 나 놀러 왔어"}
            return None
        self.here -= 1
        if self.here == 0:
            self.asking = None
            return {"type": "friend", "what": "left", "text": "나 갈게, 안녕"}
        a = self.asking
        if a is not None:
            word = a["word"]
            shown = getattr(screen, "kind", None) == "page" and getattr(screen, "title", None) == word
            content = said is not None and said.strip(" ?") not in ("", "몰라", word, "…", "응?")
            if content or shown:
                self.asking = None
                self._learn(word, "물어서")
                return {"type": "friend", "what": "learned", "word": word, "text": "아 그렇구나, 고마워"}
            if said is not None and said.strip(" ?") == "몰라":
                self.asking = None
                return {"type": "friend", "what": "dunno", "word": word, "text": "그렇구나, 너도 모르는구나"}
            a["age"] += 1
            if a["age"] > self.ASK_PATIENCE:
                self.asking = None
                return {"type": "friend", "what": "gaveup", "word": word, "text": "모르나 보네"}
            return None
        if said:
            parts = split_words(said)
            head = parts[0] if parts else ""
            if (head and len(parts) >= 3 and head in (getattr(self.source, "entries", None) or {})
                    and not self.knows(head)):
                self._learn(head, "알려 줘서")                # 묻지 않았는데 아기가 알려 줌
                return {"type": "friend", "what": "learned", "word": head, "text": "아 그거였구나, 고마워"}
        if self.ASK_RATE > 0 and self._rng.random() < self.ASK_RATE:
            names = []
            for t in (screen.visible() if hasattr(screen, "visible") else []):
                n = screen.resolve(t) if hasattr(screen, "resolve") else t
                if n and n in (getattr(self.source, "entries", None) or {}) and not self.knows(n) and n not in names:
                    names.append(n)
            if names:
                word = self._rng.choice(sorted(names))
                self.asking = {"word": word, "age": 0}
                return {"type": "utter", "who": self.kind, "text": f"{word} 뭐야?"}
        return None


class ComputerWorld:
    """행동 하나 → 관측 토큰 묶음. 엔진(live_one)이 부르는 형식."""
    last_vision = last_audio = None
    last_vision_source = last_audio_source = None

    def __init__(self, source, person=None, seed=None, files=None):
        self.rng = random.Random(seed)
        self.files = files
        self.ask_text = None                  # 아기가 이번에 묻는 말(엔진이 배운 말로 만든다)
        self.run_guard = lambda path: True    # 진짜 PC에서는 엔진이 '사람이 부탁했을 때만'으로 바꾼다
        self.tick = 0
        self.source = source
        self.person = person if person is not None else SimPerson(source, self.rng)
        if hasattr(self.person, "files") and self.person.files is None:
            self.person.files = files
        # 시뮬 세상엔 가끔 놀러 오는 친구도 있다(아는 게 다른 사람). 진짜 PC엔 없음
        self.friend = SimFriend(source, self.rng) if isinstance(self.person, SimPerson) else None
        self.friend_event = None
        self.ask_to = None                    # 아기가 이번에 누구에게 묻나(없으면 늘 곁에 있는 사람)
        self.history = []
        # 집(시뮬): 인터넷이 없고 사전 프로그램이 있다. 인터넷으로 쓸 때(화면 장치가 없을 때)만 브라우저
        self.sim = getattr(source, "kind", None) == "simulation"
        self.screen = self._home()
        self.focus = None
        self.selected = None          # 한 번 눌러 골라 둔 아이콘(화면에는 안 보임 — 밖에서도 글자는 그대로)
        self.last_event = None        # 이번 걸음에 사람이 한 말
        self.last_read = None         # 이번 걸음에 읽은 부분 {"title","words","text","source"}
        self.last_effect = "new"

    MOVE_AWAY = 0.15         # 사람이 자리를 비운 동안 걸음마다 이 확률로 누군가 파일 하나를 다른 폴더로 옮김
    MOVE_PRESENT = 0.004     # 사람이 있을 때도 가끔(사람도 봄)

    def _maybe_move(self):
        """누군가 파일을 정리한다(아기는 옮긴 걸 본다). 사람이 자리에 없으면 사람은 모른다."""
        p = self.person
        if self.files is None or not hasattr(self.files, "move") or getattr(p, "talk_rate", 0) <= 0:
            return []
        rng = getattr(self, "_move_rng", None)
        if rng is None:
            rng = self._move_rng = random.Random(hash(self.rng.getstate()) + 1)
        away = getattr(p, "away", 0) > 0
        if rng.random() >= (self.MOVE_AWAY if away else self.MOVE_PRESENT):
            return []
        paths = [x for x in sorted(self.files.files) if "/" in x]
        folders = [f for f in sorted(self.files.tree) if f not in ("", "프로그램")]
        if not paths or len(folders) < 2:
            return []
        path = rng.choice(paths)
        old, name = path.rsplit("/", 1)
        to = rng.choice([f for f in folders if f != old])
        if hasattr(p, "_believe_all"):
            p._believe_all()
        if self.files.move(path, to) is None:
            return []
        stem = name.rsplit(".", 1)[0]
        if not away and hasattr(p, "saw_move"):
            p.saw_move(stem, to)
        return [{"moved": name, "from": old, "to": to}]

    # 화면 만들기
    def _home(self):
        """바탕화면: 아이콘 — 내파일(폴더), 사전(집 PC의 사전 프로그램), 프로그램 바로가기 몇 개. 집엔 인터넷이 없다
        (인터넷은 밖 — 2026-12-09). ComputerWorld를 인터넷으로 쓸 때만 사전 자리에 인터넷(브라우저) 아이콘."""
        shown, targets = [], {}
        if self.files is not None:
            shown.append(FILES_LINK)
            targets[FILES_LINK] = ("folder", "")
        if getattr(self, "sim", False):
            shown.append(DICT_PROGRAM)
            targets[DICT_PROGRAM] = ("dict", "")
        else:
            shown.append(INTERNET_LINK)
            targets[INTERNET_LINK] = ("web", "")
        if self.files is not None and getattr(self.files, "kind", None) == "simulation":
            for path in getattr(self.files, "desktop", None) or sorted(getattr(self.files, "programs", ()) or ()):
                name = path.split("/")[-1]
                if name in targets:
                    continue
                shown.append(name)
                targets[name] = ("file", path)
        return Screen("home", None, shown, shown, source="home", targets=targets)

    def _dict_home(self):
        """사전 프로그램 첫 화면: 낱말 몇 개(오늘의 낱말처럼). 낱말을 누르면 뜻풀이, 찾기는 사전에서 찾기."""
        titles = self.source.titles()
        shown = self.rng.sample(titles, min(HOME_LINKS, len(titles))) if titles else []
        foreign = getattr(self.source, "foreign_titles", lambda: [])()
        if foreign:
            # 다른 나라 말 낱말도 몇 개 같이(사전에 든 것이니까). 뒤에 붙이고 따로 고른다 — 한국어 낱말 고르기는 그대로
            rng = getattr(self, "_dict_rng", None)
            if rng is None:
                rng = self._dict_rng = random.Random(hash(self.rng.getstate()) + 2)
            shown = shown + rng.sample(foreign, min(DICT_FOREIGN_SHOWN, len(foreign)))
        return Screen("dict", DICT_PROGRAM.rsplit(".", 1)[0], shown, shown, source="dict")

    def _dict_results(self, query):
        """사전에서 찾은 것: 그 말이 표제어이거나 뜻풀이에 든 낱말들. 없으면 못 찾음."""
        found = list(self.source.search(query))
        if found:
            return Screen("results", query, found, found, source="dict")
        return Screen("error", query, [query], (), source="dict")

    def _web_home(self):
        """브라우저 시작 페이지: 사전(인터넷) 낱말 링크 몇 개(포털 첫 화면처럼)."""
        titles = self.source.titles()
        shown = self.rng.sample(titles, min(HOME_LINKS, len(titles))) if titles else []
        return Screen("web", INTERNET_LINK, shown, shown, source="web")

    def _launch(self, path):
        """프로그램을 켠다(두 번 누르기·시작 검색). 켜지면 그 창(output — 메모장은 글 쓰는 빈 창), 못 켜면 None."""
        if self.files is None or not self.run_guard(path):
            return None
        if getattr(self, "sim", False) and path.split("/")[-1] == DICT_PROGRAM:
            return self._dict_home()
        if path.split("/")[-1] in EDITORS:
            return Screen("file", NEW_NOTE, [NEW_NOTE], (), source="note:", text="")
        out = self.files.run(path, self.tick, self.rng)
        if out is None:
            return None
        title = path.split("/")[-1].rsplit(".", 1)[0]
        return Screen("output", title, split_words(out), (), source=f"run:{path}", text=out)

    def _open_path(self, kind, path):
        """두 번 누르기·시작 검색으로 연다: 폴더는 폴더 창, 프로그램은 켜고, 그 밖의 파일은 메모장 창, 사전은 사전 창
        (인터넷으로 쓸 때는 브라우저)."""
        if kind == "dict":
            return self._dict_home()
        if kind == "web":
            return self._web_home()
        if kind == "folder":
            return self._open_folder(path)
        if self.files is not None and self.files.is_program(path):
            return self._launch(path)
        return self._open_file(path)

    def _web_results(self, query):
        """웹 검색 결과(브라우저): 그 말의 페이지들."""
        found = list(self.source.search(query))
        if found:
            return Screen("results", query, found, found, source="search")
        return Screen("error", query, [query], (), source="search")

    def _open_folder(self, path):
        entries = self.files.list(path)
        if entries is None:
            return Screen("error", path or FILES_LINK, [path or FILES_LINK], (), source="files")
        targets = {}
        for name in entries:
            child = f"{path}/{name}" if path else name
            kind = "folder" if self.files.list(child) is not None else "file"
            targets[name] = (kind, child)
        title = path.split("/")[-1] if path else FILES_LINK
        return Screen("folder", title, list(entries), list(entries), source=f"files:{path}", targets=targets)

    def _open_file(self, path):
        text = self.files.read(path)
        name = path.split("/")[-1]
        if text is None:
            return Screen("error", name, [name], (), source="files")
        title = name.rsplit(".", 1)[0]
        return Screen("file", title, [title] + split_words(text), (), source=f"file:{path}", text=text,
                      targets={"__path__": ("file", path)})

    def _open(self, title):
        """링크를 누르면 그 페이지(브라우저). 아이콘은 _open_path로 연다."""
        # 같은 글자의 링크가 사이트마다 다른 곳을 가리킬 수 있어서, 지금 보는 페이지의 링크를 먼저 쓴다
        frm = getattr(self.screen, "source", None) if getattr(self, "screen", None) else None
        page_from = getattr(self.source, "page_from", None)
        p = page_from(title, frm) if (page_from is not None and frm) else self.source.page(title)
        if not p:
            return Screen("error", title, [title], (), source="dict" if getattr(self, "sim", False) else None)
        return Screen("page", title, p["words"], p["links"], source=p["source"], text=p["text"])

    def agent_say(self, text, to=None):
        """아기가 사람에게 말한다(사람은 다음 걸음에 반응). to='친구'면 친구에게."""
        self.last_said = text
        friend = getattr(self, "friend", None)
        if to == "친구" and friend is not None and friend.here > 0:
            friend.hear(text)
        elif hasattr(self.person, "hear"):
            self.person.hear(text)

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

    def keyboard_keys(self):
        """키보드에 있는 글쇠들(아기 손이 누를 수 있는 것 — 무엇이 나오는지는 눌러 봐야 앎)."""
        return sorted(KEYBOARD)

    def step(self, action, prev_sit=None, years=None, query=None):
        """엔진 형식: (관측, 보상(항상 0), 들은 단어, 언어)."""
        self.last_demo = None
        self.last_typed = None
        keys, self.type_keys = getattr(self, "type_keys", None), None     # 아기 손이 이번 걸음에 누른 글쇠(글자 치기)
        demo = self.person.demo_next(self.screen) if hasattr(self.person, "demo_next") else None
        if demo:
            keys = None                     # 사람 손이 치는 걸음
            # 사람이 직접 해 보이는 중: 이번 걸음은 아기 손 대신 사람 손으로 화면을 움직인다(아기는 보고 배움)
            action, query = demo["as"], demo["word"]
            self.last_demo = demo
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
        elif action in ("follow", "run"):
            # 한 번 누르기(follow)·두 번 누르기(run) — 밖(screen_world)의 클릭·더블클릭과 같게
            shown = [s.resolve(w) for w in s.visible()]
            shown = [w for w in shown if w]
            pick = target if target in shown else (shown[0] if shown else None)
            if pick is not None and s.kind in ICON_KINDS:
                if action == "follow":
                    self.selected = pick           # 아이콘을 한 번 누르면 골라지기만 한다(화면은 그대로)
                else:
                    t = s.targets.get(pick)
                    nxt = self._open_path(t[0], t[1]) if t is not None else None
                    if nxt is not None:
                        self.history.append(s)
                        self.screen = nxt
                        effect = "new"
            elif pick is not None:
                self.history.append(s)             # 링크는 한 번이든 두 번이든 그리로 간다
                self.screen = self._open(pick)
                effect = "new"
        elif action == "home":
            # 컴퓨터는 언제든 처음 화면(바탕화면)으로 갈 수 있다. 거기에 '내파일'이 있다.
            if s.kind != "home":
                self.history.append(s)
                self.screen = self._home()
                effect = "new"
        elif action == "back":
            if self.history:
                self.screen = self.history.pop()
                effect = "new"
        elif action == "search":
            if target:
                # 집: 사전 창이면 사전에서 찾기. 아니면 시작 검색 — 이름이 딱 맞는 프로그램·파일·폴더가 바로 열리고
                # (프로그램 먼저), 없으면 사전에서 찾은 것이 사전 창으로(밖에서 웹 결과가 브라우저로 뜨는 자리 — 집엔 인터넷이
                # 없다, 2026-12-09). 인터넷으로 쓸 때: 브라우저 창이면 웹 검색, 시작 검색에 없으면 웹 검색 결과(윈도우처럼).
                if self.sim and in_dict(s):
                    nxt = self._dict_results(target)
                else:
                    hit = None if (not self.sim and in_browser(s)) else start_match(self.files, target)
                    nxt = self._open_path(*hit) if hit else None
                    if nxt is None:
                        nxt = self._dict_results(target) if self.sim else self._web_results(target)
                self.history.append(s)
                self.screen = nxt
                effect = "new"
        elif action == "ask":
            if target:
                # 아기가 말로 묻는다(ask_text). 사람은 알아들을 때만 대답한다.
                said_q = self.ask_text or target
                self.ask_text = None
                friend = getattr(self, "friend", None)
                to_friend = self.ask_to == "친구" and friend is not None and friend.here > 0
                self.ask_to = None
                who = friend if to_friend else self.person
                if not to_friend and getattr(self.person, "away", 0) > 0:
                    # 자리에 없는 사람은 대답 못 함
                    ans = {"type": "answer", "word": target, "text": "…", "truth": None, "understood": False,
                           "nobody": True}
                elif hasattr(who, "understands") and not who.understands(said_q, target):
                    ans = {"type": "answer", "word": target, "text": "응?", "truth": None, "understood": False}
                elif hasattr(who, "answer_to"):
                    ans = who.answer_to(said_q, target)          # 아기가 한 말 그대로에 대답('왜'면 까닭)
                    if to_friend or "understood" not in ans:
                        # 알아듣고 한 대답(알아듣는지는 위에서 봄). 바로 안 오는 대답(사용자·올라마 — 나중에 옴)은 아직 모름.
                        # (11-30 '왜' 묻기(a1c603c)를 넣을 때 시뮬 사람 대답에서 이 표시가 빠져, 아기는 알아들은 대답도 안 통한
                        # 것으로 배우고 있었다 — 2026-12-14 사용자 "고치기")
                        ans = dict(ans, understood=None if ans.get("waiting") else True)
                else:
                    ans = who.answer(target)
                    ans = dict(ans, understood=None if ans.get("waiting") else True)
                ans["asked"] = said_q
                ans.setdefault("who", getattr(who, "kind", None))
                if not to_friend and hasattr(self.person, "recast"):
                    ans["recast"] = self.person.recast(said_q, target)
                self.history.append(s)
                vocab = getattr(self.source, "vocab", set())
                said = split_words(ans["text"])
                # 대답 속 말 중 페이지가 있는 말은 눌러서 찾아볼 수 있다(대답 화면에 갇히지 않게)
                links = {b for b in (strip_josa(t, vocab) for t in said) if b and b != target}
                self.screen = Screen("answer", target, [target] + said, links,
                                     source="person", text=ans["text"])
                self.last_answer = ans
                effect = "new"
        elif action == "type":
            # 글자 치기(키보드): 앞 창이 메모장(글 창)이면 마음에 둔 말을 치고 Enter(한 줄). 바탕화면·폴더에선 그 이름의
            # 아이콘이 골라진다(윈도우의 '치면 그 이름으로 가기'). 그 밖(브라우저 글·프로그램 창)엔 글자를 받을 칸이 없다.
            # 아기 손이 글쇠를 눌렀으면 나오는 건 그 글쇠들의 글자(키보드·입력기)다 — 마음에 둔 말이 아니라(⑤, 2026-12-14).
            if keys is not None:
                came = compose([KEYBOARD[k] for k in keys if k in KEYBOARD])
                target = came.strip()
                if s.kind == "file" and target:            # 글 창에서만 친 글자가 화면에 보인다(그 밖엔 안 보임)
                    self.last_typed = {"keys": [k for k in keys if k in KEYBOARD], "text": came}
            if target and s.kind == "file":
                s.text = (s.text + "\n" + target) if s.text else target
                s.typed.append(target)
                s.words = [s.title] + split_words(s.text)
                s.cursor = max(0, len(s.words) - CHUNK)    # 친 곳이 보이게(커서 있는 끝)
                effect = "new"
            elif target and s.kind in ICON_KINDS:
                names = [n for n in s.words if n == target or n.rsplit(".", 1)[0] == target]
                if names:
                    self.selected = names[0]
        # (전엔 '연 프로그램 파일 화면에서 실행'이 따로 있었다 — 이제 프로그램은 두 번 누르거나 시작 검색하면 바로 켜진다)
        # wait: 아무것도 안 바뀜
        if len(self.history) > 50:
            self.history = self.history[-50:]
        self.last_effect = effect
        self.tick += 1
        if (self.screen.kind in ("page", "answer", "file", "output") and effect in ("new", "more")
                and not str(self.screen.source or "").startswith("note:")):     # 새 메모장(내가 친 것뿐)은 읽을 글이 아님
            self.last_read = {"title": self.screen.title, "kind": self.screen.kind,
                              "words": self.screen.visible(), "text": self.screen.text,
                              "source": self.screen.source,
                              "first_chunk": self.screen.cursor == 0}
        self.person_seen = (self.person.act(self.screen) if hasattr(self.person, "act") else [])
        self.world_seen = self._maybe_move()
        if hasattr(self.person, "saw_baby"):
            # 사람이 아기가 방금 한 것을 본다(③ — 아기가 하면 곧바로 말로 받기·같이 보기, 사람 쪽 사정)
            self.person.saw_baby = {"action": action, "effect": effect, "selected": self.selected}
        self.last_event = self.person.maybe_talk(self.screen)
        self.friend_event = self.friend.step(self.screen) if getattr(self, "friend", None) is not None else None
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
            focus = self.focus.rsplit(".", 1)[0] if isinstance(self.focus, str) else self.focus
            tokens.append("match:yes" if self.screen.title in (self.focus, focus) else "match:no")
        return tuple(tokens)

    # 저장/복원(내용 자체는 source에서 다시 만든다)
    def snapshot(self):
        return {"screen": self.screen.snapshot(),
                "history": [h.snapshot() for h in self.history[-20:]],
                "focus": self.focus, "last_effect": self.last_effect,
                "waiting_for": getattr(self.person, "waiting_for", None),
                "person_pending": getattr(self.person, "pending", None),
                "person_help": dict(getattr(self.person, "help", None) or {}),
                "person_level": ([self.person.ask_level, self.person.level_wins, self.person.level_fails]
                                 if hasattr(self.person, "ask_level") else None),
                "person_written": (sorted(self.person.seen_written)[:500] if hasattr(self.person, "seen_written") else None),
                "person_knows": (sorted(self.person.knows)[:2000] if hasattr(self.person, "knows") else None),
                # 자리 비움·사람이 아는 파일 자리·옮겨진 파일(다시 켜도 그대로 — 틀린 믿음이 이어지게)
                "person_away": int(getattr(self.person, "away", 0) or 0),
                "person_beliefs": (dict(self.person.beliefs) if isinstance(getattr(self.person, "beliefs", None), dict)
                                   else None),
                "files_at": ({p.rsplit("/", 1)[1]: p.rsplit("/", 1)[0] for p in self.files.files if "/" in p}
                             if self.files is not None and hasattr(self.files, "move") else None),
                "friend": ({"here": self.friend.here, "learned": sorted(self.friend.learned),
                            "asking": dict(self.friend.asking) if self.friend.asking else None}
                           if getattr(self, "friend", None) is not None else None)}

    def restore(self, d):
        if not isinstance(d, dict):
            return
        try:
            # 바탕화면은 이 PC의 것으로 다시 만든다(예전 기억의 바탕화면엔 사전 낱말 링크가 떠 있었음 — 2026-12-09 집이 바뀜)
            def desk(h):
                h = h or {}
                if h.get("kind") == "home":
                    return self._home()
                if self.sim and h.get("kind") == "web":
                    return self._dict_home()          # 예전 집의 브라우저 시작 페이지 → 사전 첫 화면(2026-12-09 집에서 인터넷 뺌)
                scr = Screen.restore(h)
                if self.sim and scr.kind in ("results", "error") and scr.source in ("search", None):
                    scr.source = "dict"               # 예전 집의 웹 검색 결과 → 사전에서 찾은 것
                return scr
            self.screen = desk(d["screen"])
            self.history = [desk(h) for h in d.get("history", [])]
            self.focus = d.get("focus")
            self.last_effect = d.get("last_effect", "new")
            if hasattr(self.person, "waiting_for"):
                self.person.waiting_for = d.get("waiting_for")
            if hasattr(self.person, "pending"):
                self.person.pending = d.get("person_pending")
            if hasattr(self.person, "help") and isinstance(d.get("person_help"), dict):
                self.person.help = dict(d["person_help"])
            if hasattr(self.person, "seen_written") and isinstance(d.get("person_written"), list):
                self.person.seen_written = set(str(x) for x in d["person_written"])
            if hasattr(self.person, "knows") and isinstance(d.get("person_knows"), list):
                self.person.knows = set(str(x) for x in d["person_knows"])
            lv = d.get("person_level")
            if hasattr(self.person, "ask_level") and isinstance(lv, (list, tuple)) and len(lv) == 3:
                self.person.ask_level, self.person.level_wins, self.person.level_fails = (int(x) for x in lv)
            if hasattr(self.person, "away"):
                self.person.away = int(d.get("person_away") or 0)
            if hasattr(self.person, "beliefs") and isinstance(d.get("person_beliefs"), dict):
                self.person.beliefs = dict(d["person_beliefs"])
            fr = d.get("friend")
            if isinstance(fr, dict) and getattr(self, "friend", None) is not None:
                self.friend.here = int(fr.get("here") or 0)
                self.friend.learned = set(fr.get("learned") or [])
                self.friend.asking = dict(fr["asking"]) if fr.get("asking") else None
            if isinstance(d.get("files_at"), dict) and self.files is not None and hasattr(self.files, "move"):
                now = {p.rsplit("/", 1)[1]: p for p in list(self.files.files) if "/" in p}
                for name, folder in sorted(d["files_at"].items()):
                    if name in now and now[name].rsplit("/", 1)[0] != folder:
                        self.files.move(now[name], folder)
        except Exception:
            self.screen = self._home()
            self.history = []


def sim_entries_from_dictionary(levels=("초급", "중급"), pos=None, limit=3000):
    """사전(국립국어원 한국어기초사전, CC BY-SA 2.0 KR)에서 페이지 재료를 가져온다.
    이미 받아 둔 dict_cache가 있으면 그걸 쓰고, 없으면 dict_loader가 받는다(사용자 PC)."""
    import dict_loader
    words = dict_loader.load_words(levels=levels, pos_filter=pos, limit=limit, save=False)
    return [w for w in words if w.get("definition")]


def home_documents(entries, every=10):
    """집 PC의 내 문서: 사전 낱말마다 파일을 두지 않는다(3000개는 사람 PC가 아님 — 집_설계안.txt ① 5). 낱말 약 1/every만,
    갈래 폴더마다 적어도 하나(이름 순 첫 낱말). 낱말 글자로 정하므로 늘 같은 것이 고른다."""
    by_cat = {}
    for e in entries:
        if not e.get("word"):
            continue
        cat = (e.get("category") or "기타").split(">")[-1].strip() or "기타"
        by_cat.setdefault(cat, []).append(e)
    keep = []
    for cat in sorted(by_cat):
        es = sorted(by_cat[cat], key=lambda e: e["word"])
        picked = [e for e in es if zlib.crc32(e["word"].encode("utf-8")) % every == 0]
        keep += picked or es[:1]
    return keep
