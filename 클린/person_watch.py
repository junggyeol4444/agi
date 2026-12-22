"""사람이 하는 걸 보고 배우기(따라 하기, 같이 보기).

프로그램이 켜져 있으면 사람이 PC로 하는 걸 본다(사용자가 정함, 2026-11-30: 친 글자 전부, 모든 창).
  - 마우스로 누른 곳: 누르는 순간 그 둘레 화면을 찍어 무슨 글자를 눌렀는지 읽는다(사람이 옆에서 보듯).
  - 두 번 누르기(열기), 휠(내려 읽기), 뒤로(Alt+←·마우스 뒤로 버튼), 단축키, 친 글자(Enter까지 한 덩어리).
  - 한글은 입력기를 거쳐서 키로는 영문 글자로 보인다: Enter 누르는 순간 입력칸 둘레를 찍어 화면 글자로 읽는다.
  - 아기 자신이 한 입력(프로그램이 넣은 입력)은 빼고 사람 것만 본다(윈도우의 'injected' 표시 + 시각).
  - 화면 사진은 저장하지 않는다. 읽은 글자와 한 일만 남는다.
배우는 것(Imitation):
  - 어느 프로그램(창)에서, 무엇이 보일 때, 사람이 무엇을 했나 → 비슷한 화면이면 아기도 그걸 해 본다.
  - 사람이 한 다음에 한 것(순서) → 아기도 같은 순서로.
  - 사람이 누른 말·친 말은 아기도 궁금해한다(같이 보기 — 엔진이 처리).
실제 PC에 필요한 것: pynput(키보드·마우스 보기). 없으면 보기 기능만 꺼진다.
"""
import threading
import time
from collections import Counter, deque

DOUBLE_SECONDS = 0.4
NEAR_PIXELS = 160          # 누른 곳 둘레(가로 반) — 이만큼 찍어서 글자를 읽는다
TYPE_SPECIAL = {"enter": "\n", "tab": "\t", "space": " "}


def app_of(title):
    """창 제목의 마지막 부분(프로그램 이름): '고래 - 위키백과 - Chrome' → 'Chrome'."""
    t = (title or "").replace("—", "-")
    return t.rsplit(" - ", 1)[-1].strip() if " - " in t else t.strip()


class InputEvents:
    """실제 키보드·마우스 보기(pynput). 프로그램이 넣은 입력(injected)은 뺀다."""

    def __init__(self, on_click_capture=None):
        self.q = deque(maxlen=5000)
        self.running = False
        self.missing = None
        self._on_click_capture = on_click_capture
        self._mods = set()
        self._last_click_xy = None
        try:
            from pynput import keyboard, mouse  # noqa: F401
        except Exception:
            self.missing = "pynput(pip install pynput)"

    def start(self):
        if self.missing or self.running:
            return self.running
        from pynput import keyboard, mouse

        def on_click(x, y, button, pressed, injected=False):
            if injected or not pressed:
                return
            self._last_click_xy = (x, y)
            ev = {"kind": "click", "t": time.time(), "x": x, "y": y, "button": str(button).split(".")[-1]}
            if self._on_click_capture is not None:
                try:
                    ev["shot"] = self._on_click_capture(x, y)     # 누르는 순간의 둘레 화면(바뀌기 전)
                except Exception:
                    ev["shot"] = None
            self.q.append(ev)

        def on_scroll(x, y, dx, dy, injected=False):
            if not injected:
                self.q.append({"kind": "scroll", "t": time.time(), "x": x, "y": y, "dy": dy})

        def name_of(key):
            ch = getattr(key, "char", None)
            if ch:
                return ch, ch
            n = str(key).split(".")[-1]
            return n.replace("_l", "").replace("_r", "").replace("_gr", ""), None

        def on_press(key, injected=False):
            if injected:
                return
            n, ch = name_of(key)
            if n in ("ctrl", "alt", "shift", "cmd"):
                self._mods.add(n)
                return
            ev = {"kind": "key", "t": time.time(), "key": n, "char": ch, "mods": sorted(self._mods)}
            if n == "enter" and self._on_click_capture is not None and self._last_click_xy is not None:
                # Enter 누르는 순간 입력칸(마지막으로 누른 곳) 둘레를 본다: 한글은 키로는 못 읽어서 화면으로 읽는다
                try:
                    ev["shot"] = self._on_click_capture(*self._last_click_xy)
                    ev["at"] = self._last_click_xy
                except Exception:
                    pass
            self.q.append(ev)

        def on_release(key, injected=False):
            if injected:
                return
            n, _ = name_of(key)
            self._mods.discard(n)

        self._m = mouse.Listener(on_click=on_click, on_scroll=on_scroll)
        self._k = keyboard.Listener(on_press=on_press, on_release=on_release)
        self._m.start()
        self._k.start()
        self.running = True
        return True

    def stop(self):
        for l in (getattr(self, "_m", None), getattr(self, "_k", None)):
            try:
                l.stop()
            except Exception:
                pass
        self.running = False

    def take(self):
        out = []
        while self.q:
            out.append(self.q.popleft())
        return out


def make_events(io=None):
    """엔진이 부르는 것: 실제 장치(시험에서는 가짜로 바꿔 낀다)."""
    def capture(x, y):
        if io is None:
            return None
        box = (max(0, x - NEAR_PIXELS), max(0, y - 40), x + NEAR_PIXELS, y + 40)
        return {"img": io.capture(box), "box": box, "title": io.active_title()}
    ev = InputEvents(on_click_capture=capture)
    ev.start()
    return ev


class PersonWatcher:
    """사람 입력(원재료)을 '사람이 한 일'로 바꾼다: 무슨 창에서 무슨 글자를 눌렀나, 무엇을 쳤나."""

    def __init__(self, io, events):
        self.io = io
        self.events = events
        self.running = bool(getattr(events, "running", True))
        self._own_until = 0.0
        self._typing = []
        self._typing_title = None
        self._last_click = None
        self.seen = 0

    def own_input(self, t):
        """아기가 방금 입력했다(가짜 입력 표시가 없는 경우를 위한 시각 거르개)."""
        self._own_until = max(self._own_until, t + 1.0)

    def _word_at(self, shot, x, y):
        """누른 곳 둘레 화면에서 누른 글자와 옆 글자들."""
        if not shot or shot.get("img") is None:
            return None, [], (shot or {}).get("title")
        words = self.io.read_text(shot["img"])
        self._field_before = {t for t, *_ in words}      # 누를 때 이미 있던 글자(입력칸 이름표 등)
        bx, by = shot["box"][0], shot["box"][1]
        best, near = None, []
        for t, wx, wy, ww, wh in words:
            cx, cy = bx + wx + ww // 2, by + wy + wh // 2
            d = abs(cx - x) + abs(cy - y) * 2
            near.append((d, t))
            if bx + wx - 4 <= x <= bx + wx + ww + 4 and by + wy - 4 <= y <= by + wy + wh + 4:
                best = t
        near = [t for _, t in sorted(near)[:6]]
        if best is None and near:
            best = near[0]
        return best, near, shot.get("title")

    def _seen_typed(self, shot, at):
        """입력칸 둘레 화면에서, 누른 곳과 같은 줄에 보이는 글자(사람이 친 것)."""
        if not shot or shot.get("img") is None or not at:
            return None
        words = self.io.read_text(shot["img"])
        by = shot["box"][1]
        before = getattr(self, "_field_before", set())
        line = [(wx, t) for t, wx, wy, ww, wh in words
                if abs(by + wy + wh // 2 - at[1]) <= 15 and t not in before]   # 칠 때 새로 생긴 글자만
        return " ".join(t for _, t in sorted(line)) or None

    @staticmethod
    def _has_hangul(text):
        return any("가" <= c <= "힣" for c in text or "")

    def _flush_typing(self, steps, t, enter=False, shot=None, at=None):
        keys = "".join(self._typing).strip()
        self._typing = []
        seen = self._seen_typed(shot, at)
        # 한글 입력기는 키로 보면 영문 글자로 보인다: 화면에 한글이 보이면 화면 글자를 친 말로 본다
        if seen and self._has_hangul(seen) and (not keys or keys.isascii()):
            text = seen
        else:
            text = keys or (seen or "")
        if text.strip():
            steps.append({"t": t, "who": "person", "window": self._typing_title, "app": app_of(self._typing_title),
                          "do": "type", "text": text.strip(), "keys_text": keys, "seen_text": seen, "enter": enter,
                          "as": "search" if enter else "type"})

    def drain(self):
        """지난번 뒤로 사람이 한 일 목록."""
        raw = self.events.take() if self.events is not None else []
        steps = []
        for ev in raw:
            t = ev.get("t", 0.0)
            if t <= self._own_until:
                continue                       # 아기 자신의 입력 바로 뒤에 온 것은 믿지 않는다
            kind = ev.get("kind")
            if kind == "click":
                self._flush_typing(steps, t)
                if ev.get("button") in ("x1", "x_1", "button8"):
                    steps.append({"t": t, "who": "person", "do": "back", "as": "back", "window": self.io.active_title(),
                                  "app": app_of(self.io.active_title())})
                    continue
                last = self._last_click
                double = (last is not None and t - last["t"] <= DOUBLE_SECONDS
                          and abs(ev["x"] - last["x"]) <= 6 and abs(ev["y"] - last["y"]) <= 6)
                if double and steps and steps[-1].get("do") == "click" and steps[-1]["t"] == last["t"]:
                    steps[-1]["do"], steps[-1]["as"] = "double", "run"
                    self._last_click = None
                    continue
                word, near, title = self._word_at(ev.get("shot"), ev["x"], ev["y"])
                title = title or self.io.active_title()
                steps.append({"t": t, "who": "person", "window": title, "app": app_of(title), "do": "click",
                              "as": "follow", "word": word, "near": near, "x": ev["x"], "y": ev["y"]})
                self._last_click = {"t": t, "x": ev["x"], "y": ev["y"]}
            elif kind == "scroll":
                if steps and steps[-1].get("do") == "scroll":
                    steps[-1]["amount"] += ev.get("dy", 0)
                    continue
                title = self.io.active_title()
                steps.append({"t": t, "who": "person", "window": title, "app": app_of(title), "do": "scroll",
                              "as": "read" if ev.get("dy", 0) < 0 else "scroll-up", "amount": ev.get("dy", 0)})
            elif kind == "key":
                key, ch, mods = ev.get("key"), ev.get("char"), ev.get("mods") or []
                title = self.io.active_title()
                if mods and key not in ("shift",) and not (mods == ["shift"] and ch):
                    self._flush_typing(steps, t)
                    combo = "+".join(sorted(set(mods) - {"shift"}) + [str(key).lower()])
                    as_ = {"alt+left": "back", "cmd+d": "home", "ctrl+l": "address", "ctrl+f": "find"}.get(combo, "key")
                    steps.append({"t": t, "who": "person", "window": title, "app": app_of(title), "do": "key",
                                  "keys": combo, "as": as_})
                elif key == "enter":
                    if not self._typing:
                        self._typing_title = title
                    self._flush_typing(steps, t, enter=True, shot=ev.get("shot"), at=ev.get("at"))
                elif key == "backspace":
                    if self._typing:
                        self._typing.pop()
                elif ch or key in TYPE_SPECIAL:
                    if not self._typing:
                        self._typing_title = title
                    self._typing.append(ch or TYPE_SPECIAL[key])
                else:
                    steps.append({"t": t, "who": "person", "window": title, "app": app_of(title), "do": "key",
                                  "keys": str(key), "as": "back" if key == "browser_back" else "key"})
        self.seen += len(steps)
        return steps


class Imitation:
    """사람이 한 일에서 배운다: (프로그램, 보이던 글자) → 사람이 한 것, 그리고 한 다음에 한 것."""

    def __init__(self):
        self.acts = {}        # 프로그램 -> {"행동|글자": 횟수}
        self.after = {}       # "행동|글자" -> {"다음 행동|글자": 횟수}
        self.typed = Counter()  # 사람이 친 말(검색어 등) -> 횟수
        self.recent = []      # 최근 사람이 한 일(보기용)
        self.last_key = None
        self.tried = Counter()  # 아기가 따라 해 본 것 -> 횟수
        self.worked = Counter() # 따라 해서 화면이 바뀐 것 -> 횟수

    @staticmethod
    def key_of(step):
        what = step.get("word") or step.get("text") or step.get("keys") or ""
        return f"{step.get('as')}|{what}"

    def observe(self, step):
        app = step.get("app") or "?"
        k = self.key_of(step)
        row = self.acts.setdefault(app, {})
        row[k] = row.get(k, 0) + 1
        if self.last_key is not None:
            nxt = self.after.setdefault(self.last_key, {})
            nxt[k] = nxt.get(k, 0) + 1
        self.last_key = k
        if step.get("do") == "type" and step.get("text"):
            self.typed[step["text"]] += 1
        self.recent = (self.recent + [{kk: step.get(kk) for kk in ("app", "do", "word", "text", "keys", "as")}])[-30:]

    def suggest(self, app, visible, last=None, skip=()):
        """지금(프로그램·보이는 글자)에서 사람이 했던 것 중 할 수 있는 것: (행동, 대상, 점수) 또는 None.
        skip: 빼고 볼 것(아기가 이미 따라 해 본 것 — 진행기록 138)."""
        visible = set(visible or ())
        scores = Counter()
        for k, n in (self.acts.get(app) or {}).items():
            if k in skip:
                continue
            act, what = k.split("|", 1)
            if act in ("follow", "run") and what not in visible:
                continue                   # 누를 글자가 화면에 없으면 따라 할 수 없다
            if act not in ("follow", "run", "read", "back", "search", "home"):
                continue
            scores[k] += n
        if last is not None:
            for k, n in (self.after.get(last) or {}).items():
                if k in scores:
                    scores[k] += 2 * n     # 사람이 '그다음에' 한 것이면 더 끌린다
        if not scores:
            return None
        k, n = scores.most_common(1)[0]
        act, what = k.split("|", 1)
        return act, what, n

    def result(self, key, changed):
        self.tried[key] += 1
        if changed:
            self.worked[key] += 1

    def snapshot(self):
        return {"acts": self.acts, "after": self.after, "typed": dict(self.typed), "recent": self.recent,
                "last_key": self.last_key, "tried": dict(self.tried), "worked": dict(self.worked)}

    def restore(self, st):
        if not st:
            return
        self.acts = dict(st.get("acts") or {})
        self.after = dict(st.get("after") or {})
        self.typed = Counter(st.get("typed") or {})
        self.recent = list(st.get("recent") or [])
        self.last_key = st.get("last_key")
        self.tried = Counter(st.get("tried") or {})
        self.worked = Counter(st.get("worked") or {})

    def view(self):
        top = []
        for app, row in self.acts.items():
            for k, n in sorted(row.items(), key=lambda x: -x[1])[:5]:
                top.append({"프로그램": app, "사람이 한 것": k, "본 횟수": n})
        return {"사람이 자주 한 것": sorted(top, key=lambda r: -r["본 횟수"])[:12],
                "사람이 친 말": [w for w, _ in self.typed.most_common(10)],
                "따라 해 본 것(바뀜/해 봄)": {k: f"{self.worked[k]}/{n}" for k, n in self.tried.most_common(10)},
                "최근 본 것": self.recent[-8:]}
