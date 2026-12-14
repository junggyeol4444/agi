# -*- coding: utf-8 -*-
"""부모 자리 — 집(시뮬)에서 아기 곁에 있는 사람.

사용자가 정함(2026-12-09): 부모는 사용자가 해도 되고, 사용자가 없는 동안은 사용자 PC의 올라마(Ollama)가 한다.
올라마가 없으면 사용자가 부모다(사용자도 자리에 없으면 아기 말에 대답할 사람이 없다 — 아기 물음은 사이트에 남아 기다림).
아기 안에는 LLM을 넣지 않는다. 올라마는 아기 밖의 '부모 자리'에서만 쓴다(올라마가 틀린 말을 하면 아기가 그대로 배울 수
있다 — 알고 씀. 그래서 아기가 집 사전에 있는 말을 물으면 그 뜻풀이를 올라마에게 같이 보여 준다).

누가 부모 자리에 있나(ParentSeat):
  - 사용자가 사이트에서 말하기·👍👎·대답하기를 한 지 PARENT_USER_FRESH초(기본 600초) 안이면 사용자.
    (사이트를 띄워 두기만 한 것은 '있음'으로 안 친다 — 띄워 두고 자리를 떠날 수 있으니)
  - 아니면 올라마가 닿으면(이 PC 안에서 돌고 대화 모델이 깔려 있으면) 올라마.
  - 둘 다 아니면 사용자 자리(비어 있음).

올라마 부모가 하는 것 — 테스트/아기_성장_조사와_재설계안.txt 1장의 연구 속 부모처럼(3-6):
  - 아기가 부모에게 말하면 바로 다음 걸음에 받는다(아기 소리에 곧바로 받아 주기 — Goldstein 2003, Gratier 2015).
  - 아기가 보고 있는 것에 대해 짧게 말한다(아이 눈길을 따라 이름 붙이기 — Tomasello & Farrar 1986).
  - 못 알아들으면 되묻는다('뭐라고?' — Dingemanse 2013).
  - 물으면 아는 만큼 짧게 알려 준다. 맞다·틀리다 채점하지 않는다.
  - 한동안(PARENT_TALK_GAP걸음) 아무도 말이 없고 아기가 새것을 보고 있으면 먼저 말을 건넨다.
  (시키는 말은 ④에서 자란 만큼 넣는다 — 아직 안 시킴)

올라마에 묻는 일(HTTP)은 아기 잠금 밖에서 한다: baby.live가 걸음 사이에 think()를 부른다. 생각하는 동안에도 사이트·
채팅이 멈추지 않고, 대답은 바로 다음 걸음에 아기에게 간다(아기 시간으로는 곧바로).

안전: 올라마 주소는 이 PC 안(127.0.0.1·localhost·::1)만 받는다. 프록시를 거치지 않는다.
개발 환경(인터넷 금지)에서는 가짜 응답(transport)으로만 시험한다.
"""
import json
import re
import threading
import time
import urllib.parse
import urllib.request

DEFAULT_URL = "http://127.0.0.1:11434"
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")
CHECK_EVERY = 60            # 올라마가 안 닿으면 이만큼(초) 뒤에 다시 알아본다


def _cfg(name, default):
    try:
        import config
        v = getattr(config, name, default)
        return default if v is None else v
    except Exception:
        return default


class OllamaError(Exception):
    pass


class OllamaClient:
    """이 PC 안의 올라마에 말 걸기. /api/tags(깔린 모델), /api/chat(대화) — docs.ollama.com/api 기준.
    transport(method, path, body, timeout) -> dict 를 넣으면 진짜 연결 대신 그걸 쓴다(시험용 가짜 응답)."""

    def __init__(self, url=None, transport=None, timeout=None):
        url = str(url or _cfg("OLLAMA_URL", DEFAULT_URL) or DEFAULT_URL).rstrip("/")
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ("http", "https") or parts.hostname not in LOCAL_HOSTS:
            raise ValueError("올라마 주소는 이 PC 안(127.0.0.1·localhost)만 씁니다: " + url)
        self.url = url
        self.timeout = float(timeout or _cfg("OLLAMA_TIMEOUT", 60))
        self._transport = transport or self._http

    def _http(self, method, path, body, timeout):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # 프록시 없이 이 PC 안으로만
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(self.url + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with opener.open(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8") or "{}")
        except Exception as e:
            raise OllamaError(f"{type(e).__name__}: {str(e)[:120]}") from e

    def models(self, timeout=3):
        """깔린 모델 이름들(올라마가 준 순서대로)."""
        d = self._transport("GET", "/api/tags", None, timeout) or {}
        names = []
        for m in d.get("models") or []:
            n = (m or {}).get("name") or (m or {}).get("model")
            if n and str(n) not in names:
                names.append(str(n))
        return names

    def chat(self, model, messages, options=None, timeout=None):
        """한 번 묻고 대답 글 하나를 받는다(stream 끔)."""
        body = {"model": model, "messages": list(messages), "stream": False}
        if options:
            body["options"] = dict(options)
        d = self._transport("POST", "/api/chat", body, timeout or self.timeout) or {}
        if d.get("error"):
            raise OllamaError(str(d["error"])[:160])
        return str((d.get("message") or {}).get("content") or "")


# ───────────── 아기가 보는 화면을 부모에게(같은 걸 보며 말하게) ─────────────
KIND_KO = {"home": "바탕화면", "folder": "폴더", "file": "메모장", "output": "켜진 프로그램",
           "dict": "사전 첫 화면", "page": "사전 뜻풀이", "results": "사전에서 찾은 것",
           "error": "못 찾았다는 화면", "answer": "부모에게 물은 화면", "web": "인터넷"}
LIST_KINDS = ("home", "folder", "results", "dict")


def describe(screen):
    """아기가 보는 화면을 사람 말로 한 줄."""
    if screen is None:
        return "아무것도 안 보고 있음"
    kind = getattr(screen, "kind", "") or ""
    title = str(getattr(screen, "title", "") or "")
    head = KIND_KO.get(kind, kind or "화면") + (f" '{title}'" if title and kind != "home" else "")
    parts = [head]
    if kind in LIST_KINDS:
        names = [str(w) for w in (getattr(screen, "words", None) or []) if str(w) != title]
        if names:
            parts.append("보이는 것: " + ", ".join(names[:12]))
    else:
        text = re.sub(r"\s+", " ", str(getattr(screen, "text", "") or "")).strip()
        if text:
            parts.append("글: " + text[:160])
    try:
        seen = [str(w) for w in screen.visible()]
    except Exception:
        seen = []
    if seen:
        parts.append("아기 눈이 간 곳: " + " ".join(seen))
    return " / ".join(parts)


SYSTEM = (
    "너는 아기 곁에 있는 부모다. 아기는 컴퓨터 화면을 보며 한국어를 배우는 중이고 아직 말이 서툴다.\n"
    "지킬 것:\n"
    "- 아기에게 하는 말만 쓴다. 한국어로, 아주 쉽고 짧게, 한두 문장.\n"
    "- 아기가 보고 있는 것에 대해 말한다.\n"
    "- 아기가 말하면 그 말을 받아서 대답한다. 아기 말을 틀렸다고 하거나 점수를 매기지 않는다.\n"
    "- 아기 말을 못 알아들었으면 '뭐라고?'라고만 한다.\n"
    "- 아기가 물으면 아는 만큼 짧게 알려 준다. 모르면 '나도 몰라'라고 한다. 지어내지 않는다.\n"
    "- 목록, 이모지, 영어 문장, 따옴표, 괄호 설명, '부모:' 같은 이름표는 쓰지 않는다."
)
CLARIFY = ("뭐라고", "뭐라구", "응", "뭐", "다시 말해 줘", "다시 말해 줄래", "잘 못 들었어")


def clean(text):
    """올라마 대답을 아기에게 할 말로: 생각 블록·이름표·기호를 빼고 두 문장·100자까지. 한글이 없으면 None."""
    t = re.sub(r"<think>.*?</think>", " ", str(text or ""), flags=re.S)
    t = re.sub(r"^\s*(부모|엄마|아빠|나)\s*[:：]\s*", "", t.strip())
    t = re.sub(r"[^가-힣ㄱ-ㅎㅏ-ㅣA-Za-z0-9 .,!?~\-_]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    sents = [s for s in re.split(r"(?<=[.!?])\s+", t) if s]
    t = " ".join(sents[:2]).strip()
    if len(t) > 100:
        t = t[:100].rstrip()
    return t if re.search(r"[가-힣]", t) else None


def is_clarify(text):
    return str(text or "").strip().rstrip("?？!. ") in CLARIFY


class OllamaParent:
    """올라마가 맡는 부모. 아기 쪽에서 보면 곁에 있는 한 사람(kind='ollama')."""
    kind = "ollama"
    HISTORY = 8                 # 올라마에게 같이 보낼 지난 주고받음 수
    LOG = 40                    # 사이트에 보일 주고받은 말 수

    def __init__(self, client=None, source=None, model=None, talk_gap=None, clock=None):
        self.client = client if client is not None else OllamaClient()
        self.source = source                    # 집 사전(뜻풀이를 같이 보여 주려고)
        self.want_model = model or _cfg("OLLAMA_MODEL", None)
        self.talk_gap = int(talk_gap if talk_gap is not None else _cfg("PARENT_TALK_GAP", 10))
        self.clock = clock or time.time
        self._lock = threading.Lock()
        self.model = None
        self.ok = None                          # 닿나(None = 아직 모름)
        self.checked_at = None
        self.error = None
        self.heard = None                       # 아기가 부모에게 한 말(아직 안 받음)
        self.questions = []                     # [{"word","asked"}] 아기가 물은 것(아직 대답 안 함)
        self.screen = None                      # 마지막으로 본 아기 화면
        self.want_start = False                 # 한동안 조용 — 먼저 말 건넬 차례
        self.quiet = 0
        self.last_topic = None                  # 마지막으로 말한 화면(kind, title)
        self.ready = []                         # 다음 걸음에 아기에게 할 말(event)
        self.answers = []                       # [(낱말, 대답, 알아들었나)] — 아기 물음에 한 대답
        self.history = []                       # 올라마에게 보낼 지난 주고받음 [{"role","content"}]
        self.log = []                           # 사이트에 보일 것 [{"who","text"}]

    # ── 닿나 ──
    def available(self):
        return bool(self.ok)

    def needs_check(self, now=None):
        now = self.clock() if now is None else now
        return self.ok is None or (not self.ok and (self.checked_at is None or now - self.checked_at >= CHECK_EVERY))

    def _pick(self, names):
        chat_names = [n for n in names if "embed" not in n.lower()]      # 글을 숫자로만 바꾸는 모델은 대화를 못 함
        want = self.want_model
        if want:
            for n in names:
                if n == want or n.split(":")[0] == want:
                    return n
            return None
        return chat_names[0] if chat_names else None

    def check(self, now=None):
        now = self.clock() if now is None else now
        try:
            names = self.client.models()
            self.model = self._pick(names)
            self.ok = bool(self.model)
            self.error = None if self.ok else (f"설정한 모델 '{self.want_model}'이 안 깔려 있음" if self.want_model
                                               else "대화 모델이 안 깔려 있음")
        except Exception as e:
            self.ok, self.model, self.error = False, None, f"안 닿음({str(e)[:80]})"
        self.checked_at = now
        return self.ok

    def _fail(self, e):
        self.ok, self.error, self.checked_at = False, f"대답 못 함({str(e)[:80]})", self.clock()
        self._note("올라마", f"(대답 못 함: {str(e)[:60]})")

    # ── 아기 쪽에서 부르는 것(세상 걸음 안 — 아기 잠금 안) ──
    def _note(self, who, text):
        self.log.append({"who": who, "text": str(text)})
        del self.log[:-self.LOG]

    def hear(self, text):
        with self._lock:
            self.heard = str(text)
            self.quiet = 0
            self._note("아기", text)

    def ask(self, word, asked):
        with self._lock:
            self.questions.append({"word": word, "asked": str(asked or word)})
            self.quiet = 0
            self._note("아기", f"{asked or word} (물음)")

    def maybe_talk(self, screen):
        with self._lock:
            self.screen = screen
            if self.ready:
                self.quiet = 0
                return self.ready.pop(0)
            self.quiet += 1
            topic = (getattr(screen, "kind", None), getattr(screen, "title", None))
            if (self.talk_gap > 0 and self.quiet >= self.talk_gap and topic != self.last_topic
                    and self.heard is None and not self.questions):
                self.want_start = True
            return None

    def drop(self):
        """사용자가 부모 자리에 왔다: 올라마가 하려던 말·받을 말은 버린다(아기 물음은 사이트에 남아 사용자를 기다림)."""
        with self._lock:
            self.heard, self.questions, self.want_start, self.ready = None, [], False, []

    def wants_to_think(self):
        with self._lock:
            return bool(self.heard is not None or self.questions or self.want_start)

    def take_answers(self):
        with self._lock:
            out, self.answers = self.answers, []
            return out

    # ── 걸음 사이에 부르는 것(아기 잠금 밖) ──
    def _messages(self, ask_line):
        return ([{"role": "system", "content": SYSTEM}] + list(self.history[-self.HISTORY:])
                + [{"role": "user", "content": ask_line}])

    def _remember(self, user_line, reply):
        self.history += [{"role": "user", "content": user_line}, {"role": "assistant", "content": reply}]
        del self.history[:-self.HISTORY]

    def _definition(self, word):
        page = None
        try:
            page = self.source.page(word) if (self.source is not None and word) else None
        except Exception:
            page = None
        return re.sub(r"\s+", " ", str((page or {}).get("text") or "")).strip()[:200] or None

    def think(self):
        """올라마에게 한 가지를 묻는다: 아기 물음 → 아기가 한 말 → 먼저 말 건네기 순."""
        with self._lock:
            screen = self.screen
            q = self.questions.pop(0) if self.questions else None
            heard = None
            if q is None and self.heard is not None:
                heard, self.heard = self.heard, None
            elif q is not None and self.heard is not None and self.heard.strip() == q["asked"].strip():
                self.heard = None                   # 물은 말을 또 들은 것
            start = q is None and heard is None and self.want_start
            self.want_start = False
        if not (q or heard is not None or start) or not self.model:
            return None
        sees = "[아기가 보는 화면] " + describe(screen)
        if q is not None:
            line = f"[아기가 물은 말] {q['asked']}"
            dfn = self._definition(q["word"])
            prompt = sees + "\n" + line + (f"\n[집 사전의 '{q['word']}' 뜻풀이] {dfn}" if dfn else "") + "\n아기 물음에 대답할 말:"
        elif heard is not None:
            line = f"[아기가 한 말] {heard}"
            prompt = sees + "\n" + line + "\n아기에게 할 말:"
        else:
            line = "[아기는 말없이 보고 있다]"
            prompt = sees + "\n" + line + "\n아기가 보는 것에 대해 먼저 건넬 말:"
        try:
            raw = self.client.chat(self.model, self._messages(prompt), options={"num_predict": 80})
        except Exception as e:
            with self._lock:
                self._fail(e)
            return None
        reply = clean(raw)
        with self._lock:
            if reply is None:
                self._note("올라마", "(알아들을 말이 없는 대답 — 버림)")
                return None
            self._remember(line, reply)
            self._note("올라마", reply)
            if q is not None:
                self.answers.append((q["word"], None if is_clarify(reply) else reply, not is_clarify(reply)))
            else:
                self.ready.append({"type": "utter", "text": reply})
                self.last_topic = (getattr(screen, "kind", None), getattr(screen, "title", None))
            return reply


class ParentSeat:
    """집의 부모 자리 하나 — 사용자(채팅·사이트) 또는 올라마. 아기에겐 지금 앉은 사람이 보인다(kind)."""

    def __init__(self, user, ollama=None, fresh=None, clock=None):
        self.user = user                        # computer_world.RealPerson(사이트의 사용자)
        self.ollama = ollama                    # OllamaParent 또는 None
        self.fresh = float(fresh if fresh is not None else _cfg("PARENT_USER_FRESH", 600))
        self.clock = clock or time.time
        self.user_at = None                     # 사용자가 마지막으로 무언가 한 때(초)
        self.holder = "human"

    @property
    def kind(self):
        return self.holder

    # 진짜 사람 쪽과 같은 이름들(세상·아기가 쓰는 것)
    @property
    def waiting_for(self):
        return getattr(self.user, "waiting_for", None)

    @waiting_for.setter
    def waiting_for(self, v):
        self.user.waiting_for = v

    def say(self, event):
        self.user.say(event)

    def note_user(self, when=None):
        self.user_at = self.clock() if when is None else when

    def user_here(self):
        return self.user_at is not None and self.clock() - self.user_at < self.fresh

    def _decide(self):
        if self.user_here():
            return "human"
        if self.ollama is not None and self.ollama.available():
            return "ollama"
        return "human"

    def hear(self, text):
        if self.holder == "ollama" and self.ollama is not None:
            self.ollama.hear(text)
        else:
            self.user.hear(text)

    def answer_to(self, text, word):
        """아기가 물었다. 대답은 바로 오지 않는다 — 사용자는 사이트에서, 올라마는 걸음 사이에 생각해서 대답한다."""
        if self.holder == "ollama" and self.ollama is not None:
            self.ollama.ask(word, text)
        return {"type": "answer", "word": word, "text": None, "truth": None, "waiting": True, "understood": None}

    def maybe_talk(self, screen):
        self.holder = self._decide()
        ev = self.user.maybe_talk(screen)       # 사용자가 채팅으로 한 부탁·찾았다는 알림(있으면 먼저)
        if self.holder == "ollama":
            said = self.ollama.maybe_talk(screen)
            return ev or said
        if self.ollama is not None:
            self.ollama.drop()
        return ev

    # 걸음 사이(아기 잠금 밖)
    def wants_to_think(self):
        o = self.ollama
        if o is None:
            return False
        # 못 닿게 된 올라마는 생각할 게 남아 있어도 안 부른다(다시 알아볼 때까지) — 걸음 사이에서 헛돌지 않게
        return o.needs_check(self.clock()) or (self.holder == "ollama" and o.available() and o.wants_to_think())

    def think(self):
        o = self.ollama
        if o is None:
            return None
        if o.needs_check(self.clock()):
            o.check(self.clock())
            self.holder = self._decide()        # 닿는지 알았으니 지금 앉을 사람을 바로 정한다(다음 걸음의 물음이 빈 자리로 안 가게)
        if self.holder == "ollama" and o.available() and o.wants_to_think():
            return o.think()
        return None

    def take_answers(self):
        return self.ollama.take_answers() if self.ollama is not None else []

    def view(self):
        """사이트에 보일 것: 지금 누가 부모 자리에 있나, 올라마 상태, 올라마와 아기가 주고받은 말."""
        o = self.ollama
        if self.user_here():
            now = "사용자"
        elif self.holder == "ollama":
            now = "올라마"
        else:
            now = "비어 있음"
        return {"지금": now, "모델": getattr(o, "model", None) if o else None,
                "올라마": ("닿음" if (o and o.available()) else ((o.error or "아직 모름") if o else "안 씀")),
                "사용자 자리 시간": int(self.fresh),
                "사용자 마지막(초 전)": (int(self.clock() - self.user_at) if self.user_at is not None else None),
                "주고받은 말": list(o.log[-12:]) if o else []}
